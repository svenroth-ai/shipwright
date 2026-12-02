#!/usr/bin/env python3
"""MAINTAINER TOOL (not shipped, not a product feature): run F0 in WSL2 for our own repos.

    uv run C:/01_Development/shipwright/scripts/f0_wsl.py \
        --repo <windows worktree> --run-id <id> [--weight N] [-- <test command>]

Lives in the top-level ``scripts/``, which is NOT part of any plugin source
(``.claude-plugin/marketplace.json`` sources are ``./plugins/*``; ``update-marketplace.sh``
syncs only the plugin dirs and ``shared/``). Nothing here is imported by ``shared/`` or
``plugins/``.

Flow: preflight -> clean-tree check -> hand the exact commit over by git (no file copy)
into a per-run detached worktree of a Linux-native mirror -> deps -> run -> copy artefacts
back to the same relative paths -> remove the per-run worktree (mirror stays).

Exit codes: 0 green | 1 tests red | 75 run F0 natively on Windows (WSL not usable; nothing
was written to the Windows tree) | 76 refused: uncommitted tracked changes | 77 handoff or
setup error (nothing copied back).
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import time
from pathlib import Path

RC_NATIVE, RC_DIRTY, RC_SETUP = 75, 76, 77
WSL_EXE = os.environ.get("F0_WSL_EXE", "wsl.exe")  # test seam: point at a missing binary to probe the preflight
MIRROR_BASE = "$HOME/.shipwright-f0"
# f0-bin holds only uv/uvx: a user-level bin dir that ALSO holds a gh (~/.local/bin on our WSL) is dropped from
# PATH by the release-scratch test fixture, which would hide uv from those tests.
PATHS = 'export PATH="$HOME/f0-bin:$HOME/.local/node22/bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin"'
SLOT = Path(__file__).with_name("f0_wsl_slot.py")
MIN_TMP_GB = 20


def wsl(script: str, *, stream: bool = False) -> subprocess.CompletedProcess:
    """Run a bash script inside the default distro (script goes in on stdin)."""
    argv = [WSL_EXE, "-e", "bash", "-l", "-s"]
    # bytes on stdin: text mode would turn LF into CRLF on Windows and break bash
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
    checks = f"""{PATHS}
need() {{ command -v "$1" >/dev/null || {{ echo "missing in WSL: $1"; exit 1; }}; }}
need git; need uv
mkdir -p "$HOME/f0-bin"; for b in uv uvx; do src=$(command -v "$b" 2>/dev/null) && ln -sfn "$(readlink -f "$src")" "$HOME/f0-bin/$b"; done
{'need node; need npm; case "$(node -v)" in v22.*) ;; *) echo "Node 22 required in WSL (got $(node -v)); expected ~/.local/node22"; exit 1;; esac' if needs_node else ':'}
[ -d "$HOME/.claude/plugins/cache/shipwright" ] || {{ echo "WSL plugin cache missing: run 'bash scripts/update-marketplace.sh' inside WSL once"; exit 1; }}
[ "$(stat -fc %T /sys/fs/cgroup 2>/dev/null)" = cgroup2fs ] || {{ echo "cgroup v2 not active"; exit 1; }}
systemctl --user show-environment >/dev/null 2>&1 || {{ echo "systemd user manager not running"; exit 1; }}
t="$HOME/f0-tmp"; mkdir -p "$t"; [ "$(stat -fc %T "$t")" != tmpfs ] || {{ echo "$t is tmpfs (overflows); $HOME must be on a disk filesystem"; exit 1; }}
free=$(df -Pk "$t" | awk 'NR==2{{print int($4/1048576)}}')
[ "$free" -ge {MIN_TMP_GB} ] || {{ echo "TMPDIR $t has only ${{free}} GB free (<{MIN_TMP_GB})"; exit 1; }}
"""
    out = wsl(checks)
    return None if out.returncode == 0 else (out.stdout.strip() or out.stderr.strip() or "WSL preflight failed")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, type=Path, help="Windows worktree (or checkout) to certify")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--weight", type=int, default=8, help="CPUs one slot takes for non-suite repos")
    ap.add_argument("--keep", action="store_true", help="keep the per-run WSL worktree")
    ap.add_argument("--full", action="store_true", help="suite repos: run every unit (no diff selection)")
    ap.add_argument("cmd", nargs="*", help="explicit test command (after --)")
    a = ap.parse_args()
    repo = a.repo.resolve()
    t0 = time.monotonic()
    try:
        common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        main_root = common.parent
        name = main_root.name
        sha = git(repo, "rev-parse", "HEAD")
        dirty = [l for l in git(repo, "status", "--porcelain", "--untracked-files=no").splitlines() if l]
    except (RuntimeError, OSError) as exc:
        print(f"f0_wsl: not a git repository: {exc}", file=sys.stderr)
        return RC_SETUP
    if dirty:
        print("f0_wsl: REFUSED - uncommitted tracked changes (commit first):", *dirty, sep="\n  ", file=sys.stderr)
        return RC_DIRTY
    # only this monorepo carries the canonical suite runner (no config-file literal here:
    # the repo's resolver guard forbids naming root files outside shipwright_paths)
    suite = (repo / "shared/scripts/tools/run_test_suite.py").is_file()
    needs_node = not suite
    why = preflight(needs_node)
    if why:
        return native(why)
    default = "main"
    try:
        default = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/", 1)[1]
    except RuntimeError:
        pass
    # --- handoff by git: exact commit + default branch, never file copies
    # the suite's diff-coverage gate runs `git fetch origin main` itself: the mirror needs the SAME origin CI uses
    try:
        url = git(repo, "config", "--get", "remote.origin.url")
    except RuntimeError:
        url = ""
    origin_cmd = (f"(git remote set-url origin {shlex.quote(url)} 2>/dev/null || git remote add origin {shlex.quote(url)}) "
                  f"&& git fetch -q --no-tags origin {default}") if url else         f"git fetch -q --no-tags {shlex.quote(wpath(common))} '+refs/remotes/origin/{default}:refs/remotes/origin/{default}'"
    mirror, wt = f"{MIRROR_BASE}/{name}", f"{MIRROR_BASE}/{name}-runs/{a.run_id}"
    src = wpath(common)
    fetch_up = shlex.quote("git -c uploadpack.allowAnySHA1InWant=true upload-pack")
    setup = f"""set -e; {PATHS}
