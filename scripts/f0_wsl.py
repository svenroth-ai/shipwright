#!/usr/bin/env python3
"""MAINTAINER TOOL (not shipped, not a product feature): run F0 in WSL2 for our own repos.

    uv run C:/01_Development/shipwright/scripts/f0_wsl.py \
        --repo <windows worktree> --run-id <id> [--full] [--weight N] [-- <test command>]

Lives in the top-level ``scripts/``, which is NOT part of any plugin source
(``.claude-plugin/marketplace.json`` sources are ``./plugins/*``; ``update-marketplace.sh``
syncs only the plugin dirs and ``shared/``). Nothing in ``shared/`` or ``plugins/`` imports it.

Flow: preflight -> clean-tree check -> hand the exact commit over by git (no file copy) into a
per-run detached worktree of a Linux-native mirror -> deps -> run -> copy this run's artefacts
back to the same relative paths -> remove the per-run worktree (the mirror stays).

Exit codes: 0 green | 1 tests red | 75 run F0 natively on Windows (WSL not usable; nothing was
written to the Windows tree) | 76 refused: uncommitted tracked changes | 77 setup/handoff/copy-back
error (no artefacts copied after a setup failure).
"""
from __future__ import annotations

import argparse
import json
import secrets
import shlex
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import time
from pathlib import Path

from f0_wsl_io import BASE, LOCK, PATHS, SAFE, UPLOAD_PACK, WSL_EXE, git, wpath, wsl
from f0_wsl_results import copy_back, rewrite_paths

RC_NATIVE, RC_DIRTY, RC_SETUP = 75, 76, 77
RC_SLOT_FAILED, RC_DEPS_FAILED, RC_NO_TESTS, RC_BUSY = 79, 80, 81, 94  # inner exit codes that mean "setup", not "red"
SETUP_CODES = {RC_SLOT_FAILED, RC_DEPS_FAILED, RC_NO_TESTS, RC_BUSY, 95, 126, 127}
SLOT = Path(__file__).with_name("f0_wsl_slot.py")
MIN_TMP_GB = 20


def native(msg: str) -> int:
    print(f"f0_wsl: RUN F0 NATIVELY - {msg}", file=sys.stderr)
    return RC_NATIVE

def preflight(needs_node: bool) -> str | None:
    """None when WSL can run F0, else the one-line reason."""
    try:
        r = subprocess.run([WSL_EXE, "-e", "true"], capture_output=True, timeout=60)  # noqa: S603
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"wsl.exe not usable ({exc.__class__.__name__})"
    if r.returncode:
        return "WSL distro not reachable (wsl.exe -e true failed)"
    node = ('need node; need npm; case "$(node -v)" in v22.*) ;; *) echo "Node 22 required in WSL '
            '(got $(node -v)); expected ~/.local/node22"; exit 1;; esac') if needs_node else ":"
    checks = f"""{PATHS}
need() {{ command -v "$1" >/dev/null || {{ echo "missing in WSL: $1"; exit 1; }}; }}
need git; need uv; need flock
mkdir -p "$HOME/f0-bin"; for b in uv uvx; do src=$(command -v "$b" 2>/dev/null) && ln -sfn "$(readlink -f "$src")" "$HOME/f0-bin/$b"; done
{node}
[ -d "$HOME/.claude/plugins/cache/shipwright" ] || {{ echo "WSL plugin cache missing: run 'bash scripts/update-marketplace.sh' inside WSL once"; exit 1; }}
[ "$(stat -fc %T /sys/fs/cgroup 2>/dev/null)" = cgroup2fs ] || {{ echo "cgroup v2 not active"; exit 1; }}
systemctl --user show-environment >/dev/null 2>&1 || {{ echo "systemd user manager not running"; exit 1; }}
t="$HOME/f0-tmp"; mkdir -p "$t"; [ "$(stat -fc %T "$t")" != tmpfs ] || {{ echo "$t is tmpfs (overflows); $HOME must be on a disk filesystem"; exit 1; }}
free=$(df -Pk "$t" | awk 'NR==2{{print int($4/1048576)}}')
[ "$free" -ge {MIN_TMP_GB} ] || {{ echo "TMPDIR $t has only ${{free}} GB free (<{MIN_TMP_GB})"; exit 1; }}
"""
    out = wsl(checks)
    return None if out.returncode == 0 else (out.stdout.strip() or out.stderr.strip() or "WSL preflight failed")


