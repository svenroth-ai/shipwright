"""F11 gate: every NEW entry of an ``approved_deltas.json`` carries an authority that resolves (iterate frozen-file-authority).

The freeze check of a converted plugin only needs an entry's ``approver`` and ``date`` not to be empty. This verifier reads the
entries the diff ADDS (head against the merge-base, so a backdated date or a rewritten old entry cannot hide) and refuses one
without ``authority = {kind, ref}`` or whose authority does not resolve against the base commit, the run's AC record or the
entry's own ``cites``. The rules and the four classes live in ``lib/frozen_authority.py``; this file only reads git.

Applies at EVERY complexity. A diff that changes neither an ``approved_deltas.json`` nor a file the lock of the base commit froze
(or a lock file) passes; an unobtainable diff fails closed. A conftest or pyproject of a project that froze nothing is no guard.
A frozen behaviour file changed without a lock re-pin needs an entry naming its new content by hash: the freeze test is not the only check.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import frozen_authority as fa  # noqa: E402
from lib.ac_record import read_records  # noqa: E402

from .common import CheckResult, Severity  # noqa: E402
from .git_helpers import _branch_base_commit, _iterate_changed_paths, _run_git, git_context  # noqa: E402

CHECK_NAME = "frozen-file authority"


_GIT_TIMEOUT = 20


def _show(project_root: Path, ref: str, rel: str) -> tuple[str, str]:
    """``("ok", text)`` | ``("missing", "")`` | ``("error", "")``: a path absent at ``ref`` is not a git failure."""
    rc, out, _ = _run_git(project_root, "ls-tree", ref, "--", rel, timeout=_GIT_TIMEOUT)
    if rc != 0:
        return "error", ""
    if not out.strip():
        return "missing", ""
    rc, text, _ = _run_git(project_root, "show", f"{ref}:{rel}", timeout=_GIT_TIMEOUT)
    return ("ok", text) if rc == 0 else ("error", "")


def _text(project_root: Path, ref: str, rel: str) -> str | None:
    """The file at ``ref``, or ``None`` when it is absent there (a read error is not absent: callers use ``_show``)."""
    state, text = _show(project_root, ref, rel)
    return text if state == "ok" else None


def _entries(project_root: Path, ref: str, rel: str) -> list[dict] | None:
    """The list in an ``approved_deltas.json`` at ``ref``; ``[]`` when the file is absent, ``None`` when git failed or it is no JSON list."""
    state, text = _show(project_root, ref, rel)
    if state == "error":
        return None
    if state == "missing" or not text.strip():
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, list) else None


_LOCKS = ("golden.lock.json", "promise.lock.json")


def _tree_names(project_root: Path, ref: str) -> list[str] | None:
    rc, out, _ = _run_git(project_root, "-c", "core.quotePath=false", "ls-tree", "-r", "--name-only", ref, timeout=_GIT_TIMEOUT)
    return [ln.strip() for ln in out.splitlines()] if rc == 0 else None


def _frozen_at(project_root: Path, base: str) -> tuple[dict[str, str | None], set[str]] | None:
    """``({path: its deltas file or None for a lock file}, plugin scopes that hold a lock)`` at the base commit; ``None`` when git failed."""
    names = _tree_names(project_root, base)
    if names is None:
        return None
    frozen: dict[str, str | None] = {}
    scopes: set[str] = set()
    for rel in names:
        folder, _, name = rel.rpartition("/")
        if name in _LOCKS:
            frozen[rel] = None
        if name == "golden.lock.json":
            scopes.add(fa.scope(rel))
            state, text = _show(project_root, base, rel)
            if state == "error":
                return None
            try:
                deltas = f"{folder}/{fa.DELTAS_NAME}" if folder else fa.DELTAS_NAME
                frozen.update({k: deltas for k in (json.loads(text).get("files") or {}) if isinstance(k, str)})
            except (ValueError, AttributeError):
                return None
    return frozen, scopes - {""}


def _sha(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def _head_lock(project_root: Path, head: str, deltas: str) -> dict | None:
    """The ``files`` map of the HEAD ``golden.lock.json`` next to ``deltas``; ``None`` when it is missing or unreadable."""
    folder = deltas.rpartition("/")[0]
    state, text = _show(project_root, head, f"{folder}/golden.lock.json" if folder else "golden.lock.json")
    try:
        files = json.loads(text).get("files") if state == "ok" else None
    except (ValueError, AttributeError):
        return None
    return files if isinstance(files, dict) else None


def _pinned(lock: dict | None, path: str) -> list[dict]:
    """The hash the head lock holds for ``path``, as an entry: a re-pin is approved by its own guard entry, for exactly that content."""
    locked = (lock or {}).get(path)
    return [{"scenario": path, "after": locked}] if isinstance(locked, str) else []


def _edit_problems(project_root: Path, head: str, edited: dict[str, str]) -> tuple[list[str], str | None]:
    """The frozen files changed without a lock re-pin: each needs a head entry naming its content. ``(problems, blind)``."""
    hashes: dict[str, str | None] = {}
    entries: dict[str, list[dict]] = {}
    for path, deltas in edited.items():
        state, text = _show(project_root, head, path)
        if state == "error":
            return [], f"{path} could not be read at the head"
        lock = _head_lock(project_root, head, deltas)
        if state == "missing" and lock is not None and path not in lock:
            continue            # removed on purpose: the head lock no longer names it (that lock change has its own guard entry)
        hashes[path] = _sha(text) if state == "ok" else None
        now = _entries(project_root, head, deltas)
        if now is None:
            return [], f"{deltas} could not be read at the head or is not a JSON list"
        entries[path] = now + _pinned(lock, path)
    return fa.unapproved_edits(hashes, entries), None


def collect(project_root: Path, run_id: str, commit: str, unit: str | None = None) -> tuple[list[tuple[dict, str]], list[str], str | None]:
    """``(new deltas with their class, problems, blind)``; ``blind`` says why the diff could not be read, else ``None``."""
    changed = _iterate_changed_paths(project_root, commit or "HEAD")
    if changed is None:
        return [], [], "the branch diff could not be read"
    norm = [c.replace("\\", "/") for c in changed]
    delta_files = [p for p in norm if p.rsplit("/", 1)[-1] == fa.DELTAS_NAME]
    candidates = [p for p in norm if fa.classify(p, norm) == "guard" and p.rsplit("/", 1)[-1] != fa.DELTAS_NAME]
    head, base = commit or "HEAD", _branch_base_commit(project_root, commit or "HEAD")
    head_names = _tree_names(project_root, head)
    if head_names is None:
        return [], [], "the file list of the head commit could not be read"
    if not delta_files and not any(n.rsplit("/", 1)[-1] in _LOCKS for n in (*head_names, *norm)):   # a lock deleted in the diff is no longer in the head tree
        return [], [], None          # nothing is frozen here: a consumer project, or a diff that never touched a frozen plugin
    if base is None:
        return [], [], "the merge-base could not be found"
    found = _frozen_at(project_root, base)
    if found is None:
        return [], [], "the frozen file set of the base commit could not be read"
    frozen, scopes = found
    touched = [p for p in candidates if p in frozen or fa.scope(p) in scopes]
    present = set(head_names)
    gone = [p for p, dl in frozen.items() if dl and p not in present]       # deleted or moved: a rename lists only the new path in the diff
    edited = {p: frozen[p] for p in dict.fromkeys([*norm, *gone]) if frozen.get(p) and fa.classify(p, norm) != "guard"}
    touched += [p for p in gone if fa.classify(p, norm) == "guard" and p not in touched]
    if not delta_files and not touched and not edited:
        return [], [], None
    unit = os.environ.get("SHIPWRIGHT_LOOP_UNIT_ID", "").strip() if unit is None else unit
    state, ac_text = _show(project_root, head, f".shipwright/planning/iterate/{run_id}/ac-record.jsonl")
    if state == "error":
        return [], [], "the AC record could not be read"
    records = read_records(project_root, run_id, text=ac_text)
    unattended = bool(unit) or bool(records and records[-1].get("unattended"))
    rows: list[tuple[dict, str]] = []
    problems: list[str] = []
    new_all: list[dict] = []
    for rel in delta_files:
        now, before = _entries(project_root, head, rel), _entries(project_root, base, rel)
        if now is None or before is None:
            problems.append(f"{rel}: could not be read at the head or at the base, or is not a JSON list (fail closed)")
            continue
        if fa.new_deltas(now, before):          # entries LEFT the list: only a re-pin does that, and a re-pin is the operator's
            touched.append(rel)
        for delta in fa.new_deltas(before, now):
            new_all.append(delta)
            auth = delta.get("authority") if isinstance(delta.get("authority"), dict) else {}
            shown = {**delta, "authority": {**auth, "inline": True}} if auth.get("kind") == "iterate_confirmation" and fa.inline_only(records) else delta
            rows.append((shown, fa.classify(delta.get("scenario"), norm)))
            problems += fa.delta_problems(delta, run_id=run_id, changed_paths=norm, ac_records=records, unit=unit, unattended=unattended,
                                          read_base=lambda p: _text(project_root, base, p))
    problems += fa.guard_problems(touched, new_all)
    if edited:
        more, blind = _edit_problems(project_root, head, edited)
        if blind:
            return rows, problems, blind
        problems += more
    return rows, problems, None


def check_frozen_authority(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    ctx = git_context(project_root)
    if ctx == "not_git":
        return CheckResult(CHECK_NAME, True, "skipped (not a git work tree)", severity=Severity.SKIPPED.value)
    if ctx != "work_tree":
        return CheckResult(CHECK_NAME, False, "git could not be read (fail closed)")
    rows, problems, blind = collect(project_root, run_id, commit_hash)
    if blind:
        return CheckResult(CHECK_NAME, False, f"{blind} (fail closed)")
    if problems:
        return CheckResult(CHECK_NAME, False, "; ".join(problems))
    if not rows:
        return CheckResult(CHECK_NAME, True, "no new approved delta in the diff")
    exceptions = [line for line in fa.render_report(rows) if line.startswith("EXCEPTION ")]
    tail = f"; exceptions: {' / '.join(exceptions)}" if exceptions else ""
    return CheckResult(CHECK_NAME, True, f"{len(rows)} new approved delta(s), every authority resolves{tail}")
