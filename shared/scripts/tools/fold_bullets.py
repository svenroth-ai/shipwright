#!/usr/bin/env python3
"""Former bullet fold. Notes are no longer folded into the docs; this forwards to ``route_bullets.py``.

    fold_bullets.py --project-root . --summary  # same context-load view as before
    fold_bullets.py --project-root .            # lists the waiting notes (writes nothing)
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from tools import route_bullets  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    args = [a for a in (sys.argv[1:] if argv is None else argv) if a != "--dry-run"]
    if "--summary" not in args:
        args.append("--list")
        print("Bullets are no longer folded into the documents; answer them with route_bullets.py.", file=sys.stderr)
    return route_bullets.main(args)


if __name__ == "__main__":
    sys.exit(main())
