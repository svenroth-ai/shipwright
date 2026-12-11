#!/usr/bin/env python3
"""MAINTAINER TOOL (not shipped, not a product feature): run F0 in WSL2 for our own repos.

    uv run C:/01_Development/shipwright/scripts/f0_wsl.py \
        --repo <windows worktree> --run-id <id> [--full] [--weight N] [--collect <report>]... [-- <test command>]

Prefer ``scripts/f0.py`` (same arguments): it falls back to a native Windows run on exit 75.

Lives in the top-level ``scripts/``, which is NOT part of any plugin source
(``.claude-plugin/marketplace.json`` sources are ``./plugins/*``; ``update-marketplace.sh``
syncs only the plugin dirs and ``shared/``). Nothing in ``shared/`` or ``plugins/`` imports it.

Flow: preflight -> clean-tree check -> reap dead earlier runs -> hand the exact commit over by git (no file
copy) into a per-run detached worktree of a Linux-native mirror -> deps -> run (holding a per-run lock and
its own scratch dir) -> copy this run's artefacts and ``--collect`` reports back, Linux paths rewritten ->
remove the per-run worktree and scratch (the mirror stays).

Exit codes: 0 green | 1 tests red | 75 run F0 natively on Windows (WSL not usable; nothing was
written to the Windows tree) | 76 refused: uncommitted tracked changes | 77 setup/handoff/copy-back
error, or WSL ended mid-run (no artefacts certified). The result file's ``status`` names which.
"""
from __future__ import annotations

import argparse
import json
import secrets
import shlex
import sys
import time
from pathlib import Path

from f0_wsl_clean import reap_all, reap_one
from f0_wsl_cmd import translate_cmd
from f0_wsl_collect import collect_back, valid_pattern
from f0_wsl_io import BASE, MARKERS, PATHS, ROOTDIR, SAFE, TMPROOT, git, wpath, wsl
from f0_wsl_results import copy_back, rewrite_paths
from f0_wsl_setup import mirror_setup, preflight, prepare_helper, wslconfig_note

RC_NATIVE, RC_DIRTY, RC_SETUP = 75, 76, 77
RC_INPUT_CHANGED = 78  # wrapper-only: never retry by committing a change made during this run
RC_SLOT_FAILED, RC_DEPS_FAILED, RC_NO_TESTS, RC_BUSY = 79, 80, 81, 94  # inner exit codes that mean "setup", not "red"
SETUP_CODES = {RC_SLOT_FAILED, RC_DEPS_FAILED, RC_NO_TESTS, RC_BUSY, 95, 126, 127}
SLOT = Path(__file__).with_name("f0_wsl_slot.py")


def native(msg: str) -> int:
    print(f"f0_wsl: RUN F0 NATIVELY - {msg}", file=sys.stderr)
    return RC_NATIVE


def parse_args(argv: list[str] | None = None, *, checkpoint_option: bool = False) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, type=Path, help="Windows worktree (or checkout) to certify")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--weight", type=int, default=8, help="CPUs one slot takes for non-suite repos")
    ap.add_argument("--keep", action="store_true", help="keep the per-run WSL worktree (the reaper leaves it alone)")
    ap.add_argument("--full", action="store_true", help="suite repos: run every unit (no diff selection)")
    ap.add_argument("--collect", action="append", default=[], metavar="PATH",
                    help="report file or glob (repo-relative) to bring back, even if git-ignored; repeatable")
    if checkpoint_option:
        ap.add_argument("--iterate-checkpoint", action="store_true",
                        help="on exit 76, commit explicitly staged work in a linked iterate worktree, then retry once")
    ap.add_argument("cmd", nargs="*", help="explicit test command (after --)")
    return ap.parse_args(argv)


def build_body(a: argparse.Namespace, suite: bool, helper: str | None, cmd: list[str]) -> str:
    rid = shlex.quote(a.run_id)
    if suite:
        return (f"uv sync -q || exit {RC_DEPS_FAILED}; uv run python shared/scripts/tools/run_test_suite.py --project-root . "
                f"--run-id {rid}" + (" --full" if a.full else ""))
    deps = (f'for d in . server client; do if [ -f "$d/package-lock.json" ]; then '
            f'(cd "$d" && npm ci --no-audit --no-fund >/dev/null) || exit {RC_DEPS_FAILED}; fi; done')
    user = " ".join(shlex.quote(c) for c in cmd) if cmd else (
        'found=0; rc=0; for d in . server client; do if [ -f "$d/package.json" ] && grep -q \'"test"\' "$d/package.json"; then '
        f'found=1; (cd "$d" && npm test --silent) || rc=1; fi; done; [ "$found" = 1 ] || {{ echo "no test script found"; exit {RC_NO_TESTS}; }}; exit $rc')
    workers = f"export VITEST_MAX_WORKERS={a.weight} VITEST_MAX_THREADS={a.weight} VITEST_MAX_FORKS={a.weight}"
    inner = f"{workers}; {deps}; bash -c {shlex.quote(user)}"
    return (f"uv run --no-project --python 3.11 python {shlex.quote(wpath(SLOT))} --shipwright-root {shlex.quote(helper or '')} "
            f"--cwd . --run-id {rid} --weight {a.weight} -- bash -c {shlex.quote(inner)}")


