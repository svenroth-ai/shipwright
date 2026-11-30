#!/usr/bin/env python3
"""Run ci.yml's tests as grouped, parallel jobs from ONE map (`suite.ci_groups`).

Subcommands (each a ci.yml step; run them with `uv run --with pytest`, because the root
discovery they share with the repo-root conftest imports pytest):

  matrix        print the job matrix JSON ({"include": [...]}); refuses when a test root is in
                no group, in two, or the map names a root that does not exist.
  run           run one group (one shard of it): one SERIAL pytest process per root with the
                flags the old per-root loops used; JUnit to the root's planned path (a shard to
                `.ci-junit/shards/`), coverage to `.coverage.<label>[.shard-K-of-N]`; then the
                group's tasks. Always leaves a leg sentinel in `.ci-junit/legs/`.
  gather        in the gather job: every matrix leg left its sentinel and its lane reports, and
                each sharded root's shard reports are folded into its ONE planned report after
                proving the shards partitioned one identical collection exactly once.
  known-broken  run the listed known-broken tests and report them (never gating; see ci.yml).
  check-known-broken --base-sha SHA
                the known-broken list may only shrink against the PR base.

CI stays serial inside every pytest process (test_ci_stays_SERIAL): `build_pytest` refuses
an in-process worker flag, and the map cannot carry pytest arguments at all.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess  # nosec B404 - fixed argv lists, shell=False
import sys
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2]
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))
from scripts.lib import ci_groups as cg  # noqa: E402
from scripts.lib import ci_markers as cm  # noqa: E402
from scripts.lib.suite_root_plan import plan_root  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci_test_groups_gather as gatherer  # noqa: E402

UV = ("uv", "run", "--with", "pytest", "--with", "pytest-mock")
SHARED_EXTRA = ("--with", "diff-cover==10.3.0")  # one shared/scripts/tools test drives real diff-cover
REPLAY = ("uv", "run", "--with", "pytest", "python", "shared/scripts/tools/events_replay_gate.py", "--jobs", "2")
PRE = {"warm-release-scenarios": (sys.executable, str(_SHARED / "testkit" / "warm_release_scenarios.py"))}
_SERIAL_ONLY = {"-n", "--numprocesses", "--dist", "pytest-xdist", "xdist"}


def discover(project_root: Path) -> list[str]:
    """The repo-root conftest's own discovery (ADR-045: register before exec)."""
    spec = importlib.util.spec_from_file_location("_ci_groups_conftest", project_root / "conftest.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_ci_groups_conftest"] = mod
    spec.loader.exec_module(mod)
    return sorted(p.relative_to(project_root).as_posix() for p in mod.discover_test_roots(project_root))


def gating_marker(project_root: Path, rel_root: str) -> str | None:
    """The -m expression a root's NORMAL run selects with: the plan's explicit one (a CLI -m
    replaces addopts' one), else its own pytest config's (None = everything is selected)."""
    plan = plan_root(project_root, project_root / rel_root, project_root, 0)
    try:
        return plan.marker_expr or cm.addopts_marker(plan.cwd)
    except cm.MarkerError as exc:
        raise cg.CiGroupsError(str(exc)) from exc


def load_checked(project_root: Path) -> tuple[cg.CiGroups, list[str]]:
    cfg, roots = cg.load(project_root), discover(project_root)
    gating = {r: gating_marker(project_root, r) for r in roots}
    try:
        problems = cg.check_roots(cfg, roots, gating) + cm.lane_problems(cfg.slow_lane, cfg.lane_exempt, gating)
    except cm.MarkerError as exc:
        raise cg.CiGroupsError(str(exc)) from exc
    if problems:
        raise cg.CiGroupsError("\n".join(problems))
    return cfg, roots


def build_pytest(project_root: Path, rel_root: str, targets: list[str], *, marker: str | None,
                 junit: str | None, cov_file: str | None, deselect: list[str] = (),
                 extra: tuple = ()) -> tuple[list[str], Path]:
    """argv + cwd for one serial pytest process over ONE root (never a shell string)."""
    plan = plan_root(project_root, project_root / rel_root, project_root, 0)
    cmd = [*UV]
    if cov_file:
        cmd += ["--with", "pytest-cov"]
    if rel_root.startswith("shared/"):
        cmd += [*SHARED_EXTRA]
    cmd += ["pytest", *(targets or [plan.pytest_arg]), *extra]
    if marker:
        cmd += ["-m", marker]
    for node in deselect:
        cmd += ["--deselect", node]
    if junit:
        cmd += [f"--junit-xml={junit}"]
    if cov_file:
        cmd += [f"--cov={cg.cov_source(rel_root, project_root)}",
                f"--cov-config={project_root / 'pyproject.toml'}", "--cov-report="]
    bad = [a for a in cmd if a in _SERIAL_ONLY or re.fullmatch(r"-n=?\S+|--(numprocesses|dist)=\S*|-pxdist", a)]
    if bad:
        raise cg.CiGroupsError(f"refusing in-process worker flag(s) {bad} in CI: it stays serial")
    for t in targets:
        if not (plan.cwd / t.split("::", 1)[0]).exists():
            raise cg.CiGroupsError(f"{t} does not exist under {plan.cwd}")
    return cmd, plan.cwd


