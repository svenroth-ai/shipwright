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
import os
import re
import shlex
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import time
from pathlib import Path

RC_NATIVE, RC_DIRTY, RC_SETUP = 75, 76, 77
RC_SLOT_FAILED, RC_DEPS_FAILED, RC_NO_TESTS = 79, 80, 81  # inner exit codes that mean "setup", not "red"
WSL_EXE = os.environ.get("F0_WSL_EXE", "wsl.exe")  # test seam: point at a missing binary to probe the preflight
BASE = '"$HOME/.shipwright-f0"'  # always expanded by bash inside double quotes; every other part is validated
# f0-bin holds only uv/uvx: a user-level bin dir that ALSO holds a gh (~/.local/bin on our WSL) is dropped from
# PATH by the release-scratch test fixture, which would hide uv from those tests.
PATHS = 'export PATH="$HOME/f0-bin:$HOME/.local/node22/bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin"'
SLOT = Path(__file__).with_name("f0_wsl_slot.py")
MIN_TMP_GB = 20
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
UPLOAD_PACK = shlex.quote("git -c uploadpack.allowAnySHA1InWant=true upload-pack")
LOCK = 'exec 9>"$HOME/.shipwright-f0.lock"; flock 9'  # one lock for every mirror/helper mutation


def wsl(script: str, *, stream: bool = False) -> subprocess.CompletedProcess:
    """Run a bash script inside the default distro (script goes in on stdin as LF bytes)."""
    argv = [WSL_EXE, "-e", "bash", "-l", "-s"]
    payload = "\n".join(script.splitlines()).encode("utf-8") + b"\n"
    if stream:
        r = subprocess.run(argv, input=payload)  # noqa: S603
        return subprocess.CompletedProcess(argv, r.returncode, "", "")
    r = subprocess.run(argv, input=payload, capture_output=True)  # noqa: S603
    return subprocess.CompletedProcess(argv, r.returncode, r.stdout.decode("utf-8", "replace"),
                                       r.stderr.decode("utf-8", "replace"))


def wpath(p: Path) -> str:
    """Windows path -> /mnt/... path, computed locally (no wslpath round trip)."""
    s = str(p.resolve()).replace("\\", "/")
    return f"/mnt/{s[0].lower()}{s[2:]}" if len(s) > 1 and s[1] == ":" else s


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")  # noqa: S603
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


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


def mirror_setup(name: str, run_id: str, sha: str, src: str, origin_cmd: str) -> subprocess.CompletedProcess:
    """Fetch the exact commit into the mirror and create the per-run worktree (under the one lock)."""
    return wsl(f"""set -e; {PATHS}; {LOCK}
M={BASE}/{name}; W={BASE}/{name}-runs/{run_id}
case "$W" in "$HOME/.shipwright-f0/"*) ;; *) echo "unsafe worktree path"; exit 90;; esac
mkdir -p {BASE}/{name}-runs; [ -d "$M/.git" ] || git init -q "$M"
cd "$M"; git config gc.auto 0
git fetch -q --no-tags --upload-pack {UPLOAD_PACK} {shlex.quote(src)} {sha} || {{ echo "fetch of the commit failed"; exit 91; }}
{origin_cmd} || {{ echo "fetch of origin failed (network?)"; exit 92; }}
git worktree prune
if [ -e "$W" ]; then git worktree remove --force "$W" || {{ echo "stale worktree $W is not removable"; exit 93; }}; fi
git worktree add -q --detach "$W" {sha} || {{ echo "worktree add failed"; exit 93; }}
echo "HOME=$HOME"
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
        return ("uv sync -q && uv run python shared/scripts/tools/run_test_suite.py --project-root . "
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


def copy_back(name: str, run_id: str, main_root: Path, repo: Path, suite: bool) -> tuple[list[str], list[str]]:
    """Copy THIS run's artefacts to the same relative paths (cp inside WSL: the bytes never pass
    through Python). Returns (moved relative paths, errors)."""
    dst_main, dst_wt = shlex.quote(wpath(main_root)), shlex.quote(wpath(repo))
    rid_pat = shlex.quote(f'"run_id": "{run_id}"')
    script = f"""set -u; M={BASE}/{name}; W={BASE}/{name}-runs/{run_id}; err=0
