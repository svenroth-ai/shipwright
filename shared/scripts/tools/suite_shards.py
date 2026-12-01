"""Plan and fold the canonical shared-test file partition locally."""

from __future__ import annotations

import json
import shutil
import time
import xml.etree.ElementTree as ET  # nosec B405 - builds output only
from collections import Counter
from dataclasses import replace
from threading import Event
from pathlib import Path, PurePosixPath

from scripts.lib import ci_groups
from scripts.tools.suite_attempts import map_attempts
from scripts.tools.suite_failed_only import read_junit

SHARED_ROOT = "shared/tests"
SHARD_FAILURE_REPORT = "failed-shards.xml"
SPARSE_NOTICE = "Fewer selected files than CI parts; running one unsplit attempt."


def partition_shared(files: dict[str, int], root: Path, count: int) -> tuple[tuple[str, ...], ...]:
    if not isinstance(files, dict) or not files:
        raise ci_groups.CiGroupsError("missing selected shared test inventory")
    for name, size in files.items():
        path = PurePosixPath(name)
        if (type(size) is not int or size < 1 or path.as_posix() != name
                or not name.startswith(SHARED_ROOT + "/") or ".." in path.parts
                or not (root / path).is_file()):
            raise ci_groups.CiGroupsError(f"unexpected shared collection path: {name!r}")
    return tuple(tuple(part) for part in ci_groups.partition(files, count))


def configured_count(suite: dict) -> int:
    if "ci_groups" not in suite:
        return 1
    cfg = ci_groups.parse(suite["ci_groups"])
    return next((group.shards for group in cfg.groups if group.roots == (SHARED_ROOT,)), 1)


def fold_reports(paths: list[Path], out: Path | None, expected: list[dict[str, int]], codes: list[int]) -> ET.Element:
    top = ET.Element("testsuites")
    seen = set()
    for path, count, rc in zip(paths, expected, codes, strict=True):
        tree = read_junit(path)
        if tree is None:
            raise ValueError(f"unreadable shard JUnit report: {path}")
        root = tree.getroot()
        suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
        cases = [case for suite in suites for case in suite.findall("testcase")]
        keys = {(case.get("classname"), case.get("name")) for case in cases}
        if root.tag not in ("testsuite", "testsuites") or not keys or any(not cls or not name for cls, name in keys):
            raise ValueError(f"missing usable test cases in {path}")
        if seen & keys or (rc == 0 and len(keys) != len(cases)):
            raise ValueError(f"duplicate test case in shard evidence: {path}")
        files = Counter((case.get("file") or "").replace("\\", "/") for case in cases)
        if files.keys() - count.keys() or (rc == 0 and files != count):
            raise ValueError(f"shard JUnit files or counts differ from collected partition: {path}")
        has_failure = any(case.find("error") is not None or case.find("failure") is not None
                          for case in cases)
        if has_failure != (rc == 1):
            raise ValueError(f"shard JUnit verdict disagrees with exit status: {path}")
        seen.update(keys)
        top.extend(suites)
    if out is not None:
        ET.ElementTree(top).write(out, encoding="utf-8", xml_declaration=True)
    return top


def publish_coverage(paths: list[Path], destination: Path) -> None:
    families = [[p for p in [base, *sorted(base.parent.glob(base.name + ".*"))]
                 if p.is_file() and p.stat().st_size] for base in paths]
    if not all(families):
        raise ValueError("shared test shard is missing its coverage data")
    written = []
    try:
        for index, (base, sources) in enumerate(zip(paths, families, strict=True)):
            for source in sources:
                suffix = source.name.removeprefix(base.name)
                out = destination.with_name(f"{destination.name}.part{index}{suffix}")
                written.append(out)
                shutil.copyfile(source, out)
    except OSError:
        for out in written:
            out.unlink(missing_ok=True)
        raise


