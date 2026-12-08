#!/usr/bin/env python3
"""Pre-commit + CI gate that blocks bloat anti-ratchet.

Thin CLI shim over ``shared/scripts/lib/anti_ratchet.py`` (core logic).
Two measurement modes: ``--staged`` (default, pre-commit use) and
``--worktree`` (CI use). Block rules: (1) for every entry in
``shipwright_bloat_baseline.json``, if measured > entry.current → exit 1;
(2) a file the change newly pushes over its limit without an entry → exit 1
(``lib/anti_ratchet_diff.py``; ``--staged`` always, ``--worktree`` only with
``--base``). Other over-limit files outside the baseline are advisory. An ABSENT baseline →
fail-open exit 0, unless ``--require-baseline`` (this repo's own hook and CI,
R1d: a baseline missing from BOTH of its places must not pass green); a
PRESENT-but-malformed baseline → fail-closed exit 1 (a corrupt baseline must
not silently disable the gate).

# source-hash-canonical: see shared/tests/test_anti_ratchet_check_staged.py
# — webui vendored copy pins the canonical hash via this marker.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SHARED_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from lib import anti_ratchet as _ar  # noqa: E402
from lib import anti_ratchet_diff as _ard  # noqa: E402
from lib import bloat_baseline as _bb  # noqa: E402


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="anti_ratchet_check",
        description=(
            "Bloat-baseline anti-ratchet gate. Exits 1 on ratchet, "
            "0 otherwise. Modes: --staged (default, pre-commit), "
            "--worktree (CI)."
        ),
    )
    p.add_argument("--project-root", default=".", help="Repository root.")
    p.add_argument(
        "--baseline",
        default=None,
        help="Override baseline path (default: <root>/.shipwright/config/shipwright_bloat_baseline.json).",
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--staged", dest="mode", action="store_const", const="staged",
        help="Measure staged content (pre-commit use). DEFAULT.",
    )
    mode.add_argument(
        "--worktree", dest="mode", action="store_const", const="worktree",
        help="Measure files on disk (CI use).",
    )
    p.add_argument("--base", default=None,
                   help="With --worktree: also refuse files newly over their limit since merge-base(BASE, HEAD).")
    p.add_argument("--json", action="store_true", help="Emit JSON on stdout.")
    p.add_argument("--require-baseline", action="store_true",
                   help="An absent baseline fails (exit 1) instead of skipping: for a repo that has one.")
    p.set_defaults(mode="staged")
    return p


def _print_advisory(label: str, items: list[dict], key: str = "path") -> None:
    if not items:
        return
    head = ", ".join(it[key] for it in items[:5])
    tail = f" + {len(items) - 5} more" if len(items) > 5 else ""
    print(
        f"anti_ratchet_check: {label} (advisory): {head}{tail}",
        file=sys.stderr,
    )


def _fail_closed(reason: str, text: str, as_json: bool) -> int:
    print(f"anti_ratchet_check: {text} - failing closed", file=sys.stderr)
    if as_json:
        print(json.dumps({"status": "error", "reason": reason, "ratchets": []}))
    return 1


def main(argv: list[str] | None = None) -> int:
    """A Shipwright file in two places (or an unfinished move) is a fix text, never a traceback (R1e-3)."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.base is not None and args.mode != "worktree":
        parser.error("--base needs --worktree (--staged compares with HEAD)")
    try:
        return _check(args)
    except _ar.LayoutError as exc:
        return _fail_closed("layout-error", str(exc), args.json)


