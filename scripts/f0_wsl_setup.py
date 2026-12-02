"""MAINTAINER TOOL (not shipped): preflight, hand-off and helper checkout of f0_wsl.py."""
from __future__ import annotations

import shlex
import subprocess  # nosec B404 - fixed argv, shell=False
from pathlib import Path

from f0_wsl_io import BASE, LOCK, PATHS, NODE_BIN, ROOTDIR, TMPROOT, UPLOAD_PACK, WSL_EXE, git, wpath, wsl

MIN_TMP_GB = 20


def preflight(needs_node: bool) -> str | None:
    """None when WSL can run F0, else the one-line reason."""
    try:
        r = subprocess.run([WSL_EXE, "-e", "true"], capture_output=True, timeout=60)  # noqa: S603
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"wsl.exe not usable ({exc.__class__.__name__})"
    if r.returncode:
        return "WSL distro not reachable (wsl.exe -e true failed)"
    node = (f'need node; need npm; case "$(node -v)" in v22.*) ;; *) echo "Node 22 required in WSL '
            f'(got $(node -v)); expected {NODE_BIN}"; exit 1;; esac') if needs_node else ":"
    checks = f"""{PATHS}
need() {{ command -v "$1" >/dev/null || {{ echo "missing in WSL: $1"; exit 1; }}; }}
need git; need uv; need flock
mkdir -p "$HOME/{ROOTDIR}/bin"; for b in uv uvx; do src=$(command -v "$b" 2>/dev/null) && ln -sfn "$(readlink -f "$src")" "$HOME/{ROOTDIR}/bin/$b"; done
{node}
[ -d "$HOME/.claude/plugins/cache/shipwright" ] || {{ echo "WSL plugin cache missing: run 'bash scripts/update-marketplace.sh' inside WSL once"; exit 1; }}
[ "$(stat -fc %T /sys/fs/cgroup 2>/dev/null)" = cgroup2fs ] || {{ echo "cgroup v2 not active"; exit 1; }}
systemctl --user show-environment >/dev/null 2>&1 || {{ echo "systemd user manager not running"; exit 1; }}
t={TMPROOT}; mkdir -p "$t"; [ "$(stat -fc %T "$t")" != tmpfs ] || {{ echo "$t is tmpfs (overflows); $HOME must be on a disk filesystem"; exit 1; }}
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


def wslconfig_note() -> str:
    """A hint (never a blocker) when the Windows-side WSL settings file is missing: without it WSL keeps up to
    half the RAM as cache for good (vmmemWSL) and its disk never shrinks. Does not touch anything."""
    if (Path.home() / ".wslconfig").is_file():
        return ""
    return ("no .wslconfig in your Windows user folder: WSL keeps cached memory (vmmemWSL) and its disk never shrinks. "
            "Suggested: [wsl2] memory=24GB, [experimental] autoMemoryReclaim=gradual, sparseVhd=true "
            "(takes effect after 'wsl --shutdown', which stops all WSL work)")