def mirror_setup(name: str, run_id: str, token: str, sha: str, src: str, origin_cmd: str, default: str) -> subprocess.CompletedProcess:
    """Fetch the exact commit into the mirror and create this invocation's worktree (under the one lock).
    The worktree name carries a random token, so two invocations can never share or delete each other's tree;
    a second live invocation of the same run id is refused (exit 94)."""
    return wsl(f"""set -e; {PATHS}; {LOCK}
M={BASE}/{name}; R={BASE}/{name}-runs; W="$R/{run_id}-{token}"
mkdir -p "$R"; [ -d "$M/.git" ] || git init -q "$M"
if ls -d "$R"/{run_id}-???????? >/dev/null 2>&1; then echo "run id {run_id} already has a live or leftover worktree in $R (remove it or use a new id)"; exit 94; fi
cd "$M"; git config gc.auto 0; git worktree prune
timeout 300 git fetch -q --no-tags --upload-pack {UPLOAD_PACK} {shlex.quote(src)} {sha} || {{ echo "fetch of the commit failed"; exit 91; }}
timeout 300 bash -c {shlex.quote(origin_cmd)} || {{ echo "fetch of origin failed (network?)"; exit 92; }}
git worktree add -q --detach "$W" {sha} || {{ echo "worktree add failed"; exit 93; }}
echo "HOME=$HOME"; echo "BASE=$(git rev-parse --verify -q refs/remotes/origin/{default} || echo none)"
""")


