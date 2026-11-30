#!/usr/bin/env python3
"""windows-tests.yml's matrix and legs, from `suite.ci_groups.windows` (rules: lib/ci_groups_windows.py).

Subcommands (run with `uv run --with pytest`, like ci_test_groups.py: the root discovery imports pytest):

  matrix                      print the job matrix JSON ({"include": [...]}); refuses when a shared test root is in
                              no Windows group, in two, or the block names a root that is not one.
  run --group G --shard K     run one Windows leg: per root of the group one pytest process with the root's normal
                              selection (-m) and, for a root in the suite's xdist allowlist, its in-process workers
                              capped at the runner's cores; a sharded root runs only its shard's files (the same
                              deterministic split as ci.yml's shards). No JUnit plan, no coverage, no tasks: this
                              job is not a required check; the only thing a leg hands on is, per sharded root,
                              a shard record (RECORD_DIR) for the check below.
  check-shards --dir D        the aggregator's proof that every sharded root's shards, each partitioned on its
                              own runner, covered ONE identical collection exactly once (ci.yml's gather proves
                              the same for its shards): a missing shard, a different collection, a file in two
                              shards or in none fails.

ci.yml never calls this tool, so its serial rule (test_ci_stays_SERIAL) is untouched.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci_test_groups as runner  # noqa: E402  (puts shared/ on sys.path)
from scripts.lib import ci_groups_windows as cw  # noqa: E402

cg = runner.cg
RECORD_DIR = ".ci-windows"


def load_checked(project_root: Path) -> tuple:
    groups = cw.load(project_root)
    problems = cw.check_roots(groups, runner.discover(project_root))
    if problems:
        raise cg.CiGroupsError("\n".join(problems))
    return groups


def build_pytest(project_root: Path, rel_root: str, targets: list[str]) -> tuple[list[str], Path]:
    """argv + cwd of one root's pytest on a Windows leg (never a shell string). Provisions every package the shared
    roots need: the coverage TOOLING tests hard-fail in CI without pytest-cov/coverage/diff-cover."""
    plan = runner.plan_root(project_root, project_root / rel_root, project_root, 0)
    marker, n = runner.gating_marker(project_root, rel_root), cw.workers(project_root, rel_root)
    for t in targets:
        if not (plan.cwd / t.split("::", 1)[0]).exists():
            raise cg.CiGroupsError(f"{t} does not exist under {plan.cwd}")
    if targets:  # a shard's ~400 files would near Windows' 32k command-line limit: pytest reads them from a file
        args_file = project_root / RECORD_DIR / f"{cg.coverage_label(rel_root)}-targets.txt"
        args_file.parent.mkdir(parents=True, exist_ok=True)
        args_file.write_text("".join(f"{t}\n" for t in targets), encoding="utf-8")
        targets = [f"@{args_file}"]
    cmd = [*runner.UV, "--with", "pytest>=8.2", "--with", "pytest-cov", "--with", "coverage", *runner.SHARED_EXTRA,
           *(("--with", "pytest-xdist") if n else ()), "pytest", *(targets or [plan.pytest_arg]), "-v",
           *(("-m", marker) if marker else ()), *(("-n", str(n)) if n else ())]
    return cmd, plan.cwd


def cmd_matrix(args) -> int:
    print(json.dumps({"include": cw.windows_matrix(load_checked(args.project_root))}))
    return 0


def cmd_run(args) -> int:
    root = args.project_root
    group = cw.group(load_checked(root), args.group)
    if not 1 <= args.shard <= group.shards:
        raise cg.CiGroupsError(f"shard {args.shard} is outside 1..{group.shards} of {group.id}")
    failed = []
    for rel_root in group.roots:
        targets: list[str] = []
        if group.shards > 1:
            counts = runner._collect(root, rel_root, runner.gating_marker(root, rel_root))
            targets = cg.partition(counts, group.shards)[args.shard - 1]
            record = root / args.records / f"{cg.coverage_label(rel_root)}-{args.shard}-of-{group.shards}.json"
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(json.dumps({"root": rel_root, "shard": args.shard, "of": group.shards,
                                          "digest": cg.collection_digest(counts), "all": sorted(counts),
                                          "files": sorted(targets)}), encoding="utf-8")
            print(f"shard {args.shard}/{group.shards} of {rel_root}: {len(targets)} of {len(counts)} file(s), "
                  f"{sum(counts[t] for t in targets)} of {sum(counts.values())} test(s)", flush=True)
        cmd, cwd = build_pytest(root, rel_root, targets)
        if runner._exec(cmd, cwd):
            failed.append(rel_root)
    print(f"windows group {group.id} shard {args.shard}/{group.shards}: "
          + (f"FAILED {failed}" if failed else "all green"))
    return 1 if failed else 0


def shard_problems(groups, records: list[dict]) -> list[str]:
    """Why the shard records do not prove one exact cover per sharded root (empty: they do)."""
    problems = []
    for group in groups:
        if group.shards < 2:
            continue
        for rel_root in group.roots:
            mine = {r["shard"]: r for r in records if r.get("root") == rel_root and r.get("of") == group.shards}
            missing = sorted(set(range(1, group.shards + 1)) - set(mine))
            if missing:
                problems.append(f"{rel_root}: no shard record from shard(s) {missing} of {group.shards}")
                continue
            if len({(r["digest"], tuple(r["all"])) for r in mine.values()}) != 1:
                problems.append(f"{rel_root}: the shards collected different test sets (runners disagree)")
                continue
            seen: dict[str, int] = {}
            for k, r in sorted(mine.items()):
                for f in r["files"]:
                    if f in seen:
                        problems.append(f"{rel_root}: {f} ran in shard {seen[f]} and shard {k}")
                    seen[f] = k
            unrun = sorted(set(mine[1]["all"]) - set(seen))
            if unrun or set(seen) - set(mine[1]["all"]):
                problems.append(f"{rel_root}: shards do not cover the collection exactly (unrun: {unrun[:5]})")
    return problems


_RECORD_KEYS = {"root": str, "shard": int, "of": int, "digest": str, "all": list, "files": list}


def read_records(folder: Path) -> tuple[list[dict], list[str]]:
    """The shard records in ``folder`` and, for each file that is not one, why."""
    records, problems = [], []
    for f in sorted(Path(folder).glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(f"{f.name}: not a shard record ({exc.__class__.__name__})")
            continue
        if not isinstance(r, dict) or any(not isinstance(r.get(k), t) for k, t in _RECORD_KEYS.items()):
            problems.append(f"{f.name}: not a shard record (keys {sorted(_RECORD_KEYS)})")
            continue
        records.append(r)
    return records, problems


def cmd_check_shards(args) -> int:
    records, problems = read_records(Path(args.dir))
    problems += shard_problems(cw.load(args.project_root), records)
    for line in problems:
        print(f"ERROR: {line}", file=sys.stderr)
    print(f"{len(records)} shard record(s): " + ("NOT one exact cover" if problems else "one exact cover per root"))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-root", type=lambda p: Path(p).resolve(), default=Path(".").resolve())
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("matrix").set_defaults(func=cmd_matrix)
    r = sub.add_parser("run")
    r.add_argument("--group", required=True)
    r.add_argument("--shard", type=int, default=1)
    r.add_argument("--records", type=Path, default=Path(RECORD_DIR), help="where a sharded root's record goes")
    r.set_defaults(func=cmd_run)
    c = sub.add_parser("check-shards")
    c.add_argument("--dir", required=True)
    c.set_defaults(func=cmd_check_shards)
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except cg.CiGroupsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
