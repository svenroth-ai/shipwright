#!/usr/bin/env python3
"""check_findings_closed: report the findings of a campaign FINDINGS file that have no recorded disposition.

    uv run shared/scripts/checks/check_findings_closed.py --file <campaign>-FINDINGS.md [--json] [--advisory]
    uv run shared/scripts/checks/check_findings_closed.py --project-root <repo>        # every *-FINDINGS.md of the campaigns folder

Exit 0: every finding is closed. Exit 1: at least one is open (named). Exit 2: a file cannot be read in full (also a fence that never closes).
``--advisory`` always exits 0 for the first two (the F11 verifier list uses the same reader as a warning; the
generator's final report, G9, is the blocking caller). The line format is pinned in
``docs/plugin-conversion-rules.md`` ("Findings disposition format"). Reads only, writes nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib.findings_disposition import analyse, malformed_hint  # noqa: E402

#: Where campaign findings reports live (repo-relative). Not a root file, so not a layout-module key.
CAMPAIGNS_REL = ".shipwright/planning/campaigns"


def find_files(project_root: Path) -> list[Path]:
    return sorted((project_root / CAMPAIGNS_REL).glob("*-FINDINGS.md"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--file", action="append", default=[], help="a findings file (repeatable)")
    ap.add_argument("--project-root", help="read every *-FINDINGS.md under the campaigns folder of this repo")
    ap.add_argument("--json", action="store_true", help="print one JSON object")
    ap.add_argument("--advisory", action="store_true", help="exit 0 even when findings are open")
    args = ap.parse_args(argv)
    files = [Path(f) for f in args.file]
    if args.project_root:
        files += find_files(Path(args.project_root))
    if not files:
        print("check_findings_closed: no findings file given or found", file=sys.stderr)
        return 2
    out: dict[str, dict] = {}
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"check_findings_closed: cannot read {path}: {exc}", file=sys.stderr)
            out[path.as_posix()] = {"total": 0, "closed": 0, "open": [], "malformed": {}, "orphans": [], "duplicates": [], "repeated_ids": [],
                                    "deferred": [], "operator_decisions": [], "assigned": [], "errors": [f"cannot read: {exc}"]}
            continue
        out[path.as_posix()] = analyse(text).as_dict()
    any_open = any(r["open"] for r in out.values())
    any_error = any(r["errors"] for r in out.values())
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        for name, r in out.items():
            print(f"{name}: {r['closed']} of {r['total']} findings closed, {len(r['open'])} open")
            if r["open"]:
                print("  open: " + ", ".join(r["open"]))
            for fid, vals in r["malformed"].items():
                print(f"  malformed disposition for {fid}: " + " | ".join(vals) + malformed_hint(vals))
            if r["repeated_ids"]:
                print("  an id heads two findings (open until each has its own id): " + ", ".join(r["repeated_ids"]))
            if r["duplicates"]:
                print("  more than one Disposition line (open): " + ", ".join(r["duplicates"]))
            if r["deferred"]:
                print(f"  closed as later: {len(r['deferred'])} ({', '.join(r['deferred'])})")
            if r["operator_decisions"]:
                print(f"  closed by an operator decision (free text, not verified): {len(r['operator_decisions'])}")
            if r["assigned"]:
                print(f"  closed by a unit or card (owned, not necessarily shipped): {len(r['assigned'])}")
            for e in r["errors"]:
                print(f"  ERROR: {e}")
            if r["orphans"]:
                print("  Disposition lines naming no finding: " + ", ".join(r["orphans"]))
    if any_error:
        return 2
    return 0 if args.advisory or not any_open else 1


if __name__ == "__main__":
    sys.exit(main())