def _check(args: argparse.Namespace) -> int:
    project_root = Path(args.project_root).resolve()

    doc = None
    if args.mode == "staged" and args.baseline is None:
        # What the commit will carry: a baseline deleted in the index but still on disk must not pass (R1e-3).
        _ar._sp.path("bloat_baseline", project_root)   # two copies on disk are a fault whatever the index holds
        doc, state = _ar.load_staged_baseline(project_root)
        if state == "both":
            return _fail_closed("both-copies-staged", "the baseline is staged in both of its places", args.json)
        if state == "malformed":
            return _fail_closed("malformed-baseline", "the STAGED baseline is unreadable or malformed"
                                " (fix the staged copy: git add it again)", args.json)
        if state == "unmerged":
            return _fail_closed("unmerged-baseline", "the baseline has an unresolved merge conflict", args.json)
        if state == "git" and args.require_baseline:
            return _fail_closed("git-unreadable", "git could not read the index (--require-baseline)", args.json)
        if state == "absent" and args.require_baseline:
            return _fail_closed("missing-baseline", "no baseline in the index (a staged deletion? git add the baseline)"
                                " (--require-baseline: the commit would carry none)", args.json)
        if state == "git":
            print("anti_ratchet_check: git could not read the index; reading the working tree", file=sys.stderr)
    if doc is None:
        doc = _ar.load_baseline_override(project_root, args.baseline)
    if doc is None:
        baseline_path = (
            Path(args.baseline) if args.baseline is not None
            else _bb.baseline_path(project_root)
        )
        # A PRESENT-but-unreadable/malformed/wrong-shape baseline must NOT
        # silently disable the gate: fail-open here would let a real ratchet
        # sail through under a broken baseline. Fail CLOSED. A genuinely ABSENT
        # baseline (fresh repo) still fails open.
        if baseline_path.is_file():
            print(
                f"anti_ratchet_check: baseline at {baseline_path} exists but is "
                "unreadable or malformed — failing closed (a corrupt baseline must "
                "not disable the gate). Fix or regenerate it.",
                file=sys.stderr,
            )
            if args.json:
                print(json.dumps(
                    {"status": "error", "reason": "malformed-baseline", "ratchets": []}
                ))
            return 1
        if args.require_baseline:
            other = "" if args.baseline is not None else " (nor in its other place)"
            print(f"anti_ratchet_check: no baseline at {baseline_path}{other} — "
                  "failing closed (--require-baseline: the gate would have checked nothing)", file=sys.stderr)
            if args.json:
                print(json.dumps({"status": "error", "reason": "missing-baseline", "ratchets": []}))
            return 1
        if args.baseline is None:
            print(
                "anti_ratchet_check: baseline not found at "
                f"{baseline_path} — skipping check (fail-open)",
                file=sys.stderr,
            )
        if args.json:
            print(json.dumps({"status": "skipped", "ratchets": []}))
        return 0

    entries = doc.get("entries", [])
    ratchets, stale = _ar.classify_entries(project_root, entries, args.mode)
    new_crossings: list[dict] = []
    if args.mode == "worktree":
        new_crossings = _ar.scan_new_crossings(project_root, entries)

    unlisted: list[dict] = []
    if args.mode == "staged" or args.base is not None:
        try:
            unlisted = _ard.scan_unlisted(project_root, entries, args.mode, args.base)
        except _ard.DiffError as exc:
            if args.require_baseline or args.base is not None:
                return _fail_closed("diff-unreadable", str(exc), args.json)
            print(f"anti_ratchet_check: new over-limit files NOT checked: {exc}", file=sys.stderr)
        refused = {row["path"] for row in unlisted}
        new_crossings = [row for row in new_crossings if row["path"] not in refused]

    elif args.mode == "worktree":
        print("anti_ratchet_check: no --base; files newly over their limit are not checked", file=sys.stderr)

    _print_advisory("stale baseline entries", stale)
    _print_advisory("new crossings outside baseline", new_crossings)

    if args.json:
        print(json.dumps({
            "status": "block" if ratchets or unlisted else "ok",
            "ratchets": ratchets,
            "stale": stale,
            "new_crossings": new_crossings,
            "unlisted": unlisted,
            "mode": args.mode,
        }))

    if ratchets:
        _ar.emit_iron_law_block(ratchets, sys.stderr)
    if unlisted:
        _ard.emit_unlisted_block(unlisted, sys.stderr)
    return 1 if ratchets or unlisted else 0


if __name__ == "__main__":
    raise SystemExit(main())
