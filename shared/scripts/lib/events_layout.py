"""Event-log LAYOUT: legacy single file vs per-run drop files.

``legacy`` (the one tracked ``shipwright_events.jsonl``) is the layout of every repo that does not
set ``events_layout``; a repo that sets ``drops`` writes ``.shipwright/events/drops/<key>--<wt8>--<nonce8>.jsonl``
instead (one file per run). The switch is the ``events_layout`` key in ``shipwright_sync_config.json``.

Layout precedence (campaign BRIEF section 2):

1. ``SHIPWRIGHT_EVENTS_LAYOUT`` env var -- a TEST-ONLY override, honoured ONLY when
   ``SHIPWRIGHT_EVENTS_LAYOUT_TEST=1`` is also set. The plain env var without the
   test flag changes nothing. Set by the test harness and this repo's own replay
   step; never by plugins or consumer CI templates.
2. ``events_layout`` in ``shipwright_sync_config.json``, read at runtime on every
   call (no cache). Absent / unknown value = ``legacy``, forever.
3. Default ``legacy``.

Format changes are drops-only: nothing here changes the bytes the legacy path
writes. ``resolve_events_write_path`` returns the literal legacy file under
``legacy``.

Append / rotation sequence and recovery (drops): under ``events_lock_path``'s lock
the writer (1) chooses the open drop of its key and worktree -- one not in HEAD's
tree -- or a fresh name, (2) appends one complete line with ``fsync``. A commit
"closes" a file simply by putting it into HEAD; the next write sees it there and
starts a new file, so a closed file is never edited. A crash between (1) and (2)
leaves at most a name that does not exist yet (files appear on the first complete
write; the folder alone is invisible to git); a torn line is recovered by
``read_jsonl_records`` exactly as in the legacy file, and the writer never appends to a
file that does not end in a newline: it opens a new one and leaves the torn file as it is
(a cut-off last line blocks the run's absence gates and F6 staging until a person deals with it). Same-key concurrent writers
serialize on the lock, so they share the one open file and every recorded event is
readable exactly once.

Every writer and reader honours the key. READING is ``lib/events_read.py``: the one
assembling reader with per-file status, layout independent.

The ``run`` stamp, 16-hex ids and the atomic append live in ``events_write``; fold/archive
tooling is ``tools/fold_events.py``. The advisory lock is ``events_lock_path`` -- the SAME untracked file
the legacy path already locks, so it lives OUTSIDE the tracked drops folder.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

from .events_log import DROPS_DIR, resolve_events_path
from .events_read import DROP_NAME, read_events_assembled, sanitize_key  # noqa: F401 -- re-exports
from .jsonl_records import ends_without_newline
from .events_sentinel import require_writable_layout
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402

SYNC_CONFIG = _sp.name("sync_config")
LAYOUTS = ("legacy", "drops")

ENV_LAYOUT = "SHIPWRIGHT_EVENTS_LAYOUT"
ENV_LAYOUT_TEST = "SHIPWRIGHT_EVENTS_LAYOUT_TEST"

_NONCE = re.compile(r"[0-9a-f]{8}\Z")  # \Z, never $: a trailing newline in a name must not pass


_SAID: set[str] = set()


def say_layout_fault(exc: Exception) -> None:
    """One stderr line per process and fault (R1e-2): a fault that repeats on every call must not flood the session."""
    if str(exc) not in _SAID:
        _SAID.add(str(exc))
        print(f"[shipwright:events] {exc} (readers use the default layout; event writes are refused until this is fixed)", file=sys.stderr)


def events_layout(project_root: Path | str) -> str:
    """Return ``"legacy"`` or ``"drops"`` for this tree (see module docstring)."""
    if os.environ.get(ENV_LAYOUT_TEST) == "1":
        forced = os.environ.get(ENV_LAYOUT, "").strip().lower()
        if forced in LAYOUTS:
            return forced
    try:
        cfg = json.loads((_sp.path("sync_config", Path(project_root))).read_text(encoding="utf-8-sig"))
        value = cfg.get("events_layout") if isinstance(cfg, dict) else None
    except _sp.LayoutError as exc:  # two copies of the sync config: the default layout, said once (R1e-2)
        say_layout_fault(exc)
        return "legacy"
    except (OSError, ValueError):
        return "legacy"
    return value if value in LAYOUTS else "legacy"


def events_lock_path(project_root: Path | str) -> Path:
    """The advisory lock file -- identical to the legacy ``<log>.lock``, untracked."""
    legacy = resolve_events_path(project_root)
    return _sp.lock_beside(legacy)


def _git_identity(root: Path) -> tuple[str, bool, str]:
    """(absolute git dir, is main tree, branch name or ``HEAD`` when detached).

    Branch is queried separately so an unborn HEAD only loses the branch name, never
    the worktree identity (``wt8`` must not change at the first commit).
    """
    def _q(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), "rev-parse", *args], capture_output=True,
                              text=True, timeout=15, check=True).stdout.strip()

    try:
        git_dir = os.path.realpath(_q("--absolute-git-dir"))
        common = Path(_q("--git-common-dir"))
        common = common if common.is_absolute() else root / common
        is_main = git_dir == os.path.realpath(common)
    except (OSError, subprocess.SubprocessError):
        return os.path.realpath(root), True, ""
    try:
        branch = _q("--abbrev-ref", "HEAD")
    except (OSError, subprocess.SubprocessError):
        branch = ""
    return git_dir, is_main, branch


def _wt8(git_dir: str) -> str:
    return hashlib.sha256(os.path.normcase(git_dir).encode("utf-8")).hexdigest()[:8]


def worktree_id(project_root: Path | str) -> str:
    """``wt8``: first 8 hex of sha256 of the writing worktree's OWN git dir."""
    return _wt8(_git_identity(Path(project_root))[0])


