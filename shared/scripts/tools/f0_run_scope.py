"""Was this run's F0 a run of every test group? (``work_completed.tests.scope``)

Built on the retained-manifest readers of :mod:`stage_f0_evidence`, so the event
marker and the staged evidence judge the same run by the same signals. A new
not-full mechanism in F0 gets its reader there and its line here. The marker
describes that F0 run, not the counts beside it: readers act on ``diff`` only,
and ``full`` never promotes an event to a full suite by itself.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.tools.stage_f0_evidence import (  # noqa: E402
    StageError,
    find_published_run,
    load_and_validate_manifest,
    published_diff_gated,
    published_resumed,
    published_skipped,
)
from scripts.tools.suite_retention import SKIPPED  # noqa: E402


def published_scope(project_root: Path, run_id: str) -> str | None:
    """``"diff"`` when the newest retained F0 run of ``run_id`` shows any not-full signal
    (skipped unit, resume, gated marker), ``"full"`` when it shows none and every unit
    passed, else None: no record, or one that cannot support either claim."""
    # Never raises: another session may prune ``published/`` while it is read, and an
    # error here would cost finalization its whole event over an advisory marker.
    try:
        run_dir = find_published_run(project_root, run_id)
        if run_dir is None:
            return None
        outcomes = [entry["outcome"] for entry in load_and_validate_manifest(run_dir)]
        if (SKIPPED in outcomes or published_skipped(run_dir)
                or published_resumed(run_dir) is not None or published_diff_gated(run_dir)):
            return "diff"
    except (StageError, OSError, ValueError, AttributeError, TypeError, KeyError):
        return None
    return "full" if outcomes and all(o == "pass" for o in outcomes) else None


def stamp_scope(event: dict, project_root: Path, run_id: str) -> None:
    """Set ``event["tests"]["scope"]`` from the runner's record (F5b); a caller-typed
    value is dropped. No tests block: nothing to describe."""
    tests = event.get("tests")
    if not isinstance(tests, dict):
        return
    tests.pop("scope", None)
    scope = published_scope(Path(project_root), run_id)
    if scope is None:
        print(f"[f0_run_scope] no usable retained F0 run for {run_id!r}: tests.scope left out",
              file=sys.stderr)
        return
    tests["scope"] = scope