def _in_cwd(node: str, cwd: Path, project_root: Path) -> str:
    """A repo-relative node id as the root's own pytest (run from `cwd`) names it."""
    path, _, rest = node.partition("::")
    rel = (project_root / path).relative_to(cwd).as_posix()
    return f"{rel}::{rest}" if rest else rel


def _exec(cmd: list[str], cwd: Path, env_extra: dict | None = None) -> int:
    print(f"--- {cwd}: {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env_extra or {})}, check=False).returncode  # nosec B603


def _collect_text(project_root: Path, rel_root: str, marker: str | None, verbosity: str) -> str:
    """`--collect-only` with the config's addopts DROPPED, so `verbosity` alone decides the format
    (`-q` = one node id per line, `-qq` = `path: count` per file) whatever a root's addopts say;
    the selection a root's addopts would have made is passed explicitly as `marker`."""
    cmd, cwd = build_pytest(project_root, rel_root, [], marker=marker, junit=None, cov_file=None,
                            extra=("--collect-only", "-o", "addopts=", verbosity, "-p", "no:cacheprovider"))
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False)  # nosec B603
    out, err = (b.decode("utf-8", errors="replace") for b in (proc.stdout, proc.stderr))
    if proc.returncode not in (0, 5):  # 5 = nothing selected; anything else (a collection error) fails
        sys.stdout.write(out[-6000:] + err[-3000:])
        raise cg.CiGroupsError(f"collecting {rel_root} failed (pytest exit {proc.returncode}) - "
                               "a file that cannot be collected must not silently drop out of every shard")
    return out


def _collect(project_root: Path, rel_root: str, marker: str | None) -> dict[str, int]:
    counts = cg.parse_collect_counts(_collect_text(project_root, rel_root, marker, "-qq"))
    if not counts:
        raise cg.CiGroupsError(f"collecting {rel_root} for sharding found no test file")
    return counts


def run_root(project_root: Path, group: cg.Group, rel_root: str, shard: int, plan_path: Path,
             cov_dir: Path) -> int:
    """A root's GATING run: its normal selection, never a known_broken deselect."""
    plan = plan_root(project_root, project_root / rel_root, project_root, 0)
    junit = gatherer.junit_out(plan_path, rel_root)
    cov = (str(cov_dir.resolve() / f".coverage.{cg.coverage_label(rel_root)}")
           if cg.cov_source(rel_root, project_root) else None)
    targets: list[str] = []
    if group.shards > 1:
        counts = _collect(project_root, rel_root, gating_marker(project_root, rel_root))
        targets = cg.partition(counts, group.shards)[shard - 1]
        junit = str(cg.shard_junit(project_root, junit, shard, group.shards))
        cov = cov and cov + cg.shard_suffix(shard, group.shards)
        record = cg.shard_record(project_root, rel_root, shard, group.shards)
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps({"root": rel_root, "digest": cg.collection_digest(counts),
                                      "all": sorted(counts), "files": targets}, indent=1), encoding="utf-8")
        print(f"shard {shard}/{group.shards} of {rel_root}: {len(targets)} of {len(counts)} file(s), "
              f"{sum(counts[t] for t in targets)} of {sum(counts.values())} test(s)", flush=True)
    cmd, cwd = build_pytest(project_root, rel_root, targets, marker=plan.marker_expr, junit=junit,
                            cov_file=cov, extra=("-v",))
    return _exec(cmd, cwd, {"COVERAGE_FILE": cov} if cov else None)


def _broken_under(cfg: cg.CiGroups, rel_root: str, roots: list[str]) -> list[str]:
    return [n for n in sorted(cfg.known_broken) if cg.root_of_node(n, roots) == rel_root]


