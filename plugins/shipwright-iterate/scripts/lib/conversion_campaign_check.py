"""The start conditions of a conversion campaign (programme brief section 2), read as data (campaign dfp-generator, G6).

``run_check`` answers, for one plugin definition: is the ac-at-start Q1 machinery in the repository (2.1), is the plugin
cache in step with the repository (the runtime would otherwise run old code), can any FR of ``scope_frs`` still be split
(2.2 / P22: a split moves ACs between FRs and so changes the promise list), and does any open branch or worktree touch the
plugin's files (2.2 overlap). It reads and runs read-only commands; it never writes. Every problem is a dict
``{"check", "severity", "message"}``; ``severity == "blocking"`` stops ``init``, ``advisory`` is reported only.

The overlap decision comes from the touch sets of the units and from the real diffs of the open branches and worktrees
(the ``git for-each-ref`` recipe of the root-files brief); a campaign brief is advisory and never read here.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

__all__ = ["CHECKS", "Q1_ARTIFACTS", "run_check", "touch_set"]

CHECKS = ("q1", "cache-sync", "cluster", "overlap")
#: The Q1 artifacts of programme section 2.1: the verifier, the record writer and the decision module.
Q1_ARTIFACTS = (
    "shared/scripts/tools/verifiers/pre_build_ac_check.py",
    "shared/scripts/lib/ac_record.py",
    "shared/scripts/lib/ac_decision.py",
)
CACHE_SYNC_SCRIPT = "scripts/check_plugin_cache_sync.py"
_BASE_CANDIDATES = ("origin/main", "main")
_SKIP_REFS = {"HEAD", "origin", "origin/HEAD", "main", "origin/main"}

Runner = Callable[[list[str], str], tuple[int, str]]


def _problem(check: str, severity: str, message: str) -> dict:
    return {"check": check, "severity": severity, "message": message}


def run_cmd(argv: list[str], cwd: str) -> tuple[int, str]:
    """Run a read-only command; ``(returncode, stdout + stderr)``. A missing program is ``(127, reason)``."""
    try:
        r = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, f"{type(exc).__name__}: {exc}"
    # bytes, decoded as utf-8: the locale code page (cp1252 on Windows) would mangle a path with a non-ASCII name
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", errors="replace")


def touch_set(definition: dict) -> list[str]:
    """The repo-relative paths a conversion of this plugin edits: its tree, skill, prose, runtime inputs and test roots."""
    paths = [definition["plugin_root"], definition["skill_path"], *definition.get("prose_inputs", []),
             *definition.get("runtime_inputs", []), *definition["test_roots"]]
    return sorted({p.strip("/") for p in paths if p})


def _hits(files: list[str], touch: list[str]) -> list[str]:
    return sorted({f for f in files for t in touch if f == t or f.startswith(t + "/")})


def q1_problems(repo_root: str) -> list[dict]:
    missing = [a for a in Q1_ARTIFACTS if not (Path(repo_root) / a).is_file()]
    if not missing:
        return []
    return [_problem("q1", "blocking", "ac-at-start Q1 is not in this repository (missing: " + ", ".join(missing)
                     + "); a conversion unit's AC decision would not be computed")]


def cache_problems(repo_root: str, run: Runner) -> list[dict]:
    script = Path(repo_root) / CACHE_SYNC_SCRIPT
    if not script.is_file():
        return [_problem("cache-sync", "advisory", f"{CACHE_SYNC_SCRIPT} is not in this repository; the cache was not compared")]
    rc, out = run([sys.executable, str(script), "--strict", "--repo-root", repo_root], repo_root)
    if rc == 0:
        return []
    tail = " | ".join(line.strip() for line in out.strip().splitlines()[-3:]) or "no output"
    return [_problem("cache-sync", "blocking", f"the plugin cache is not in step with the repository (exit {rc}): {tail}. "
                     "Run scripts/update-marketplace.sh, then re-run")]


def cluster_problems(definition: dict, repo_root: str, build_report) -> tuple[list[dict], list[dict]]:
    """``(rows, problems)``: one row per scope FR (verdict, criteria, reason); a splittable FR blocks (P22)."""
    try:
        report = build_report(repo_root)
    except Exception as exc:  # noqa: BLE001 - an unreadable catalog must not look like "nothing to split"
        return [], [_problem("cluster", "blocking", f"the cluster report could not be built ({type(exc).__name__}: {exc}); "
                             "a splittable requirement would go unseen (skip the cluster check on purpose with --skip cluster)")]
    by_fr = {r["fr"]: r for r in report if isinstance(r, dict) and "fr" in r}
    rows, problems = [], []
    for fr in definition["scope_frs"]:
        r = by_fr.get(fr)
        if r is None:
            rows.append({"fr": fr, "verdict": "not in the catalog", "ac_count": 0, "reason": ""})
            problems.append(_problem("cluster", "advisory", f"{fr} is not in the requirement catalog; its criteria were not clustered"))
            continue
        rows.append({"fr": fr, "verdict": r["verdict"], "ac_count": r["ac_count"], "reason": r.get("reason", "")})
        if r["verdict"] == "yes":
            problems.append(_problem("cluster", "blocking", f"{fr} can still be split into separate requirements; split it first "
                                     "(a split moves criteria between requirements and so changes the promise list, P22)"))
        elif r["verdict"] != "no":
            problems.append(_problem("cluster", "advisory", f"{fr}: too little test evidence to say whether it can be split ({r['verdict']})"))
    return rows, problems


def _resolve_base(repo_root: str, run: Runner) -> str | None:
    return next((b for b in _BASE_CANDIDATES if run(["git", "rev-parse", "--verify", "-q", b], repo_root)[0] == 0), None)


def _lines(out: str) -> list[str]:
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def _is_own(name: str, own: str) -> bool:
    """A branch or worktree path of this campaign: one path segment is exactly ``campaign-<slug>`` or ``campaign-<slug>--<unit>``."""
    return any(seg == own or seg.startswith(own + "--") for seg in re.split(r"[/\\]", name))


def _status_paths(porcelain_z: str) -> list[str]:
    """Every path named by ``git status --porcelain -z``: both sides of a rename or copy (the old path leaves the plugin)."""
    parts, paths, i = porcelain_z.split("\0"), [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 3:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC" or entry[1] in "RC":   # the next field is the source path
            if i < len(parts) and parts[i]:
                paths.append(parts[i])
            i += 1
    return paths


def overlap_problems(definition: dict, repo_root: str, own_slug: str, run: Runner,
                     ignore_refs: tuple[str, ...] = ()) -> tuple[list[dict], list[dict]]:
    """``(rows, problems)``: every other branch or worktree whose diff names a file in this plugin's touch set."""
    touch = touch_set(definition)
    base = _resolve_base(repo_root, run)
    if base is None:
        return [], [_problem("overlap", "blocking", "no base branch (origin/main or main) to diff the open branches against")]
    own = f"campaign-{own_slug}"
    # Branches already merged into the base are no overlap and cost no diff; a squash-merged one is dropped below.
    rc, out = run(["git", "for-each-ref", f"--no-merged={base}", "--format=%(refname:short)", "refs/heads", "refs/remotes/origin"], repo_root)
    if rc != 0:
        return [], [_problem("overlap", "blocking", f"the branch list could not be read: {out.strip()[:200]}")]
    by_source: dict[str, set[str]] = {}
    unread: list[str] = []
    for ref in _lines(out):
        name = ref.removeprefix("origin/")
        if ref in _SKIP_REFS or _is_own(name, own) or ref in ignore_refs or name in ignore_refs:
            continue
        # What the ref changed since it forked (three dots) that still differs from the base tip (two dots): a branch
        # already squash-merged changed files the base now holds in the same content, and is no overlap. Every ref tip
        # is read (a local and a remote ref of one name may differ); their findings are merged under the name.
        rc, diff = run(["git", "diff", "--name-only", "--no-renames", f"{base}...{ref}", "--"], repo_root)
        rc2, now = run(["git", "diff", "--name-only", "--no-renames", base, ref, "--"], repo_root)
        if rc != 0 or rc2 != 0:
            unread.append(f"branch {ref} (git diff failed: {(diff if rc else now).strip()[:120]})")
            continue
        hits = _hits(sorted(set(_lines(diff)) & set(_lines(now))), touch)
        if hits:
            by_source.setdefault(f"branch:{name}", set()).update(hits)
    rc, out = run(["git", "worktree", "list", "--porcelain"], repo_root)
    root_here = Path(repo_root).resolve()
    if rc != 0:
        unread.append(f"the worktree list ({out.strip()[:120]})")
    for line in _lines(out) if rc == 0 else []:
        if not line.startswith("worktree "):
            continue
        wt = line[len("worktree "):]
        if (_is_own(Path(wt).name, own) or Path(wt).resolve() == root_here
                or wt in ignore_refs or Path(wt).as_posix() in {Path(x).as_posix() for x in ignore_refs}):
            continue
        rc2, st = run(["git", "-C", wt, "status", "--porcelain", "-z", "--untracked-files=all"], repo_root)
        if rc2 != 0:
            unread.append(f"worktree {wt} (git status failed: {st.strip()[:120]})")
            continue
        hits = _hits(_status_paths(st), touch)
        if hits:
            by_source.setdefault(f"worktree:{wt}", set()).update(hits)
    rows = [{"source": s, "files": sorted(f)} for s, f in sorted(by_source.items())]
    problems = [_problem("overlap", "blocking", f"{r['source']} has open changes in this plugin's files ({', '.join(r['files'][:3])}"
                         + (" ..." if len(r["files"]) > 3 else "") + "); merge or park it first") for r in rows]
    problems += [_problem("overlap", "blocking", f"could not establish that nothing overlaps: {u}; fix it, ignore the ref with --ignore-ref, "
                          "or skip the overlap check on purpose") for u in unread]
    return rows, problems


def run_check(definition: dict, repo_root: str, *, own_slug: str, skip: tuple[str, ...] = (), run: Runner = run_cmd,
              build_report=None, ignore_refs: tuple[str, ...] = ()) -> dict:
    """All start-condition checks. ``skip`` names checks the operator chose not to run (each is reported as skipped)."""
    if build_report is None:
        from tools.fr_cluster_report import build_report  # noqa: PLC0415 - shared/scripts is on sys.path (the tool sets it)
    problems: list[dict] = []
    report: dict = {"plugin": definition["plugin"], "touch_set": touch_set(definition), "skipped": sorted(skip),
                    "ignored_refs": sorted(ignore_refs)}
    if "q1" not in skip:
        problems += q1_problems(repo_root)
    if "cache-sync" not in skip:
        problems += cache_problems(repo_root, run)
    if "cluster" not in skip:
        report["cluster"], found = cluster_problems(definition, repo_root, build_report)
        problems += found
    if "overlap" not in skip:
        report["overlap"], found = overlap_problems(definition, repo_root, own_slug, run, ignore_refs)
        problems += found
    report["problems"] = problems
    report["ok"] = not any(p["severity"] == "blocking" for p in problems)
    return report
