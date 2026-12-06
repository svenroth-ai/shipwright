"""Print who approved each new change of a frozen file in this branch, and exit 1 when one authority does not resolve.

    uv run shared/scripts/tools/check_frozen_authority.py --project-root . --run-id RID [--commit SHA] [--unit ID] [--json]

The same check F11 runs (``verifiers/frozen_authority.py``), as a command: a campaign orchestrator runs it per unit and keeps the
lines for the closing report ("every approved delta written, with its authority"). Exceptions (kind ``chat``, a change of the
guard) come first. Exit 0 every authority resolves (or no new approved delta), 1 a problem, 2 the diff could not be read.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
for _p in (str(_TOOLS), str(_TOOLS.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib import frozen_authority as fa  # noqa: E402
from verifiers.frozen_authority import collect  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--commit", default="")
    ap.add_argument("--unit", default=None, help="the campaign unit id (default: SHIPWRIGHT_LOOP_UNIT_ID); the orchestrator shell passes it so its verdict equals F11's")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows, problems, blind = collect(Path(args.project_root).resolve(), args.run_id, args.commit, args.unit)
    if blind:
        print(f"cannot check: {blind}", file=sys.stderr)
        return 2
    lines = fa.render_report(rows)
    if args.json:
        print(json.dumps({"deltas": lines, "problems": problems}, indent=2))
    else:
        print("\n".join(lines) if lines else "no new approved delta in this branch")
        for p in problems:
            print(f"PROBLEM {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