def run_slow_lane(project_root: Path, cfg: cg.CiGroups, roots: list[str]) -> tuple[int, list[str]]:
    """The tests each lane root's normal selection deselects, minus the known-broken ones (the
    ONLY place that list deselects anything). Not coverage-measured and outside the JUnit plan:
    its reports go to `.ci-junit/lanes/` and are never staged as manifest evidence."""
    rc, reports = 0, []
    for rel_root, marker in sorted(cfg.slow_lane.items()):
        cwd = plan_root(project_root, project_root / rel_root, project_root, 0).cwd
        broken, whole = _broken_under(cfg, rel_root, roots), cfg.lane_whole_files.get(rel_root, ())
        listed: set[str] = set()
        if broken or whole:
            listed = {ln.strip() for ln in _collect_text(project_root, rel_root, marker, "-q").splitlines()
                      if "::" in ln}
            missing = [n for n in broken if _in_cwd(n, cwd, project_root) not in listed]
            if missing:
                raise cg.CiGroupsError(f"known_broken id(s) {missing} are not in the slow lane of {rel_root} "
                                       "(the list only exempts slow-lane tests)")
            # --deselect matches by PREFIX: an entry must not also drop another test whose id extends it
            swept = sorted(x for n in broken for x in listed if x != (b := _in_cwd(n, cwd, project_root))
                           and x.startswith(b) and not x.startswith(b + "["))
            if swept:
                raise cg.CiGroupsError(f"known_broken entries would also deselect {swept} in {rel_root} "
                                       "(pytest --deselect matches by prefix) - rename the test or list it")
        targets, lane_marker = [], marker
        if whole:  # a gate whose tests span markers needs them in ONE session: those files run whole, here
            files = [_in_cwd(f, cwd, project_root) for f in whole]
            targets = sorted({*files, *(n for n in listed if n.split("::", 1)[0] not in files)})
            lane_marker = "slow or not slow"  # the targets ARE the selection (and override the addopts -m)
        junit = project_root / cg.LANE_DIR / f"slow-{cg.coverage_label(rel_root)}.xml"
        cmd, cwd = build_pytest(project_root, rel_root, targets, marker=lane_marker, junit=str(junit), cov_file=None,
                                deselect=[_in_cwd(n, cwd, project_root) for n in broken], extra=("-v",))
        code = _exec(cmd, cwd)
        if code == 5:  # nothing selected under this root: no report to expect
            continue
        reports.append(junit.relative_to(project_root).as_posix())
        rc = rc or code
    return rc, reports


def cmd_matrix(args) -> int:
    cfg, _ = load_checked(args.project_root)
    print(json.dumps({"include": cg.matrix(cfg)}))
    return 0


def cmd_run(args) -> int:
    root = args.project_root
    cfg, roots = load_checked(root)
    group = cfg.group(args.group)
    if not 1 <= args.shard <= group.shards:
        raise cg.CiGroupsError(f"shard {args.shard} is outside 1..{group.shards} of {group.id}")
    failed, lanes = [t for t in group.tasks if t in cg.PRE_TASKS and _exec(list(PRE[t]), root)], []
    for rel_root in group.roots:
        if run_root(root, group, rel_root, args.shard, args.plan, args.cov_dir):
            failed.append(rel_root)
    for task in (t for t in group.tasks if t not in cg.PRE_TASKS):
        if task == "events-replay-gate":
            code = _exec(list(REPLAY), root)
        else:
            code, lanes = run_slow_lane(root, cfg, roots)
        if code:
            failed.append(task)
    sentinel = cg.leg_sentinel(root, group.id, args.shard, group.shards)
    sentinel.parent.mkdir(parents=True, exist_ok=True)
    sentinel.write_text(json.dumps({"group": group.id, "shard": args.shard, "roots": list(group.roots),
                                    "tasks": list(group.tasks), "lane_reports": lanes, "failed": failed},
                                   indent=1), encoding="utf-8")
    print(f"group {group.id} shard {args.shard}/{group.shards}: " + (f"FAILED {failed}" if failed else "all green"))
    return 1 if failed else 0


def cmd_gather(args) -> int:
    cfg, _ = load_checked(args.project_root)
    for line in gatherer.gather(args.project_root, cfg, args.plan):
        print(line)
    return 0


def cmd_known_broken(args) -> int:
    root = args.project_root
    cfg, roots = load_checked(root)
    rc = 0
    for rel_root in sorted({cg.root_of_node(n, roots) for n in cfg.known_broken}):
        cwd = plan_root(root, root / rel_root, root, 0).cwd
        targets = [_in_cwd(n, cwd, root) for n in _broken_under(cfg, rel_root, roots)]
        cmd, cwd = build_pytest(root, rel_root, targets, marker="slow or not slow", junit=None,
                                cov_file=None, extra=("-v",))
        rc = _exec(cmd, cwd) or rc
    for node, reason in sorted(cfg.known_broken.items()):
        print(f"::warning title=known-broken test (not gating)::{node} - {reason}")
    return rc


def cmd_check_known_broken(args) -> int:
    rc, msg = gatherer.check_known_broken(args.project_root, cg.load(args.project_root), args.base_sha)
    print(msg, file=sys.stderr if rc else sys.stdout)
    return rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-root", type=lambda p: Path(p).resolve(), default=Path(".").resolve())
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("matrix").set_defaults(func=cmd_matrix)
    p = sub.add_parser("run")
    p.add_argument("--group", required=True)
    p.add_argument("--shard", type=int, default=1)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--cov-dir", type=Path, default=Path(".cov-data"))
    p.set_defaults(func=cmd_run)
    g = sub.add_parser("gather")
    g.add_argument("--plan", type=Path, required=True)
    g.set_defaults(func=cmd_gather)
    sub.add_parser("known-broken").set_defaults(func=cmd_known_broken)
    k = sub.add_parser("check-known-broken")
    k.add_argument("--base-sha", required=True)
    k.set_defaults(func=cmd_check_known_broken)
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except cg.CiGroupsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
