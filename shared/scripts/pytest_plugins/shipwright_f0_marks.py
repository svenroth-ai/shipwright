"""pytest plugin the F0 suite runner loads with ``-p shipwright_f0_marks`` (diff-gated markers).

Loaded ONLY by ``shared/scripts/tools/run_test_suite.py`` for a unit whose gated marker is
skipped in this F0 run (``suite_gating``); CI never loads it, so CI runs every test. It
registers each marker and adds it to every collected test whose file the runner listed in
``SHIPWRIGHT_F0_MARKS`` (``{"root": <abs repo root>, "marks": {marker: [repo-rel files]}}``).
The runner expands the globs; this plugin only compares resolved paths, so the unit's own
rootdir never matters. ``tryfirst``: the marks must exist before pytest's own ``-m``
deselection runs in the same hook. A missing or malformed value is a usage error - never a
silent "nothing marked", which would quietly bring the slow tests back.

This directory holds this one module and nothing else: it is prepended to ``PYTHONPATH``,
so anything else here could shadow an import in the unit under test (guarded by a test).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

ENV = "SHIPWRIGHT_F0_MARKS"


def _load() -> tuple[Path, dict[str, set[Path]]]:
    raw = os.environ.get(ENV)
    try:
        data = json.loads(raw or "")
        root = Path(data["root"])
        marks = {m: {(root / f).resolve() for f in files} for m, files in data["marks"].items()}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise pytest.UsageError(f"{ENV} is missing or malformed ({exc!r}); the F0 runner "
                                f"sets it together with -p shipwright_f0_marks.") from exc
    return root, marks


def pytest_configure(config: pytest.Config) -> None:
    _root, marks = _load()
    config._shipwright_f0_marks = marks  # type: ignore[attr-defined]
    config._shipwright_f0_marked = {m: 0 for m in marks}  # type: ignore[attr-defined]
    for marker in marks:
        config.addinivalue_line(
            "markers", f"{marker}: F0 diff-gated slow test (shipwright_test_config.json)")


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list) -> None:
    marks = config._shipwright_f0_marks  # type: ignore[attr-defined]
    counts = config._shipwright_f0_marked  # type: ignore[attr-defined]
    for item in items:
        path = Path(str(item.path)).resolve()
        for marker, files in marks.items():
            if path in files:
                item.add_marker(getattr(pytest.mark, marker))
                counts[marker] += 1


def pytest_report_header(config: pytest.Config) -> str:
    return "shipwright_f0_marks: " + ", ".join(
        f"{m} on {len(f)} file(s)" for m, f in config._shipwright_f0_marks.items())  # type: ignore[attr-defined]


def pytest_sessionfinish(session) -> None:
    """xdist worker: hand the counts to the controller (``workeroutput`` is xdist's channel)."""
    out = getattr(session.config, "workeroutput", None)
    if out is not None:
        out[ENV] = dict(session.config._shipwright_f0_marked)  # type: ignore[attr-defined]


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error) -> None:
    """xdist controller: every worker collected the same items, so keep the largest count
    (a worker that died before collecting reports nothing)."""
    counts = node.config._shipwright_f0_marked  # type: ignore[attr-defined]
    for marker, n in (getattr(node, "workeroutput", None) or {}).get(ENV, {}).items():
        counts[marker] = max(counts.get(marker, 0), n)


def pytest_terminal_summary(terminalreporter, exitstatus, config: pytest.Config) -> None:
    counts = getattr(config, "_shipwright_f0_marked", {})
    if hasattr(config, "workeroutput"):  # a worker: the controller prints the summary
        return
    terminalreporter.write_line("shipwright_f0_marks: marked " + ", ".join(
        f"{n} test(s) {m}" for m, n in counts.items()))
    for marker, n in counts.items():
        if not n:  # files were listed, nothing collected matched: the skip did not happen
            terminalreporter.write_line(
                f"shipwright_f0_marks: WARNING marked 0 tests for '{marker}' although the "
                f"runner listed files - stale mark_files? Nothing was deselected for it.")