if [ {1 if suite else 0} = 1 ] && [ -d "$M/.shipwright/runs/f0-evidence/published" ]; then
  for d in "$M"/.shipwright/runs/f0-evidence/published/*/; do
    [ -f "$d/manifest.json" ] && grep -qF -- {rid_pat} "$d/manifest.json" || continue
    t={dst_main}/.shipwright/runs/f0-evidence/published/$(basename "$d")
    mkdir -p "$t" && cp -a "$d/." "$t/" && echo "MOVED .shipwright/runs/f0-evidence/published/$(basename "$d")" || {{ echo "ERR $d"; err=1; }}
  done
fi
cd "$W" || {{ echo "ERR missing worktree"; exit 1; }}
git ls-files --others --exclude-standard -z | grep -zEv '(^|/)(node_modules|[.]venv|__pycache__|[.]pytest_cache|[.]ruff_cache|[.]cache)(/|$)' > "$HOME/f0-tmp/.copy-$$.lst" || true
while IFS= read -r -d '' f; do
  mkdir -p {dst_wt}/"$(dirname "$f")" && cp -a "$f" {dst_wt}/"$f" && echo "MOVED $f" || {{ echo "ERR $f"; err=1; }}
done < "$HOME/f0-tmp/.copy-$$.lst"
rm -f "$HOME/f0-tmp/.copy-$$.lst"; exit $err
"""
    r = wsl(script)
    moved = [x[6:] for x in r.stdout.splitlines() if x.startswith("MOVED ")]
    errors = [x[4:] for x in r.stdout.splitlines() if x.startswith("ERR ")]
    if r.returncode and not errors:
        errors.append(r.stderr.strip() or "copy-back failed")
    return moved, errors


def rewrite_paths(main_root: Path, repo: Path, home: str, name: str, run_id: str, moved: list[str]) -> list[str]:
    """Linux absolute paths in the copied evidence manifests would dangle on Windows: rewrite this
    run's per-run worktree prefix to the Windows worktree and the mirror prefix to the main root.
    Only files copied by THIS run, strict UTF-8 (a file that does not decode is left alone and reported)."""
    if not home.startswith("/"):
        return ["HOME unknown: manifests not rewritten"]
    wt_prefix = f"{home}/.shipwright-f0/{name}-runs/{run_id}"
    mirror_prefix = f"{home}/.shipwright-f0/{name}/"
    problems: list[str] = []
    for rel in moved:
        base = main_root / rel
        for f in ([base] if base.is_file() else sorted(base.rglob("*.json")) if base.is_dir() else []):
            if f.suffix != ".json":
                continue
            try:
                text = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                problems.append(f"not rewritten (not UTF-8): {f}")
                continue
            new = text.replace(wt_prefix, str(repo).replace("\\", "/")).replace(mirror_prefix, str(main_root).replace("\\", "/") + "/")
            if new != text:
                f.write_text(new, encoding="utf-8", newline="")
    return problems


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
    r = mirror_setup(name, a.run_id, sha, wpath(common), origin_cmd)
    if r.returncode:
        print(f"f0_wsl: handoff failed rc={r.returncode}: {(r.stdout + r.stderr).strip()}", file=sys.stderr)
        return RC_SETUP
    home = next((x[5:] for x in r.stdout.splitlines() if x.startswith("HOME=")), "")
    print(f"f0_wsl: certifying {name}@{sha[:12]} in WSL (~/.shipwright-f0/{name}-runs/{a.run_id})")
    rc, result = RC_SETUP, {}
    try:
        body = build_body(a, suite, helper)
        run = wsl(f'{PATHS}; export TMPDIR="$HOME/f0-tmp"; mkdir -p "$TMPDIR"; '
                  f'cd {BASE}/{name}-runs/{a.run_id} && {body}', stream=True)
        code = run.returncode
        if code in (RC_SLOT_FAILED, RC_DEPS_FAILED, RC_NO_TESTS) or code >= 128 or code < 0:
            print(f"f0_wsl: run did not complete as a test run (exit {code}); nothing copied back", file=sys.stderr)
            rc, moved, errors = RC_SETUP, [], []
        else:
            moved, errors = copy_back(name, a.run_id, main_root, repo, suite)
            errors += rewrite_paths(main_root, repo, home, name, a.run_id, moved)
            rc = RC_SETUP if (errors and code == 0) else (0 if code == 0 else 1)
        result = {"executor": "wsl", "certified_commit": sha, "run_id": a.run_id, "repo": name, "exit_code": code,
                  "seconds": round(time.monotonic() - t0, 1), "copied": moved, "copy_errors": errors}
        out = main_root / ".shipwright" / "runs" / "f0-wsl" / f"{a.run_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        for e in errors:
            print(f"f0_wsl: copy-back problem: {e}", file=sys.stderr)
        print(f"f0_wsl: rc={code} in {result['seconds']}s; result file {out}")
    finally:
        if not a.keep:
            wsl(f'set -u; W={BASE}/{name}-runs/{a.run_id}; case "$W" in "$HOME/.shipwright-f0/"*) ;; *) exit 1;; esac; '
                f'{LOCK}; cd {BASE}/{name} && git worktree remove --force "$W"')
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
