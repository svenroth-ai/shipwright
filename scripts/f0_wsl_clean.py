"""MAINTAINER TOOL (not shipped): reap dead F0-in-WSL runs (worktree, scratch, marker, lock).

Every run holds an exclusive flock on ``<root>/locks/<repo>@<run>-<token>`` for as long as ANY process it
started is alive (the descriptor is inherited by children). So a lock that can be taken means the run is
dead - WSL restarted, the window was killed, the process tree is gone - and its leftovers can go. A lock
that cannot be taken means a live run (or an orphan still writing): never touched.
A worktree with no lock file at all (crashed between hand-off and start) is reaped once it is an hour old.
"""
from __future__ import annotations

from f0_wsl_io import BASE, LOCK, PATHS, TMPROOT, wsl

# bash function: reap one run given "<repo>" and "<run>-<token>"; returns 0 when gone, 1 when live.
REAP_FN = f"""reap() {{ local n="$1" id="$2" lk={BASE}/locks/"$1@$2"
  [ -e {BASE}/keep/"$id" ] && return 1
  if [ -e "$lk" ]; then ( exec 7>"$lk"; flock -n 7 ) || return 1; fi
  local W={BASE}/"$n"-runs/"$id"
  case "$W" in "$HOME"/*) ;; *) return 1;; esac
  [ -d {BASE}/"$n"/.git ] && git -C {BASE}/"$n" worktree remove --force "$W" 2>/dev/null
  rm -rf "$W" {TMPROOT}/"$id"; rm -f {BASE}/markers/"$id"* "$lk"; return 0; }}"""


def reap_all() -> str:
    """Reap every dead run. Returns the one-line report ('' when nothing was reaped or the call failed)."""
    r = wsl(f"""{PATHS}; {LOCK}
{REAP_FN}
n_reaped=0
for lk in {BASE}/locks/*@*; do [ -e "$lk" ] || continue; b=$(basename "$lk"); reap "${{b%%@*}}" "${{b#*@}}" && n_reaped=$((n_reaped+1)); done
for W in {BASE}/*-runs/*-????????; do [ -d "$W" ] || continue; id=$(basename "$W"); n=$(basename "$(dirname "$W")"); n="${{n%-runs}}"
  [ -e {BASE}/locks/"$n@$id" ] && continue
  [ -n "$(find "$W" -maxdepth 0 -mmin +60 2>/dev/null)" ] && reap "$n" "$id" && n_reaped=$((n_reaped+1)); done
rm -rf $(find {TMPROOT} -mindepth 1 -maxdepth 1 -mmin +1440 2>/dev/null | head -50) 2>/dev/null
echo "REAPED=$n_reaped"
""")
    line = next((x for x in r.stdout.splitlines() if x.startswith("REAPED=")), "")
    n = line[7:] if line else ""
    return f"cleaned up {n} dead earlier run(s)" if n.isdigit() and int(n) else ""


def reap_one(name: str, ident: str) -> bool:
    """Reap this invocation's own run at the end. False when something of it is still alive (left for the next start)."""
    r = wsl(f"""{PATHS}; {LOCK}
{REAP_FN}
reap {name} {ident}
""")
    return r.returncode == 0
