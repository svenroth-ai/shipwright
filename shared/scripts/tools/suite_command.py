"""Build a pinned, shell-free pytest argv for one logical test root."""

from pathlib import Path

from scripts.tools.suite_gating import plugin_args
from scripts.tools.suite_units import UV_RUN, Unit


def build_command(unit: Unit, xdist_workers: int | None, report: Path | None = None,
                  basetemp: Path | None = None, cache_dir: Path | None = None,
                  extra_args: tuple[str, ...] = ()) -> list[str]:
    cmd = [*UV_RUN, "--with", "pytest", "--with", "pytest-mock"]
    for dep in unit.extra_deps:
        cmd += ["--with", dep]
    if xdist_workers:
        cmd += ["--with", "pytest-xdist"]
    cmd += ["pytest", *(unit.targets or (unit.target,)), "-q"]
    cmd += ["-o", f"cache_dir={cache_dir}"] if cache_dir else ["-p", "no:cacheprovider"]
    cmd += [*plugin_args(unit), *unit.markers, *unit.cov_args, *extra_args]
    if xdist_workers:
        cmd += ["-n", str(xdist_workers)]
    if report is not None:
        cmd += ["--junit-xml", str(report)]
    if basetemp is not None:
        cmd += ["--basetemp", str(basetemp)]
    return cmd
