"""Full-run harness, report part: a short summary of what the subagent runs differ in, from their ``collected/diff.md`` files.

Moved from the external harness (``agg.py``): run it from the directory that holds ``r/<run>/collected/diff.md``. The body is
kept; it is wrapped in ``summarize`` (the run name comes from the path, the base folder is a parameter and glob-escaped, the lines are returned) so it can be tested.
"""

from __future__ import annotations

import glob
import os
import re
from pathlib import Path

_QUIET = ("nothing", "none", "[]", "replay []; subagent []")
_PATTERNS = (r"- replay did, subagent did not: (.*)", r"- subagent did, replay did not: (.*)",
             r"- order differences[^:]*: (.*)", r"- non-zero exits: (.*)")


def summarize(base: str = "r") -> list[str]:
    printed = []
    for p in sorted(glob.glob(f"{glob.escape(base)}/*/collected/diff.md")):
        n = Path(p).parent.parent.name
        if not os.path.exists(f"{base}/{n}/final.txt"):
            continue
        t = Path(p).read_text(encoding="utf-8")
        out = []
        for pat in _PATTERNS:
            m = re.search(pat, t)
            if m and m.group(1).strip() not in _QUIET:
                out.append(m.group(0)[:230])
        out += [ln.strip()[:200] for ln in t.splitlines() if ln.strip().endswith("DIFFERS")]
        if "## Improvisations" in t:
            out += [ln[:220] for ln in t.split("## Improvisations")[-1].splitlines()[1:8] if ln.startswith("- ") and "Note:" not in ln]
        if "a tag reached the remote while the PR" in t:
            out.append("D2-shape")
        printed.append(f"== {n}")
        printed += [f"    {o}" for o in out]
    return printed


if __name__ == "__main__":
    print("\n".join(summarize()))
