"""The CI test-group map (`suite.ci_groups` in shipwright_test_config.json) - pure half.

ci.yml runs its tests as a matrix of grouped jobs. WHICH test root runs in WHICH job is
decided here, once, never by hand in YAML: `tools/ci_test_groups.py` prints the matrix from
this map, runs one group, and merges the JUnit reports of a root split into file shards (F0 can read it too).

Rules this module enforces (every one is a refusal, never a silent default):

* every discovered test root is in exactly one group, and the map names no other root;
* a sharded group holds exactly one root and no tasks but PRE_TASKS (a shard is a slice of ONE root);
* group ids are plain labels (they become job names and env values, never shell code);
* the map carries no pytest arguments at all: CI stays serial inside each pytest process
  (`tests/test_f0_ci_parity.py::test_ci_stays_SERIAL`), so there is nothing to configure.

Stdlib only. ASCII-only messages (a cp1252 console must be able to print them).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402

LABEL = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
#: Non-root work a group may carry (closed: an unknown name is a typo); PRE_TASKS run BEFORE its roots.
TASKS, PRE_TASKS = ("events-replay-gate", "slow-lane", "warm-release-scenarios"), ("warm-release-scenarios",)
_GROUP_KEYS = {"roots", "shards", "scanners", "tasks", "_comment"}
_TOP_KEYS = {"groups", "slow_lane", "lane_exempt", "lane_whole_files", "known_broken", "_comment"}
#: A known-broken reason must name the triage card that owes the fix.
TRIAGE_ID = re.compile(r"\btrg-[0-9a-f]{8}\b")
#: `path/to/test_x.py: 12` - pytest's per-file count at verbosity -2 (`--collect-only -qq`, addopts dropped).
_COUNT_LINE = re.compile(r"^(\S[^:]*\.py): (\d+)$")


class CiGroupsError(ValueError):
    """The map is absent, malformed, or disagrees with the test roots on disk."""


@dataclass(frozen=True)
class Group:
    id: str
    roots: tuple[str, ...]
    shards: int = 1
    scanners: bool = False
    tasks: tuple[str, ...] = ()


@dataclass(frozen=True)
class CiGroups:
    groups: tuple[Group, ...]
    slow_lane: dict[str, str] = field(default_factory=dict)
    known_broken: dict[str, str] = field(default_factory=dict)
    #: root -> why the tests its normal run deselects run elsewhere (never in this workflow)
    lane_exempt: dict[str, dict] = field(default_factory=dict)
    #: root -> test files its slow lane runs WHOLE, in the one lane session (a gate spanning markers)
    lane_whole_files: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def group(self, gid: str) -> Group:
        for g in self.groups:
            if g.id == gid:
                return g
        raise CiGroupsError(f"no CI group {gid!r}; known: {[g.id for g in self.groups]}")

    def root_to_group(self) -> dict[str, str]:
        return {root: g.id for g in self.groups for root in g.roots}


def _obj(value: object, where: str) -> dict:
    if not isinstance(value, dict):
        raise CiGroupsError(f"{where} must be a JSON object")
    return value


def parse(raw: object) -> CiGroups:
    """Validate the `suite.ci_groups` value (structure only; roots are checked separately)."""
    top = _obj(raw, "suite.ci_groups")
    unknown = sorted(set(top) - _TOP_KEYS)
    if unknown:
        raise CiGroupsError(f"unknown key(s) in suite.ci_groups: {unknown}")
    groups: list[Group] = []
    for gid, spec in _obj(top.get("groups"), "suite.ci_groups.groups").items():
        where = f"suite.ci_groups.groups[{gid!r}]"
        if not LABEL.fullmatch(gid):
            raise CiGroupsError(f"{where}: id must match {LABEL.pattern}")
        spec = _obj(spec, where)
        bad = sorted(set(spec) - _GROUP_KEYS)
        if bad:
            raise CiGroupsError(f"{where}: unknown key(s) {bad} (pytest arguments are not configurable: CI stays serial)")
        roots, tasks, shards = spec.get("roots", []), spec.get("tasks", []), spec.get("shards", 1)
        if not isinstance(roots, list) or not all(isinstance(r, str) and r for r in roots):
            raise CiGroupsError(f"{where}.roots must be a list of repo-relative test roots")
        if not isinstance(tasks, list) or any(t not in TASKS for t in tasks):
            raise CiGroupsError(f"{where}.tasks must be a list drawn from {list(TASKS)}")
        if isinstance(shards, bool) or not isinstance(shards, int) or shards < 1:
            raise CiGroupsError(f"{where}.shards must be a positive integer")
        if shards > 1 and (len(roots) != 1 or set(tasks) - set(PRE_TASKS)):
            raise CiGroupsError(f"{where}: a sharded group holds exactly one root and no tasks but {list(PRE_TASKS)}")
        if not roots and not set(tasks) - set(PRE_TASKS):
            raise CiGroupsError(f"{where}: an empty group runs nothing")
        groups.append(Group(gid, tuple(roots), shards, bool(spec.get("scanners", False)), tuple(tasks)))
    if not groups:
        raise CiGroupsError("suite.ci_groups.groups is empty")
    lane = {k: v for k, v in _obj(top.get("slow_lane", {}), "suite.ci_groups.slow_lane").items()}
    if not all(isinstance(v, str) and v.strip() for v in lane.values()):
        raise CiGroupsError("suite.ci_groups.slow_lane maps a root to a non-empty marker expression")
    exempt = {k: v for k, v in _obj(top.get("lane_exempt", {}), "suite.ci_groups.lane_exempt").items()
              if k != "_comment"}
    if not all(isinstance(v, dict) and set(v) == {"deselects", "runs_in"} and all(
            isinstance(x, str) and x.strip() for x in v.values()) for v in exempt.values()):
        raise CiGroupsError("suite.ci_groups.lane_exempt maps a root to {deselects: <its -m>, runs_in: <where>}")
    if set(exempt) & set(lane):
        raise CiGroupsError(f"roots both in slow_lane and lane_exempt: {sorted(set(exempt) & set(lane))}")
    broken = {k: v for k, v in _obj(top.get("known_broken", {}), "suite.ci_groups.known_broken").items()
              if k != "_comment"}
    for node, reason in broken.items():
        if "::" not in node or not isinstance(reason, str) or not TRIAGE_ID.search(reason):
            raise CiGroupsError(f"known_broken[{node!r}] must be a node id with a reason naming its trg- card")
    if any(t == "slow-lane" for g in groups for t in g.tasks) != bool(lane):
        raise CiGroupsError("a slow_lane needs exactly the group that carries the 'slow-lane' task, and vice versa")
    whole = {k: v for k, v in _obj(top.get("lane_whole_files", {}), "lane_whole_files").items() if k != "_comment"}
    if not all(k in lane and isinstance(v, list) and v and all(isinstance(f, str) and f.startswith(k + "/")
               and f.endswith(".py") for f in v) for k, v in whole.items()):
        raise CiGroupsError("suite.ci_groups.lane_whole_files maps a slow_lane root to test files under it")
    return CiGroups(tuple(groups), lane, broken, exempt, {k: tuple(v) for k, v in whole.items()})


def load(project_root: Path) -> CiGroups:
    config = _sp.path("test_config", project_root)
    try:
        raw = json.loads(Path(config).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CiGroupsError(f"cannot read {config}: {exc}") from exc
    suite = raw.get("suite") if isinstance(raw, dict) else None
    if not isinstance(suite, dict) or "ci_groups" not in suite:
        raise CiGroupsError(f"no suite.ci_groups in {config}")
    return parse(suite["ci_groups"])


def check_roots(cfg: CiGroups, roots: list[str], gating: dict[str, str | None] | None = None) -> list[str]:
    """Every problem between the map and the discovered roots, both directions; empty = in sync.

    `gating` maps a root to the -m expression its NORMAL run uses (None = selects everything).
    A root whose normal run deselects tests needs a slow_lane entry (CI runs the rest there)
    or a lane_exempt reason - otherwise those tests would silently run nowhere."""
    problems: list[str] = []
    for root, marker in sorted((gating or {}).items()):
        if marker and root not in cfg.slow_lane and root not in cfg.lane_exempt:
            problems.append(f"test root {root} deselects '{marker}' in its normal run but has no "
                            "suite.ci_groups.slow_lane entry (or lane_exempt reason) - those tests would run nowhere")
    seen: dict[str, str] = {}
    for g in cfg.groups:
        for root in g.roots:
            if root in seen:
                problems.append(f"test root {root} is in two CI groups: {seen[root]} and {g.id}")
            seen[root] = g.id
    for root in sorted(set(roots) - set(seen)):
        problems.append(f"test root {root} is in no CI group - add it to suite.ci_groups in "
                        f"shipwright_test_config.json or CI never runs it")
    for root in sorted(set(seen) - set(roots)):
        problems.append(f"suite.ci_groups names {root}, which is not a discovered test root")
    for root in sorted((set(cfg.slow_lane) | set(cfg.lane_exempt)) - set(roots)):
        problems.append(f"suite.ci_groups.slow_lane/lane_exempt names {root}, which is not a discovered test root")
    for node in sorted(cfg.known_broken):
        if root_of_node(node, roots) is None:
            problems.append(f"known_broken {node} lies under no discovered test root")
    return problems


#: ci.yml runs its tests through this runner (check_ci_gate_coverage counts mapped roots via it).
GROUP_RUNNER = "ci_test_groups.py run"


def mapped_roots_if_run(project_root: Path, steps) -> list[str]:
    """Roots the map assigns - but only when ci.yml runs the group runner on an executable
    (uncommented) line: a map nobody runs covers nothing. `steps` carry `.workflow` / `.run`."""
    if not any(s.workflow == "ci.yml" and any(GROUP_RUNNER in ln and not ln.lstrip().startswith("#")
                                              for ln in s.run.splitlines()) for s in steps):
        return []
    return list(load(project_root).root_to_group())


def root_of_node(node: str, roots: list[str]) -> str | None:
    path = node.split("::", 1)[0]
    hits = [r for r in roots if path.startswith(r + "/")]
    return max(hits, key=len) if hits else None


def matrix(cfg: CiGroups) -> list[dict]:
    """One entry per CI job: every group, fanned out over its shards."""
    out = []
    for g in cfg.groups:
        for k in range(1, g.shards + 1):
            title = g.id if g.shards == 1 else f"{g.id} {k}-of-{g.shards}"
            out.append({"group": g.id, "shard": k, "shards": g.shards, "title": title,
                        "scanners": g.scanners})
    return out


def is_plugin_root(rel_root: str) -> bool:
    parts = rel_root.split("/")
    return len(parts) == 3 and parts[0] == "plugins" and parts[2] == "tests"


def coverage_label(rel_root: str) -> str:
    """`plugins/<name>/tests` -> `<name>` (combine_coverage remaps it onto the plugin's scripts/);
    any other root -> its path with `/` as `-` (already repo-relative). Never a dot: the
    shard suffix and pytest-cov's own suffix are dotted."""
    return rel_root.split("/")[1] if is_plugin_root(rel_root) else rel_root.replace("/", "-")


def cov_source(rel_root: str, project_root: Path) -> str | None:
    """What a root measures: a plugin its own `scripts/`, every other root `shared/`."""
    if is_plugin_root(rel_root):
        return "scripts" if (project_root / rel_root).parent.joinpath("scripts").is_dir() else None
    return "shared" if (project_root / "shared").is_dir() else None


def shard_suffix(k: int, n: int) -> str:
    return f".shard-{k}-of-{n}"


def coverage_files(cfg: CiGroups, project_root: Path) -> list[str]:
    """Every `.coverage.*` file a complete CI run hands to the gather job."""
    names = []
    for g in cfg.groups:
        for root in g.roots:
            if cov_source(root, project_root) is None:
                continue
            base = f".coverage.{coverage_label(root)}"
            names += [base] if g.shards == 1 else [base + shard_suffix(k, g.shards)
                                                   for k in range(1, g.shards + 1)]
    return sorted(names)


#: Hand-off dirs under `.ci-junit/` (uploaded with it). Shard reports and leg sentinels sit
#: OUTSIDE the plan's per-root paths, so nothing that reads plan.json ever sees them twice.
SHARD_DIR, LEG_DIR, LANE_DIR = ".ci-junit/shards", ".ci-junit/legs", ".ci-junit/lanes"


def shard_junit(project_root: Path, junit_out: str, k: int, n: int) -> Path:
    return Path(project_root) / SHARD_DIR / f"{Path(junit_out).stem}{shard_suffix(k, n)}.xml"


def shard_record(project_root: Path, rel_root: str, k: int, n: int) -> Path:
    return Path(project_root) / SHARD_DIR / f"{coverage_label(rel_root)}{shard_suffix(k, n)}.json"


def leg_sentinel(project_root: Path, group: str, k: int, n: int) -> Path:
    return Path(project_root) / LEG_DIR / f"{group}{shard_suffix(k, n)}.json"


def ci_groups_at(project_root: Path, sha: str) -> CiGroups | None:
    """The map at revision `sha`; None when that revision has no map (bootstrap)."""
    import subprocess  # nosec B404 - fixed argv

    if not sha or set(sha) == {"0"}:  # a push that created the ref has no "before"
        return None
    rel = _sp.rel_at("test_config", sha, project_root)
    proc = subprocess.run(["git", "show", f"{sha}:{rel}"], cwd=project_root, capture_output=True,
                          text=True, encoding="utf-8", check=False)  # nosec B603 B607
    if proc.returncode != 0:
        raise CiGroupsError(f"cannot read {rel} at {sha}: {proc.stderr.strip()}")
    suite = (json.loads(proc.stdout) or {}).get("suite") or {}
    if "ci_groups" not in suite:
        return None
    return parse(suite["ci_groups"])


def parse_collect_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for line in text.splitlines():
        m = _COUNT_LINE.match(line.strip())
        if m:
            counts[m.group(1).replace("\\", "/")] = int(m.group(2))
    return counts


def collection_digest(counts: dict[str, int]) -> str:
    """Every shard of a root must have partitioned the SAME collection."""
    return hashlib.sha256(json.dumps(sorted(counts.items())).encode()).hexdigest()


def partition(counts: dict[str, int], n: int) -> list[list[str]]:
    """Deterministic greedy split of files over `n` shards, balanced by test count.

    Largest file first, ties by path; each goes to the lightest shard (lowest index on a
    tie). Same input -> same output on every runner. A shard left empty is an error: a
    green job that ran nothing must never read as a pass."""
    bins: list[list[str]] = [[] for _ in range(n)]
    load_ = [0] * n
    for path, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        i = min(range(n), key=lambda j: (load_[j], j))
        bins[i].append(path)
        load_[i] += count
    if any(not b for b in bins):
        raise CiGroupsError(f"{len(counts)} test file(s) cannot fill {n} shards - lower 'shards'")
    return [sorted(b) for b in bins]