M="{mirror}"; mkdir -p "{MIRROR_BASE}/{name}-runs"; M=$(eval echo "$M"); W=$(eval echo "{wt}")
[ -d "$M/.git" ] || git init -q "$M"
cd "$M"; git config gc.auto 0
git fetch -q --no-tags --upload-pack {fetch_up} {shlex.quote(src)} {sha} || exit 91
{origin_cmd} || exit 92
git worktree prune; [ -d "$W" ] && git worktree remove --force "$W"
git worktree add -q --detach "$W" {sha} || exit 93
echo "WT=$W"
"""
    r = wsl(setup)
    if r.returncode:
        print(f"f0_wsl: handoff failed rc={r.returncode}: {r.stderr.strip()}", file=sys.stderr)
        return RC_SETUP
    wtl = [l for l in r.stdout.splitlines() if l.startswith("WT=")][0][3:]
    print(f"f0_wsl: certifying {name}@{sha[:12]} in WSL ({wtl})")
    # --- deps + run
    if suite:
        body = f'uv sync -q && uv run python shared/scripts/tools/run_test_suite.py --project-root . --run-id {shlex.quote(a.run_id)}' + (' --full' if a.full else '')
    else:
        user = " ".join(shlex.quote(c) for c in a.cmd) if a.cmd else (
            'for d in . server client; do [ -f "$d/package.json" ] && grep -q \'"test"\' "$d/package.json" '
            '&& { (cd "$d" && npm test --silent) || rc=1; }; done; exit ${rc:-0}')
        body = ('for d in . server client; do [ -f "$d/package-lock.json" ] && (cd "$d" && npm ci --no-audit --no-fund >/dev/null) '
                '|| true; done; ' + f'bash -c {shlex.quote(user)}')
    if not suite:
        # one slot of the shared per-user pool, via the shipwright mirror's own admission code
        helper = prepare_helper(a, repo)
        if isinstance(helper, int):
            return helper
        body = (f'export VITEST_MAX_WORKERS={a.weight} VITEST_MAX_THREADS={a.weight} VITEST_MAX_FORKS={a.weight}; ' + body)
        body = (f'uv run --no-project --python 3.11 python "{wpath(SLOT)}" --shipwright-root "{helper}" '
                f'--cwd . --run-id {shlex.quote(a.run_id)} --weight {a.weight} -- bash -c {shlex.quote(body)}')
    run = wsl(f'{PATHS}; export TMPDIR="$HOME/f0-tmp"; mkdir -p "$TMPDIR"; cd "{wtl}" && {body}', stream=True)
    rc = 0 if run.returncode == 0 else 1
    # --- results back
    copied = copy_back(wtl, mirror, main_root, repo, suite, a.run_id)
    result = {"executor": "wsl", "certified_commit": sha, "run_id": a.run_id, "repo": name,
              "exit_code": run.returncode, "seconds": round(time.monotonic() - t0, 1), "copied": copied}
    out = main_root / ".shipwright" / "runs" / "f0-wsl" / f"{a.run_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if not a.keep:
        wsl(f'cd "$(eval echo "{mirror}")" && git worktree remove --force "{wtl}"')
    print(f"f0_wsl: rc={run.returncode} in {result['seconds']}s; result file {out}")
    return rc


def prepare_helper(a: argparse.Namespace, repo: Path) -> str | int:
    """A shipwright checkout inside WSL that holds the admission code (``#1151`` or later)."""
    me = Path(__file__).resolve().parents[1]
    common = Path(git(me, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    sha = git(me, "rev-parse", "HEAD")
    m = f"{MIRROR_BASE}/shipwright"
    up = shlex.quote("git -c uploadpack.allowAnySHA1InWant=true upload-pack")
    r = wsl(f"""set -e; M=$(eval echo "{m}"); [ -d "$M/.git" ] || git init -q "$M"; cd "$M"; git config gc.auto 0
git fetch -q --no-tags --upload-pack {up} {shlex.quote(wpath(common))} {sha}
H="$M-runs/helper"; mkdir -p "$M-runs"; git worktree prune
if [ -d "$H" ]; then git -C "$H" checkout -q --detach {sha}; else git worktree add -q --detach "$H" {sha}; fi
echo "$H" """)
    if r.returncode:
        print(f"f0_wsl: helper checkout failed: {r.stderr.strip()}", file=sys.stderr)
        return RC_SETUP
    return r.stdout.strip().splitlines()[-1]


def copy_back(wtl: str, mirror: str, main_root: Path, repo: Path, suite: bool, run_id: str) -> list[str]:
    """Copy this run's artefacts to the same relative paths (cp from inside WSL, so the
    bytes never pass through Python); return the relative paths that moved."""
    dst_main, dst_wt = wpath(main_root), wpath(repo)
    script = f"""set -u; M=$(eval echo "{mirror}")
copy() {{ src="$1"; dst="$2"; mkdir -p "$dst"; (cd "$src" && cp -a --parents "${{@:3}}" "$dst") ; }}
if [ {1 if suite else 0} = 1 ] && [ -d "$M/.shipwright/runs/f0-evidence" ]; then
  mkdir -p "{dst_main}/.shipwright/runs"; cp -a "$M/.shipwright/runs/f0-evidence/." "{dst_main}/.shipwright/runs/f0-evidence/" && echo "MOVED .shipwright/runs/f0-evidence"
fi
cd "{wtl}" || exit 0
git ls-files --others --exclude-standard -z | grep -zEv '(^|/)(node_modules|[.]venv|__pycache__|[.]pytest_cache|[.]ruff_cache|[.]cache)(/|$)'   | while IFS= read -r -d '' f; do mkdir -p "{dst_wt}/$(dirname "$f")"; cp -a "$f" "{dst_wt}/$f" && echo "MOVED $f"; done
"""
    r = wsl(script)
    moved = [l[6:] for l in r.stdout.splitlines() if l.startswith("MOVED ")]
    rewrite_paths(main_root, wtl, mirror)
    return moved


def rewrite_paths(main_root: Path, wtl: str, mirror: str) -> None:
    """Linux absolute paths in copied JSON manifests would dangle on Windows: rewrite the
    per-run WSL worktree / mirror prefixes to the Windows main root (forward slashes)."""
    root = main_root / ".shipwright" / "runs" / "f0-evidence"
    if not root.is_dir():
        return
    home = wsl("echo $HOME").stdout.strip()
    mirror_abs = mirror.replace("$HOME", home)
    for f in root.rglob("*.json"):
        text = f.read_text(encoding="utf-8", errors="replace")
        new = text.replace(wtl, str(main_root).replace("\\", "/")).replace(mirror_abs, str(main_root).replace("\\", "/"))
        if new != text:
            f.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