def status_of(code: int, rc: int) -> str:
    if code < 0 or code >= 128:
        return "wsl-ended"  # killed / WSL restarted / shut down mid-run: never a verdict on the tests
    if code in SETUP_CODES:
        return "setup-error"
    return {0: "green", 1: "red"}.get(rc, "copy-error")


def run_script(a: argparse.Namespace, name: str, token: str, wdir: str, body: str) -> str:
    """The one WSL command of a run: own scratch, per-run lock held by every process it starts, start marker."""
    ident = f"{a.run_id}-{token}"
    keep = f'mkdir -p {BASE}/keep; touch {BASE}/keep/{ident}; ' if a.keep else ""
    return (f'{PATHS}; export TMPDIR={TMPROOT}/{ident}; mkdir -p "$TMPDIR" {BASE}/locks "{MARKERS}"; {keep}'
            f'exec 8>{BASE}/locks/{name}@{ident}; flock -n 8 || {{ echo "run lock taken"; exit {RC_BUSY}; }}; '
            f'touch "{MARKERS}/{ident}"; cd {wdir} || {{ echo "worktree vanished"; exit {RC_BUSY}; }}; {body}')


def main(a: argparse.Namespace | None = None, *, expected_head: str | None = None) -> int:
    a = a or parse_args()
    if not SAFE.fullmatch(a.run_id) or ".." in a.run_id:
        print(f"f0_wsl: unsafe --run-id {a.run_id!r} (allowed: letters, digits, . _ - ; max 64)", file=sys.stderr)
        return RC_SETUP
    bad = [p for p in a.collect if not valid_pattern(p)]
    if bad:
        print(f"f0_wsl: unsafe --collect {bad} (repo-relative; letters, digits, . _ - / * ? ; no '..')", file=sys.stderr)
        return RC_SETUP
    a.weight = max(1, min(a.weight, 64))
    repo = a.repo.resolve()
    t0 = time.monotonic()
    try:
        common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        main_root = common.parent
        name = main_root.name
        sha = git(repo, "rev-parse", "HEAD")
        checkpoint = getattr(a, "iterate_checkpoint", False)
        untracked = "all" if checkpoint else "no"
        dirty = git(repo, "status", "--porcelain", f"--untracked-files={untracked}").splitlines()
    except (RuntimeError, OSError) as exc:
        print(f"f0_wsl: not a git repository: {exc}", file=sys.stderr)
        return RC_SETUP
    (main_root / ".shipwright" / "runs" / "f0-wsl" / f"{a.run_id}.json").unlink(missing_ok=True)  # an old certificate must not outlive a refused or failed start
    if not SAFE.fullmatch(name):
        print(f"f0_wsl: repository directory name {name!r} is not allowed (letters, digits, . _ -)", file=sys.stderr)
        return RC_SETUP
    if expected_head is not None and sha != expected_head:
        print("f0_wsl: REFUSED - HEAD changed after the checkpoint; rerun F0 on the intended snapshot", file=sys.stderr)
        return RC_DIRTY
    if dirty:
        hint = "checking staged work for an iterate checkpoint" if checkpoint and expected_head is None else "resolve changes first"
        print(f"f0_wsl: uncommitted changes ({hint}):", *dirty, sep="\n  ", file=sys.stderr)
        return RC_DIRTY
    # only this monorepo carries the canonical suite runner (no config-file literal here:
    # the repo's resolver guard forbids naming root files outside shipwright_paths)
    suite = (repo / "shared/scripts/tools/run_test_suite.py").is_file()
    why = preflight(needs_node=not suite)
    if why:
        if checkpoint:
            # Native fallback executes in the live checkout rather than fetching sha.
            try:
                changed = (git(repo, "rev-parse", "HEAD") != sha
                           or git(repo, "status", "--porcelain", "--untracked-files=all"))
            except (RuntimeError, OSError) as exc:
                print(f"f0_wsl: cannot recheck the native test input: {exc}", file=sys.stderr)
                return RC_SETUP
            if changed:
                print("f0_wsl: checkpoint checkout changed during preflight; refusing native fallback", file=sys.stderr)
                return RC_INPUT_CHANGED
        return native(why)
    if note := wslconfig_note():
        print(f"f0_wsl: note: {note}", file=sys.stderr)
    if said := reap_all():
        print(f"f0_wsl: {said}")
    try:
        default = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/", 1)[1]
    except RuntimeError:
        default = "main"
    default = default if SAFE.fullmatch(default) else "main"
    # the suite's diff-coverage gate runs `git fetch origin main` itself: the mirror needs the SAME origin CI uses
    try:
        url = git(repo, "config", "--get", "remote.origin.url")
    except RuntimeError:
        url = ""
    if url:
        origin_cmd = (f"(git remote set-url origin {shlex.quote(url)} 2>/dev/null || git remote add origin {shlex.quote(url)}) "
                      f"&& git fetch -q --no-tags origin {shlex.quote(default)}")
    else:
        origin_cmd = (f"git fetch -q --no-tags {shlex.quote(wpath(common))} "
                      f"{shlex.quote(f'+refs/remotes/origin/{default}:refs/remotes/origin/{default}')}")
    helper = None
    if not suite:
        helper, err = prepare_helper(Path(__file__).resolve().parents[1])
        if helper is None:
            print(f"f0_wsl: helper checkout failed: {err}", file=sys.stderr)
            return RC_SETUP
    token = secrets.token_hex(4)
    r = mirror_setup(name, a.run_id, token, sha, wpath(common), origin_cmd, default)
    if r.returncode:  # stdout only: the script's own one-line reasons; stderr may echo remote URLs
        print(f"f0_wsl: handoff failed rc={r.returncode}: {r.stdout.strip() or 'see WSL (git/lock)'}", file=sys.stderr)
        return RC_SETUP
    home = next((x[5:] for x in r.stdout.splitlines() if x.startswith("HOME=")), "")
    base_sha = next((x[5:] for x in r.stdout.splitlines() if x.startswith("BASE=")), "none")
    ident = f"{a.run_id}-{token}"
    wdir = f"{BASE}/{name}-runs/{ident}"
    print(f"f0_wsl: certifying {name}@{sha[:12]} in WSL (~/{ROOTDIR}/{name}-runs/{ident}); origin/{default}={base_sha[:12]}")
    rc, moved, errors, code = RC_SETUP, [], [], -1
    try:
        cmd = translate_cmd(a.cmd, str(repo), f"{home}/{ROOTDIR}/{name}-runs/{ident}") if a.cmd else []
        run = wsl(run_script(a, name, token, wdir, build_body(a, suite, helper, cmd)), stream=True)
        code = run.returncode
        if code in SETUP_CODES or code >= 128 or code < 0:
            print(f"f0_wsl: run did not complete as a test run (exit {code}); nothing copied back", file=sys.stderr)
        else:
            try:
                moved, errors = collect_back(name, a.run_id, token, repo, a.collect)
                m2, e2 = copy_back(name, a.run_id, token, main_root, repo, suite, tuple(x[3:] for x in moved))
                moved, errors = moved + m2, errors + e2
                errors += rewrite_paths(main_root, repo, home, name, a.run_id, token, moved)
            except OSError as exc:
                errors.append(f"copy-back failed: {exc}")
            rc = RC_SETUP if (errors and code == 0) else (0 if code == 0 else 1)
    finally:
        result = {"executor": "wsl", "status": status_of(code, rc), "attempted_commit": sha, "certified": rc == 0,
                  "run_id": a.run_id, "repo": name, "exit_code": code, "origin_base": f"origin/{default}@{base_sha}",
                  "seconds": round(time.monotonic() - t0, 1), "copied": moved, "copy_errors": errors}
        if rc == 0:
            result["certified_commit"] = sha
        out = main_root / ".shipwright" / "runs" / "f0-wsl" / f"{a.run_id}.json"
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        except OSError as exc:
            print(f"f0_wsl: result file not written: {exc}", file=sys.stderr)
        for e in errors:
            print(f"f0_wsl: copy-back problem: {e}", file=sys.stderr)
        print(f"f0_wsl: {result['status']} (exit {code}) -> rc={rc} in {result['seconds']}s; result file {out}")
        if not a.keep and not reap_one(name, ident):
            print(f"f0_wsl: note: something of this run is still alive in WSL; the next start cleans it up ({ident})", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