def execute_shards(execute, unit, root, workers, tmp, timeout, cancel, *, count):
    """One collected file partition, distinct attempts, one logical verdict."""
    cancel = cancel if cancel is not None else Event()
    started = time.monotonic()
    collection = replace(unit, cov_args=(), cov_file=None)
    inventory = tmp / "collect" / "inventory.json"
    result = execute(collection, root, None, inventory.parent, timeout, cancel,
                     extra_args=("--collect-only", "-p",
                                 "shipwright_f0_inventory", "--f0-inventory", str(inventory)))
    rc, output, secs, _, truncated, cancelled = result
    if rc:
        return 2, "Shared test collection failed:\n" + output, secs, False, truncated, cancelled
    try:
        expected = json.loads(inventory.read_text(encoding="utf-8"))
        sparse = isinstance(expected, dict) and 0 < len(expected) < count
        parts = partition_shared(expected, root, 1 if sparse else count)
    except (OSError, ValueError) as exc:
        return 2, f"Invalid shared test inventory: {exc}", secs, False, False, False
    if sparse:
        rc, log, duration, ran, truncated, cancelled = execute(
            unit, root, None, tmp, timeout, cancel, extra_args=("-o", "junit_family=xunit1"))
        if not cancelled and rc in (0, 1):
            try:
                fold_reports([tmp / "r.xml"], None, [expected], [rc])
            except (OSError, ValueError) as exc:
                return 2, f"Invalid unsplit evidence: {exc}\n{log}", secs + duration, False, truncated, False
        return rc, f"{SPARSE_NOTICE}\n{log}", secs + duration, ran, truncated, cancelled
    dirs = [tmp / f"part{idx}" for idx in range(count)]
    coverage = [directory / ".cov" for directory in dirs] if unit.cov_file else []
    units = [replace(unit, targets=files, cov_file=str(coverage[idx]) if coverage else None)
             for idx, files in enumerate(parts)]

    def run_part(item):
        part, directory = item
        return execute(part, root, None, directory, timeout, cancel,
                       extra_args=("-o", "junit_family=xunit1"))

    outcomes = map_attempts(run_part, zip(units, dirs, strict=True),
                            width=min(workers, count), cancel=cancel)
    seconds = time.monotonic() - started
    logs = "\n".join(f"Part {i+1}:\n{item[1]}" for i, item in enumerate(outcomes))
    if any(item[5] for item in outcomes):
        return 130, logs, seconds, False, False, True
    report = tmp / "r.xml"
    counts = [{file: expected[file] for file in part} for part in parts]
    reports = [directory / "r.xml" for directory in dirs]
    codes = [item[0] for item in outcomes]
    failing = 1 in codes
    if failing:
        # Preserve independently valid red reports even if a sibling had an infra fault.
        red = ET.Element("testsuites")
        for index, (path, count, rc) in enumerate(zip(reports, counts, codes, strict=True), 1):
            if rc != 1:
                continue
            try:
                red.extend(fold_reports([path], None, [count], [1]))
            except (OSError, ValueError) as exc:
                logs += f"\nInvalid red evidence for part {index}: {exc}"
        if len(red):
            ET.ElementTree(red).write(tmp / SHARD_FAILURE_REPORT, encoding="utf-8")
    if any(item[0] not in (0, 1) or not item[3] for item in outcomes):
        return 2, logs, seconds, False, False, False
    try:
        fold_reports(reports, report, counts, codes)
        if not failing and unit.cov_file:
            publish_coverage(coverage, Path(unit.cov_file))
    except (OSError, ValueError) as exc:
        report.unlink(missing_ok=True)
        return 2, f"Invalid shared shard evidence: {exc}\n{logs}", seconds, False, False, False
    return int(failing), logs, seconds, True, any(item[4] for item in outcomes), False


def sharded_execution(execute, count):
    if count < 2:
        return execute

    def run(unit, root, workers, tmp, timeout=None, cancel=None, **kw):
        # A genuine test failure must be verified in one process: serial shards
        # would reset session fixtures and could conceal an order-dependent failure.
        if unit.id != SHARED_ROOT or workers is None or kw:
            return execute(unit, root, workers, tmp, timeout, cancel, **kw)
        return execute_shards(execute, unit, root, workers, tmp, timeout, cancel, count=count)

    return run
