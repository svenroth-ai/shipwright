#!/usr/bin/env python3
"""The panel of the conversion campaign's unit ``Tq`` (campaign dfp-binding, unit G12): three voices decide the tests that no class rule places.

    conversion_panel.py prepare  --definition F [--repo-root .] [--t0-dir D] [--use-pin] [--json]
    conversion_panel.py dossiers --definition F --out DIR                       write one dossier and prompt per candidate for the internal voice
    conversion_panel.py internal --definition F --replies DIR                   take the replies of the ``panel-voice`` agent (``<T-nn>.json`` each)
    conversion_panel.py external --definition F [--auth-ref origin/main]        ask the GPT and GLM voices (needs the committed authorization)
    conversion_panel.py finish   --definition F                                  eligibility again, resolve by unanimity, findings, seal
    conversion_panel.py check    --definition F [--base origin/main]            the branch did not edit the authorization; the record is sound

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


def _t0(d: dict, repo_root: Path, given: str | None) -> Path:
    return Path(given) if given else repo_root / f".shipwright/planning/campaigns/dfp-{str(d['plugin']).removeprefix('shipwright-')}-t0"


def _head(repo_root: Path) -> str | None:
    done = auth._git(repo_root, "rev-parse", "HEAD")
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
        rec, created = panel.prepare(d, view, pp, tree_commit=_head(repo_root), orphans=_orphans(t0), pinned=_pins(t0))
        c = rec["candidates"]
        out = {"created": created, "candidates": len(c), "eligible": sum(v["eligible"] for v in c.values()), "screened": sum(bool(v["screen"]) for v in c.values()),
               "ids": {v["id"]: k for k, v in c.items()}}
        print(json.dumps(out, indent=2) if a.json else f"panel record {'written' if created else 'kept'}: {out['candidates']} candidate(s), {out['eligible']} eligible, {out['screened']} screened")
        return 0
    rec = panel.load(pp)
    if a.command == "check":
        rel = (t0 / auth.AUTH_FILE).resolve().relative_to(repo_root.resolve()).as_posix()
        bad = []
        if auth.touches_authorization(repo_root, rel, a.base):
            bad.append(f"the branch edits {rel}: a branch cannot change its own right to send")
        bad += prec.verify(rec)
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
            if c["eligible"] and not c["screen"]:
                (out / f"{c['id']}.dossier.json").write_text(json.dumps(by[tid], indent=1, ensure_ascii=False), encoding="utf-8")
                (out / f"{c['id']}.prompt.txt").write_text(doss.prompt(by[tid]), encoding="utf-8")
                n += 1
        print(f"{n} dossier(s) written to {out}")
        return 0
    if a.command == "internal":
        added = panel.internal(rec, Path(a.replies), raw_dir, now)
        panel.save(pp, rec)
        print(f"{added} internal answer(s) recorded")
        return 0
    if a.command == "external":
        by = panel.dossiers(d, view, rec)
        rel = (t0 / auth.AUTH_FILE).resolve().relative_to(repo_root.resolve()).as_posix()
        auth.fetch_ref(repo_root, a.auth_ref)   # a revoked permission must not be read from a stale tracking ref
        granted, why = auth.authorization(repo_root, rel, ref=a.auth_ref, identity=a.identity)
        used = auth.commit_of(repo_root, a.auth_ref)
        ledger = auth.Ledger(t0 / auth.LEDGER_FILE, (granted or {}).get("call_budget", 0),
                             None if a.no_commit_ledger else (lambda p, m: auth.commit_paths(repo_root, p, m)), meta={"authorization_commit": used})
        if granted is not None and transport is None:
            from lib.external_review_config import load_review_config
            from lib.conversion_panel_voices import default_transport
            transport = default_transport(load_review_config(), granted["routes"])
        added = panel.external(rec, by, ledger=ledger, transport=transport, authorized=granted, why=why, raw_dir=raw_dir)
        panel.save(pp, rec)
        print(f"{added} external answer(s) recorded" + ("" if granted else f" (external voices off: {why})"))
        return 0
    counts = panel.finish(rec, d, view, pp, repo_root / d["findings_file"], orphans=_orphans(t0), pinned=_pins(t0))   # finish
    print(json.dumps(counts, indent=2) if a.json else f"panel sealed: {counts['remove']} remove, {counts['keep']} keep, later {counts['later']}")
    return 0


def main(argv: list[str] | None = None, transport=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["prepare", "dossiers", "internal", "external", "finish", "check"])
    ap.add_argument("--definition", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--use-pin", action="store_true")
    ap.add_argument("--t0-dir")
    ap.add_argument("--out")
    ap.add_argument("--replies")
    ap.add_argument("--auth-ref", default="origin/main")
    ap.add_argument("--identity", default=None, help="the repository identity the authorization must carry (default: derived from the origin URL)")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--no-commit-ledger", action="store_true", help="tests only: do not commit the ledger before a call")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if (a.command == "dossiers" and not a.out) or (a.command == "internal" and not a.replies):
        ap.error("dossiers needs --out, internal needs --replies")
    try:
        repo_root = Path(a.repo_root).resolve()
        d = load_definition(a.definition, a.repo_root, use_pin=a.use_pin)
        view = open_view(a.repo_root, d.get("base_commit") if a.use_pin else None)
        return _run(a, d, repo_root, _t0(d, repo_root, a.t0_dir), view, transport)
    except (DefinitionError, ViewError, prec.PanelRefused, ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
        print(f"conversion_panel: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
