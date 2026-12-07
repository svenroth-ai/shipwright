#!/usr/bin/env python3
"""The panel of the conversion campaign's unit ``Tq`` (campaign dfp-binding, unit G12): three voices decide the tests that no class rule places.

    conversion_panel.py prepare  --definition F [--repo-root .] [--t0-dir D] [--use-pin] [--json]
    conversion_panel.py dossiers --definition F --out DIR                       write one dossier and prompt per candidate for the internal voice
    conversion_panel.py internal --definition F --replies DIR                   take the replies of the ``panel-voice`` agent (``<T-nn>.<digest>.json`` each, named like its prompt)
    conversion_panel.py external --definition F                               ask the GPT (Codex) and GLM (OpenRouter) voices (needs the committed authorization)
    conversion_panel.py finish   --definition F                                  eligibility again, resolve by unanimity, findings, seal
    conversion_panel.py check    --definition F                                  the branch did not edit the authorization; the record is sound

The record is ``<t0-dir>/panel.json``, the operator's authorization ``<t0-dir>/panel_authorization.json`` (read from the main branch only), the call
ledger ``<t0-dir>/panel_ledger.json``. A candidate is removed by nobody here: the panel only proposes (``remove`` needs all three voices and the
eligibility check), and the wave unit removes after the check passes again on the merge tree. Exit 0 = done, 1 = a check failed (``check``), 2 = refused
or unusable input. Every refusal writes nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import conversion_panel as panel  # noqa: E402
from lib import conversion_panel_auth as auth  # noqa: E402
from lib import conversion_panel_dossier as doss  # noqa: E402
from lib import conversion_panel_record as prec  # noqa: E402
from lib.conversion_definition import DefinitionError, load_definition  # noqa: E402
from lib.conversion_repo_view import ViewError, open_view  # noqa: E402
from lib.conversion_panel_voices import PanelStopped  # noqa: E402


def _t0(d: dict, repo_root: Path, given: str | None) -> Path:
    return Path(given) if given else repo_root / f".shipwright/planning/campaigns/dfp-{str(d['plugin']).removeprefix('shipwright-')}-t0"


def _head(repo_root: Path, d: dict) -> str | None:
    """The last commit that touched the plugin or its tests (the panel's own record and ledger commits do not move it)."""
    done = auth._git(repo_root, "log", "-1", "--format=%H", "--", d["plugin_root"], *d["test_roots"])
    return done.stdout.strip() if done.returncode == 0 else None


def _orphans(t0: Path) -> list[str]:
    p = t0 / "orphans.json"
    return json.loads(p.read_text(encoding="utf-8-sig")).get("orphans", []) if p.is_file() else []


def _pins(t0: Path) -> list[str]:
    """The test files T0's ``pins.json`` records as pinning the skill prose (none when T0 wrote no such file)."""
    p = t0 / "pins.json"
    return sorted((json.loads(p.read_text(encoding="utf-8-sig")).get("pinned_files") or {})) if p.is_file() else []


def _run(a, d: dict, repo_root: Path, t0: Path, view, transport) -> int:
    pp, now = t0 / prec.PANEL_FILE, panel.now_iso
    raw_dir = repo_root / ".shipwright" / "panel-raw"
    if a.command == "prepare":
        rec, created = panel.prepare(d, view, pp, tree_commit=_head(repo_root, d), orphans=_orphans(t0), pinned=_pins(t0))
        c = rec["candidates"]
        out = {"created": created, "candidates": len(c), "eligible": sum(v["eligible"] for v in c.values()), "screened": sum(bool(v["screen"]) for v in c.values()),
               "ids": {v["id"]: k for k, v in c.items()}}
        print(json.dumps(out, indent=2) if a.json else f"panel record {'written' if created else 'kept'}: {out['candidates']} candidate(s), {out['eligible']} eligible, {out['screened']} screened")
        return 0
    rec = panel.load(pp)
    if a.command == "check":
        rel = (t0 / auth.AUTH_FILE).resolve().relative_to(repo_root.resolve()).as_posix()
        bad = []
        if auth.touches_any_authorization(repo_root):
            bad.append("the branch adds or edits a panel_authorization.json (of this or another campaign): a branch cannot change a right to send")
        if auth.touches_authorization(repo_root, rel):
            bad.append(f"the branch edits {rel} (a branch cannot change its own right to send), or its diff against {auth.MAIN_REF} could not be computed (fetch it first)")
        bad += prec.verify(rec)
        try:   # every outside answer rests on a reservation of the ledger (same voice, test and dossier)
            reserved = {(e.get("voice"), e.get("test"), e.get("dossier")) for e in json.loads((t0 / auth.LEDGER_FILE).read_text(encoding="utf-8"))} if (t0 / auth.LEDGER_FILE).is_file() else set()
        except (OSError, ValueError, AttributeError):
            reserved = set()
        bad += [f"the {x['voice']} answer for {x['test']} has no reservation in the ledger" for x in rec["answers"]
                if x["voice"] in ("gpt", "glm") and x["verdict"] is not None and (x["voice"], x["test"], x["dossier"]) not in reserved]
        print("\n".join(bad) if bad else "panel record sound, authorization untouched")
        return 1 if bad else 0
    if rec.get("sealed_at"):
        print("conversion_panel: the record is sealed; a late answer is refused", file=sys.stderr)
        return 2
    if a.command == "dossiers":
        by = panel.dossiers(d, view, rec)
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        n = 0
        for tid, c in sorted(rec["candidates"].items()):
            if c["eligible"] and not c["screen"] and not any(x["voice"] == "internal" and x["test"] == tid for x in rec["answers"]):   # an answered one is not asked twice
                (out / f"{c['id']}.{c['dossier'][:16]}.dossier.json").write_text(json.dumps(by[tid], indent=1, ensure_ascii=False), encoding="utf-8")
                (out / f"{c['id']}.{c['dossier'][:16]}.prompt.txt").write_text(doss.prompt(by[tid]), encoding="utf-8")
                n += 1
        print(f"{n} dossier(s) written to {out}")
        return 0
    if a.command == "internal":
        panel.dossiers(d, view, rec)   # the replies answer the dossiers of THIS tree, or nothing
        added = panel.internal(rec, Path(a.replies), raw_dir, now)
        panel.save(pp, rec)
        print(f"{added} internal answer(s) recorded")
        return 0
    if a.command == "external":
        by = panel.dossiers(d, view, rec)
        rel = (t0 / auth.AUTH_FILE).resolve().relative_to(repo_root.resolve()).as_posix()
        fresh_ok = auth.fetch_ref(repo_root, a.auth_ref)   # a revoked permission must not be read from a stale tracking ref
        granted, why = auth.authorization(repo_root, rel, ref=a.auth_ref, identity=a.identity)
        if granted is not None and not fresh_ok and auth.has_remote(repo_root):
            granted, why = None, f"{a.auth_ref} could not be refreshed, so the permission is not trusted"
        used = auth.commit_of(repo_root, a.auth_ref)
        ledger = auth.Ledger(t0 / auth.LEDGER_FILE, (granted or {}).get("call_budget", 0),
                             None if not a.commit_ledger else (lambda p, m: auth.commit_paths(repo_root, p, m)), meta={"authorization_commit": used})
        if granted is not None and transport is None:
            from lib.external_review_config import load_review_config
            from lib.conversion_panel_voices import default_transport
            transport = default_transport(load_review_config(), granted["routes"])
        if granted is not None and panel.pending(rec) and (problem := getattr(transport, "preflight", lambda: "")()):   # before any reservation: a setup problem costs nothing
            print(f"conversion_panel: nothing was sent or reserved: {problem}", file=sys.stderr)
            return 2
        try:
            added = panel.external(rec, by, ledger=ledger, transport=transport, authorized=granted, why=why, raw_dir=raw_dir, save_to=pp)
        except PanelStopped as exc:
            print(f"conversion_panel: stopped before the next call, the rest is not reserved: {exc}", file=sys.stderr)
            return 2
        panel.save(pp, rec)
        print(f"{added} external answer(s) recorded" + ("" if granted else f" (external voices off: {why})"))
        return 0
    counts = panel.finish(rec, d, view, pp, repo_root / d["findings_file"], orphans=_orphans(t0), pinned=_pins(t0))   # finish
    print(json.dumps(counts, indent=2) if a.json else f"panel sealed: {counts['remove']} remove, {counts['keep']} keep, later {counts['later']}")
    return 0


def main(argv: list[str] | None = None, transport=None, *, auth_ref: str = auth.MAIN_REF, identity: str | None = None, commit_ledger: bool = True) -> int:
    """``auth_ref`` and ``identity`` are parameters of the caller (tests), never command-line flags: a run cannot point the permission at its own branch."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["prepare", "dossiers", "internal", "external", "finish", "check"])
    ap.add_argument("--definition", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--use-pin", action="store_true")
    ap.add_argument("--t0-dir")
    ap.add_argument("--out")
    ap.add_argument("--replies")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if (a.command == "dossiers" and not a.out) or (a.command == "internal" and not a.replies):
        ap.error("dossiers needs --out, internal needs --replies")
    try:
        repo_root = Path(a.repo_root).resolve()
        d = load_definition(a.definition, a.repo_root, use_pin=a.use_pin)
        view = open_view(a.repo_root, d.get("base_commit") if a.use_pin else None)
        a.auth_ref, a.identity, a.commit_ledger = auth_ref, identity, commit_ledger
        return _run(a, d, repo_root, _t0(d, repo_root, a.t0_dir), view, transport)
    except (DefinitionError, ViewError, prec.PanelRefused, ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
        print(f"conversion_panel: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
