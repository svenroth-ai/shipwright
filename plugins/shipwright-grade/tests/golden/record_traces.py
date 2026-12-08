"""Record the golden traces: ``python -m golden.record_traces`` from ``plugins/shipwright-grade/tests``.

Recording is allowed only before the freeze; afterwards a changed trace needs an approved delta.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import golden_trace as gt

from . import GOLDEN_DIR
from .scenarios import SCENARIOS, play


def main() -> int:
    if (GOLDEN_DIR / "golden.lock.json").is_file():
        print("the traces are frozen (golden.lock.json exists): nothing recorded")
        return 1
    for scenario in SCENARIOS.values():
        with tempfile.TemporaryDirectory(prefix="grade-golden-", ignore_cleanup_errors=True) as tmp:
            outcome = play(scenario, Path(tmp).resolve() / "world")
        scenario.trace_path.write_bytes(gt.dumps(outcome.trace).encode("utf-8"))
        print(scenario.trace_path.name, {k: r.exit_code for k, r in outcome.results.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
