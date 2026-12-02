"""MAINTAINER TOOL (not shipped): reap dead F0-in-WSL runs (worktree, scratch, marker, lock).

Every run holds an exclusive flock on ``<root>/locks/<repo>@<run>-<token>`` while its bash script and the pool
slot process live. The test workers do NOT inherit it (the suite starts them in their own session without
the descriptor), so liveness is checked twice: a free lock AND no process whose working directory is inside
the run's worktree. Only then is the run dead (WSL restarted, window killed) and its leftovers can go.
A lock file younger than two minutes is never reaped (the gap between creating it and taking it).
A worktree with no lock file at all (crashed between hand-off and start) is reaped once it is an hour old.
"""
from __future__ import annotations

from f0_wsl_io import BASE, LOCK, PATHS, TMPROOT, wsl

# Locks are opened READ-ONLY (7<): a write open would refresh the file age and keep it "young" forever.
# bash function: reap one run given "<repo>" and "<run>-<token>"; returns 0 when gone, 1 when live.
REAP_FN = f"""reap() {{ local n="$1" id="$2" lk={BASE}/locks/"$1@$2"
  [ -e {BASE}/keep/"$id" ] && return 1
  [ "${{3:-}}" = own ] || {{ [ -n "$(find "$lk" -mmin -2 2>/dev/null)" ] && return 1; }}  # young lock: a run still starting
  if [ -e "$lk" ]; then ( exec 7<"$lk"; flock -n 7 ) || return 1; fi
  local W={BASE}/"$n"-runs/"$id" p c
  for p in /proc/[0-9]*; do c=$(readlink "$p/cwd" 2>/dev/null); case "$c" in "$W"|"$W"/*) return 1;; esac; done
  case "$W" in "$HOME"/*) ;; *) return 1;; esac
  [ -d {BASE}/"$n"/.git ] && git -C {BASE}/"$n" worktree remove --force "$W" 2>/dev/null
  rm -rf "$W" {TMPROOT}/"$id"; rm -f {BASE}/markers/"$id" {BASE}/markers/"$id".lst "$lk"; return 0; }}"""


def reap_all() -> str:
    """Reap every dead run. Returns the one-line report ('' when nothing was reaped or the call failed)."""
    r = wsl(f"""{PATHS}; {LOCK}
{REAP_FN}
n_reaped=0
for lk in {BASE}/locks/*@*; do [ -e "$lk" ] || continue; b=$(basename "$lk"); reap "${{b%%@*}}" "${{b#*@}}" && n_reaped=$((n_reaped+1)); done
for W in {BASE}/*-runs/*-????????; do [ -d "$W" ] || continue; id=$(basename "$W"); n=$(basename "$(dirname "$W")"); n="${{n%-runs}}"
  [ -e {BASE}/locks/"$n@$id" ] && continue
  [ -n "$(find "$W" -maxdepth 0 -mmin +60 2>/dev/null)" ] && reap "$n" "$id" && n_reaped=$((n_reaped+1)); done
for T in {TMPROOT}/*-????????; do [ -d "$T" ] || continue; id=$(basename "$T")
  [ -n "$(find "$T" -maxdepth 0 -mmin +1440 2>/dev/null)" ] || continue
  [ -e {BASE}/keep/"$id" ] && continue
  held=0; for lk in {BASE}/locks/*@"$id"; do [ -e "$lk" ] && {{ ( exec 7<"$lk"; flock -n 7 ) || held=1; }}; done
  [ "$held" = 0 ] && rm -rf -- "$T"; done
echo "REAPED=$n_reaped"
""")
    line = next((x for x in r.stdout.splitlines() if x.startswith("REAPED=")), "")
    n = line[7:] if line else ""
    return f"cleaned up {n} dead earlier run(s)" if n.isdigit() and int(n) else ""


def reap_one(name: str, ident: str) -> bool:
    """Reap this invocation's own run at the end. False when something of it is still alive (left for the next start)."""
    r = wsl(f"""{PATHS}; {LOCK}
{REAP_FN}
reap {name} {ident} own
""")
    return r.returncode == 0