def _unit_identity(git_dir: str, is_main: bool, root: Path) -> str:
    """Tier 2: a campaign per-unit worktree names itself (``.worktrees/campaign-<slug>--<unit>``)."""
    if is_main:
        return ""
    folder = Path(os.path.realpath(root))
    return folder.name if folder.parent.name == ".worktrees" and "--" in folder.name else ""


def drop_key(project_root: Path | str, identity: tuple[str, bool, str] | None = None,
             run_id: str | None = None) -> str:
    """THE live key rule (DESIGN 4.1/10.2); one function for every writer.

    1. an explicit run id (``run_id`` argument, else ``SHIPWRIGHT_RUN_ID``) -- wins also in the main tree;
    2. the per-unit worktree's own identity; 3. ``_branch-<slug>``; 4. ``_detached-<wt8>``;
       ``_main`` only for main-tree writers. Always ``sanitize_key``-clean (<= 80 chars).
    """
    explicit = (run_id or os.environ.get("SHIPWRIGHT_RUN_ID", "")).strip()
    if explicit:
        return sanitize_key(explicit)
    return implicit_key(project_root, identity)


def implicit_key(project_root: Path | str, identity: tuple[str, bool, str] | None = None) -> str:
    """Tiers 2-4 of :func:`drop_key` (no explicit run id): what an event written WITHOUT one lands under."""
    git_dir, is_main, branch = identity or _git_identity(Path(project_root))
    if is_main:
        return "_main"
    unit = _unit_identity(git_dir, is_main, Path(project_root))
    if unit:
        return sanitize_key(unit)
    if branch and branch != "HEAD":
        return sanitize_key("_branch-" + branch)
    return "_detached-" + _wt8(git_dir)


def _names_in_head(root: Path) -> set[str] | None:
    """Drop file names already CLOSED: in HEAD's tree OR staged in the index.

    ``ls-tree`` + ``ls-files``, never ``git status``. A staged-but-uncommitted drop
    counts as closed (DESIGN 10.2: writers append only to UNTRACKED files), or an
    append between ``git add`` and ``git commit`` would edit a file that is then
    committed with N lines while the working copy holds N+1.

    ``set()`` for no repo; an unborn HEAD still honours the index (nothing is in a tree yet). ``None`` when the
    probe itself failed: the caller must then NOT reuse any existing file (a new
    file is always safe, a reused closed one is not).
    """
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "-q", "HEAD"],
                              capture_output=True, text=True, timeout=15)
        out = ""
        if head.returncode == 0:
            out = subprocess.run(
                ["git", "-C", str(root), "ls-tree", "--name-only", "HEAD", DROPS_DIR + "/"],
                capture_output=True, text=True, timeout=15, check=True,
            ).stdout
        # The index is read whether or not HEAD exists: on an UNBORN HEAD a staged drop is
        # still closed (S0 follow-up). No repo at all fails here and reads as "nothing committed".
        staged = subprocess.run(["git", "-C", str(root), "ls-files", "--", DROPS_DIR + "/"],
                                capture_output=True, text=True, timeout=15)
        if staged.returncode != 0:
            if head.returncode != 0:
                return set()
            raise subprocess.CalledProcessError(staged.returncode, "git ls-files")
        out += "\n" + staged.stdout
    except FileNotFoundError:
        return set()  # git not installed: not a repo, nothing committed
    except (OSError, subprocess.SubprocessError):
        return None
    return {line.rsplit("/", 1)[-1] for line in out.splitlines() if line}


def resolve_events_write_path(project_root: Path | str, run_id: str | None = None) -> Path:
    """Where the next event is appended. Call it INSIDE ``events_lock_path``'s lock.

    ``legacy``: ``resolve_events_path`` (today's behaviour).
    ``drops``: rotate-on-commit -- the open drop of this key and worktree (one in
    neither HEAD's tree nor the index), else a fresh file name with a new nonce. The file itself
    comes into existence on the first complete write; the folder alone is invisible
    to git, so no empty file is ever committed.
    """
    root = Path(project_root)
    layout = events_layout(root)
    require_writable_layout(root, layout)  # S7 sentinel: unknown layout / legacy write over drops fail closed
    if layout != "drops":
        return resolve_events_path(root)
    git_dir, is_main, branch = _git_identity(root)
    key, wt8 = drop_key(root, (git_dir, is_main, branch), run_id), _wt8(git_dir)
    prefix = f"{key}--{wt8}--"
    drops = root / DROPS_DIR
    drops.mkdir(parents=True, exist_ok=True)
    committed = _names_in_head(root)
    for path in sorted(drops.iterdir()) if committed is not None else ():
        name = path.name
        if (name.startswith(prefix) and name.endswith(".jsonl")
                and _NONCE.match(name[len(prefix):-len(".jsonl")])
                and name not in committed and not path.is_symlink()
                and not ends_without_newline(path)):  # a torn file is never appended to (it fails closed: unreadable = torn)
            return path
    name = f"{prefix}{uuid.uuid4().hex[:8]}.jsonl"
    if not DROP_NAME.match(name):  # structurally impossible after sanitize_key
        raise ValueError(f"refusing unsafe drop file name: {name!r}")
    return drops / name
