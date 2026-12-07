"""The panel's flow, step by step, for the unit ``Tq`` (campaign dfp-binding, unit G12; the CLI is ``tools/conversion_panel.py``).

``prepare`` works the candidates out again from the source (``conversion_eligibility``), builds one dossier each, screens it, assigns the ``T-nn`` ids and
writes the unsealed record; an interrupted ``Tq`` that runs it again keeps the record it finds (no voice is asked twice). ``dossiers`` rebuilds the
dossiers from the tree and refuses when one no longer matches the recorded hash. ``external`` asks the two outside voices, only with a valid authorization
read from the main branch, and ``internal`` takes the replies of the ``panel-voice`` agent. ``finish`` runs the eligibility check once more, resolves every
candidate by unanimity (``conversion_panel_resolve``), adds the findings and seals the record. Nothing here removes a test: removal is the wave unit's, after
the same check passes again on the merge tree.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from lib import conversion_panel_dossier as doss
from lib import conversion_panel_record as prec
from lib import conversion_panel_resolve as pres
from lib import conversion_panel_voices as voices
from lib.conversion_coverage import spec_ac_texts
from lib.conversion_eligibility import evaluate
from lib.findings_disposition import analyse as analyse_findings

__all__ = ["dossiers", "external", "finish", "internal", "load", "now_iso", "pending", "prepare", "save"]

NO_RULE = "no class rule places this test"
#: this many answers of one voice in a row that never happened or were thrown away (a login that ran out, a usage limit, a revoked key, a program that uses tools) stop the run
MAX_FAILURES = 3


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def save(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def load(path: Path) -> dict:
    rec = json.loads(path.read_text(encoding="utf-8-sig"))
    if (problems := prec.verify(rec)):
        raise ValueError("the panel record is not sound: " + "; ".join(problems))
    return rec


def dossiers(definition: dict, view, rec: dict) -> dict[str, dict]:
    """``{test id: dossier}`` rebuilt from ``view`` for every candidate of ``rec``; raises ``ValueError`` when one no longer matches its recorded hash."""
    texts = spec_ac_texts(view, definition["scope_frs"])
    out = {}
    for tid, cand in rec["candidates"].items():
        src = doss.source_of(view.read(tid.split("::", 1)[0]), tid)
        if src is None:
            raise ValueError(f"the source of {tid} cannot be read from this tree")
        d = doss.build(tid, src, texts, [NO_RULE])
        if d["dossier_digest"] != cand["dossier"]:
            raise ValueError(f"the dossier of {tid} differs from the recorded one: the tree is not the one the record was made on")
        out[tid] = d
    return out


def prepare(definition: dict, view, panel_path: Path, *, tree_commit: str | None, orphans=(), pinned=(), now=now_iso) -> tuple[dict, bool]:
    """``(record, created)``: the existing unsealed record, or a new one for the candidates of this tree. A sealed record is refused."""
    if panel_path.is_file():
        rec = load(panel_path)
        if rec.get("sealed_at"):
            raise ValueError(f"{panel_path} is sealed ({rec['sealed_at']}); the panel ran already")
        if rec.get("tree_commit") != tree_commit:
            raise ValueError("the record was made on another commit than this tree; delete it to start the panel again (the ledger stays: a voice already asked about a test is not asked again, so those tests end as later)")
        return rec, False
    ev = evaluate(definition, view, orphans=orphans, pinned=pinned)
    texts = spec_ac_texts(view, definition["scope_frs"])
    cands, shown = {}, {}
    for tid, info in ev["candidates"].items():
        src = doss.source_of(view.read(info["file"]), tid)
        d = doss.build(tid, src or "", texts, [NO_RULE])
        kinds = doss.screen(src or "", *texts.values()) if src is not None else []
        reasons = list(info["reasons"]) + ([] if src is not None else ["the source of the test cannot be read"])
        cands[tid] = {"dossier": d["dossier_digest"], "source_digest": d["source_digest"], "eligible": info["eligible"] and src is not None, "eligibility": reasons, "screen": kinds}
        shown[tid] = d
    rec = prec.new_record(definition["plugin"], tree_commit, cands, now())
    for tid, c in rec["candidates"].items():   # a refused send: every voice has the cause and nothing leaves the machine
        if c["screen"]:
            for v in prec.VOICES:
                prec.add_answer(rec, voice=v, test=tid, dossier=c["dossier"], at=now(), cause="screen")
    save(panel_path, rec)
    return rec, True


def stale(definition: dict, view, rec: dict) -> set[str]:
    """The candidates whose dossier (source or criteria text) is no longer the one the voices answered."""
    texts, out = spec_ac_texts(view, definition["scope_frs"]), set()
    for tid, cand in rec["candidates"].items():
        try:
            src = doss.source_of(view.read(tid.split("::", 1)[0]), tid)
        except Exception:   # an unreadable file is a change too
            src = None
        if src is None or doss.build(tid, src, texts, [NO_RULE])["dossier_digest"] != cand["dossier"]:
            out.add(tid)
    return out


def _asked(rec: dict, voice: str, tid: str) -> bool:
    return any(a["voice"] == voice and a["test"] == tid for a in rec["answers"])


def pending(rec: dict) -> bool:
    """Whether an outside voice still has a candidate to be asked about (nothing to ask needs no working setup)."""
    return any(c["eligible"] and not c["screen"] and not (_asked(rec, "gpt", t) and _asked(rec, "glm", t)) for t, c in rec["candidates"].items())


def external(rec: dict, doss_by_test: dict[str, dict], *, ledger, transport, authorized: dict | None, why: str, now=now_iso, raw_dir: Path | None = None, save_to: Path | None = None) -> int:
    """Ask the gpt and glm voices for every eligible, unscreened candidate; returns the number of answers added. Without ``authorized``: no call, cause ``authorization_off``."""
    rec["authorization"] = {"on": authorized is not None, "why": "" if authorized else why, "confirmed_by": (authorized or {}).get("confirmed_by"),
                            "call_budget": (authorized or {}).get("call_budget"), "commit": getattr(ledger, "meta", {}).get("authorization_commit", "")}
    added, failures = 0, {"gpt": 0, "glm": 0}
    for tid, cand in sorted(rec["candidates"].items()):
        if not cand["eligible"] or cand["screen"]:
            continue
        for v in ("gpt", "glm"):
            if _asked(rec, v, tid):
                continue
            if authorized is None:
                prec.add_answer(rec, voice=v, test=tid, dossier=cand["dossier"], at=now(), cause="authorization_off")
            else:
                entry = voices.ask_external(rec, ledger, voice=v, test=tid, dossier=doss_by_test[tid], transport=transport, now=now)
                failures[v] = failures[v] + 1 if entry["cause"] in ("error", "refused", "tool_use") else 0
                if raw_dir is not None:
                    voices.keep_raw(raw_dir, entry, cand["id"])
            if save_to is not None:   # every answer is on disk before the next call: a crash loses nothing that was paid for
                save(save_to, rec)
            added += 1
            if authorized is not None and failures[v] >= MAX_FAILURES:
                raise voices.PanelStopped(f"the {v} voice failed {MAX_FAILURES} times in a row ({entry.get('why') or entry['cause']})")
    return added


def internal(rec: dict, replies: Path, raw_dir: Path | None = None, now=now_iso) -> int:
    got = voices.ingest_internal(rec, replies, now)
    for e in got:
        if raw_dir is not None:
            voices.keep_raw(raw_dir, e, rec["candidates"][e["test"]]["id"])
    return len(got)


def _append_findings(path: Path, titles: list[tuple[str, str]]) -> list[str]:
    """Add one finding row per title to the findings file (next free ``F-nn``); returns the ids. Never rewrites a line that exists."""
    if not titles:
        return []
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    nums = [int(i[2:]) for i in analyse_findings(text).findings if i.startswith("F-") and i[2:].isdigit()]
    nxt, ids, add = max(nums, default=0) + 1, [], []
    for _tid, title in titles:
        ids.append(f"F-{nxt:02d}")
        add.append(f"- **F-{nxt:02d}: {title.replace('**', '')}**")
        nxt += 1
    path.write_text(text + ("" if text.endswith("\n") or not text else "\n") + "\n## Panel findings\n\n" + "\n".join(add) + "\n", encoding="utf-8")
    return ids


def finish(rec: dict, definition: dict, view, panel_path: Path, findings_path: Path, *, orphans=(), pinned=(), now=now_iso) -> dict:
    """Run the eligibility check again, resolve, add the findings, seal and write the record. Returns the breakdown."""
    fresh = evaluate(definition, view, orphans=orphans, pinned=pinned)["candidates"]
    for tid in stale(definition, view, rec):   # a text that changed after the voices answered: their votes are about another test
        fresh[tid] = {"eligible": False}
    resolved = pres.resolve(rec, fresh, bool(rec.get("authorization", {}).get("on")))
    titles = pres.finding_titles(rec, resolved)
    ids = _append_findings(findings_path, titles)
    rec["resolved"] = resolved
    rec["findings"] = [{"id": i, "test": t} for i, (t, _title) in zip(ids, titles)]
    prec.seal(rec, now())
    save(panel_path, rec)
    return pres.breakdown(resolved)
