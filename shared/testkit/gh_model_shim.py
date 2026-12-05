"""A timestamping front for shared/testkit/gh_stub.py, used by the full (model) runs.

Two entry routes, both land on the SAME stub (state.json + argv.jsonl unchanged, so the golden trace is comparable):
* ``--via=seam``: the SHIPWRIGHT_TEST_GH_ARGV_PREFIX route the release scripts use;
* ``--via=bare``: a bare ``gh`` found on PATH (the sh / .cmd shims in <out>/ghbin): typed by the model, or called by a script that
  found the shim, the log cannot tell which. Unlike the testkit shim this one is NOT "logged out": a model types
  ``gh pr create`` literally, and the full run must see what that does.
Each call is also appended to ``<stub>/timed_gh.jsonl`` with wall-clock start/end, so push order can be interleaved
with the bare remote's reflog. Standard library only.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path


def main() -> int:
    args = sys.argv[1:]
    via, testkit = "bare", ""
    while args and args[0].startswith("--via=") or args and args[0].startswith("--testkit="):
        flag = args.pop(0)
        if flag.startswith("--via="):
            via = flag[6:]
        else:
            testkit = flag[10:]
    sys.path.insert(0, testkit)
    import gh_stub  # noqa: E402

    os.environ.pop(gh_stub.UNSEAMED_ENV, None)
    start = time.time()
    code = gh_stub.main(args)
    sys.stdout.flush()
    state = os.environ.get(gh_stub.STATE_ENV)
    if state:
        with (Path(state) / "timed_gh.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"t0": start, "t1": time.time(), "via": via, "argv": args, "exit": code,
                                  "cwd": os.getcwd()}) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
