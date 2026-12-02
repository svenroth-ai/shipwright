#!/usr/bin/env python3
"""MAINTAINER TOOL (WSL side of f0_wsl.py): run one command inside one slot of the
per-user F0 pool, using the admission code of a shipwright checkout (#1151 or later).

Used for repos without a ``suite`` block (shipwright-webui, leadwright) so parallel runs
across repos share the one pool. Imports ``shared/`` read-only; changes nothing there.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shipwright-root", required=True, type=Path)
    ap.add_argument("--cwd", required=True, type=Path)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--weight", type=int, default=4)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    argv = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not argv:
        print("f0_wsl_slot: no command given", file=sys.stderr)
        return 79
    sys.path.insert(0, str(a.shipwright_root / "shared"))
    import os
    from scripts.tools.suite_host_resources import F0_LEASE_HELD, heavy_test_slot  # noqa: E402
    from scripts.tools.suite_process import run_process  # noqa: E402

    cwd = a.cwd.resolve()
    env = dict(os.environ)
    with heavy_test_slot(cwd, purpose="f0-wsl", run_id=a.run_id, weight=a.weight) as grant:
        if grant.track_scope is None:
            print("f0_wsl_slot: no scoped admission available (systemd user manager?)", file=sys.stderr)
            return 79
        env[F0_LEASE_HELD] = f"f0-wsl:{grant.weight}"
        res = run_process(argv, cwd=cwd, env=env, log_path=None, timeout=None,
                          scope_slot=(grant.ticket, grant.track_scope))
    return 124 if res.timed_out else res.returncode

if __name__ == "__main__":
    raise SystemExit(main())