def prepare_helper(me: Path) -> tuple[str | None, str]:
    """A shipwright checkout inside WSL that holds the admission code (#1151 or later): one
    read-only checkout PER COMMIT, never mutated after creation, so concurrent runs cannot
    pull the code out from under each other. Returns (path, error)."""
    common = Path(git(me, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    sha = git(me, "rev-parse", "HEAD")
    r = wsl(f"""set -e; {PATHS}; {LOCK}
M={BASE}/shipwright; H={BASE}/shipwright-runs/helper-{sha[:12]}
mkdir -p {BASE}/shipwright-runs; [ -d "$M/.git" ] || git init -q "$M"; cd "$M"; git config gc.auto 0
if [ ! -f "$H/shared/scripts/tools/suite_host_resources.py" ]; then
  git fetch -q --no-tags --upload-pack {UPLOAD_PACK} {shlex.quote(wpath(common))} {sha}
  git worktree prune; rm -rf "$H"; git worktree add -q --detach "$H" {sha}
fi
echo "HELPER=$H"
""")
    line = [x for x in r.stdout.splitlines() if x.startswith("HELPER=")]
    if r.returncode or not line:
        return None, (r.stderr.strip() or "helper checkout failed")
    return line[0][7:], ""


def build_body(a: argparse.Namespace, suite: bool, helper: str | None) -> str:
    rid = shlex.quote(a.run_id)
    if suite:
        return (f"uv sync -q || exit {RC_DEPS_FAILED}; uv run python shared/scripts/tools/run_test_suite.py --project-root . "
                f"--run-id {rid}" + (" --full" if a.full else ""))
    deps = (f'for d in . server client; do if [ -f "$d/package-lock.json" ]; then '
            f'(cd "$d" && npm ci --no-audit --no-fund >/dev/null) || exit {RC_DEPS_FAILED}; fi; done')
    user = " ".join(shlex.quote(c) for c in a.cmd) if a.cmd else (
        'found=0; rc=0; for d in . server client; do if [ -f "$d/package.json" ] && grep -q \'"test"\' "$d/package.json"; then '
        f'found=1; (cd "$d" && npm test --silent) || rc=1; fi; done; [ "$found" = 1 ] || {{ echo "no test script found"; exit {RC_NO_TESTS}; }}; exit $rc')
    workers = f"export VITEST_MAX_WORKERS={a.weight} VITEST_MAX_THREADS={a.weight} VITEST_MAX_FORKS={a.weight}"
    inner = f"{workers}; {deps}; bash -c {shlex.quote(user)}"
    return (f"uv run --no-project --python 3.11 python {shlex.quote(wpath(SLOT))} --shipwright-root {shlex.quote(helper or '')} "
            f"--cwd . --run-id {rid} --weight {a.weight} -- bash -c {shlex.quote(inner)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, type=Path, help="Windows worktree (or checkout) to certify")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--weight", type=int, default=8, help="CPUs one slot takes for non-suite repos")
    ap.add_argument("--keep", action="store_true", help="keep the per-run WSL worktree")
    ap.add_argument("--full", action="store_true", help="suite repos: run every unit (no diff selection)")
    ap.add_argument("cmd", nargs="*", help="explicit test command (after --)")
    a = ap.parse_args()
    if not SAFE.fullmatch(a.run_id) or ".." in a.run_id:
        print(f"f0_wsl: unsafe --run-id {a.run_id!r} (allowed: letters, digits, . _ - ; max 64)", file=sys.stderr)
        return RC_SETUP
    a.weight = max(1, min(a.weight, 64))
    repo = a.repo.resolve()
    t0 = time.monotonic()
    try:
        common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        main_root = common.parent
        name = main_root.name
        sha = git(repo, "rev-parse", "HEAD")
        dirty = [x for x in git(repo, "status", "--porcelain", "--untracked-files=no").splitlines() if x]
    except (RuntimeError, OSError) as exc:
        print(f"f0_wsl: not a git repository: {exc}", file=sys.stderr)
        return RC_SETUP
    if not SAFE.fullmatch(name):
        print(f"f0_wsl: repository directory name {name!r} is not allowed (letters, digits, . _ -)", file=sys.stderr)
        return RC_SETUP
    if dirty:
        print("f0_wsl: REFUSED - uncommitted tracked changes (commit first):", *dirty, sep="\n  ", file=sys.stderr)
        return RC_DIRTY
    # only this monorepo carries the canonical suite runner (no config-file literal here:
    # the repo's resolver guard forbids naming root files outside shipwright_paths)
    suite = (repo / "shared/scripts/tools/run_test_suite.py").is_file()
    why = preflight(needs_node=not suite)
    if why:
        return native(why)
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
    wdir = f"{BASE}/{name}-runs/{a.run_id}-{token}"
    print(f"f0_wsl: certifying {name}@{sha[:12]} in WSL (~/.shipwright-f0/{name}-runs/{a.run_id}-{token}); origin/{default}={base_sha[:12]}")
    rc, moved, errors, code = RC_SETUP, [], [], -1
    try:
        body = build_body(a, suite, helper)
        run = wsl(f'{PATHS}; export TMPDIR="$HOME/f0-tmp"; mkdir -p "$TMPDIR"; mkdir -p "$HOME/.shipwright-f0/markers"; touch "$HOME/.shipwright-f0/markers/{a.run_id}-{token}"; '
                  f'cd {wdir} && {body}', stream=True)
        code = run.returncode
        if code in SETUP_CODES or code >= 128 or code < 0:
            print(f"f0_wsl: run did not complete as a test run (exit {code}); nothing copied back", file=sys.stderr)
        else:
            try:
                moved, errors = copy_back(name, a.run_id, token, main_root, repo, suite)
                errors += rewrite_paths(main_root, repo, home, name, a.run_id, token, moved)
            except OSError as exc:
                errors.append(f"copy-back failed: {exc}")
            rc = RC_SETUP if (errors and code == 0) else (0 if code == 0 else 1)
    finally:
        result = {"executor": "wsl", "attempted_commit": sha, "certified": rc == 0, "run_id": a.run_id, "repo": name,
                  "exit_code": code, "origin_base": f"origin/{default}@{base_sha}", "seconds": round(time.monotonic() - t0, 1),
                  "copied": moved, "copy_errors": errors}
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
        print(f"f0_wsl: exit {code} -> rc={rc} in {result['seconds']}s; result file {out}")
        if not a.keep:
            c = wsl(f'set -u; W={wdir}; case "$W" in "$HOME/.shipwright-f0/"*) ;; *) exit 1;; esac; '
                    f'rm -f "$HOME/.shipwright-f0/markers/{a.run_id}-{token}"*; {LOCK}; cd {BASE}/{name} && git worktree remove --force "$W"')
            if c.returncode:
                print(f"f0_wsl: WARNING worktree cleanup failed (rc={c.returncode}); remove ~/.shipwright-f0/{name}-runs/{a.run_id}-{token}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
