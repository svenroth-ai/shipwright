"""F11 gate: every ``confirmed`` element of the committed ``intent.md`` has a recorded human confirmation.

Campaign intent-pyramid, U2a1 (brief section 4). The rule itself is ``lib/intent_confirmation_rule.evaluate``;
this module only reads the COMMITTED bytes (``git show``) and decides when the gate applies. It applies when the
iterate's branch changes ``intent.md`` or a confirmation drop file, so a repo with no intent, and any iterate that
does not touch it, is untouched (no cost, no new always-on suite). A file that cannot be parsed is red, never clean.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.intent_confirmation import CONFIRM_DIR_REL, INTENT_REL, elements_of  # noqa: E402
from lib.intent_parser import parse_intent  # noqa: E402
from lib.intent_confirmation_rule import evaluate, evaluate_change  # noqa: E402

from .common import CheckResult, Severity  # noqa: E402
from .git_helpers import _branch_base_commit, _iterate_changed_paths, _run_git, git_context  # noqa: E402

__all__ = ["CHECK_NAME", "check_intent_confirmation"]

CHECK_NAME = "intent confirmation recorded"


def _show(project_root: Path, commit: str, rel: str) -> str | None:
    rc, out, _ = _run_git(project_root, "show", f"{commit}:{rel}")
    return out if rc == 0 else None


def _drop_files(project_root: Path, commit: str) -> dict[str, str] | None:
    """Every record file of ``commit``'s tree (name -> text); ``None`` when git cannot say."""
    rc, out, _ = _run_git(project_root, "ls-tree", "-r", "--name-only", commit, "--", CONFIRM_DIR_REL)
    if rc != 0:
        return None
    files: dict[str, str] = {}
    for rel in (ln for ln in out.splitlines() if ln.endswith(".jsonl")):
        body = _show(project_root, commit, rel)
        if body is None:
            return None
        files[rel[len(CONFIRM_DIR_REL) + 1:]] = body          # keyed by the path below the folder: a nested file stays visible
    return files


_T = 30            # seconds for the git calls added by U2c


def _local_trunk_base(project_root: Path, commit: str) -> str | None:
    """The base for a repo with NO remote: the local ``main`` / ``master`` (with a remote a missing trunk stays "cannot verify").
    A commit made directly on the trunk is compared with its parent; a root commit has no base."""
    rc, remotes, _ = _run_git(project_root, "remote", timeout=_T)
    if rc != 0 or remotes.strip():
        return None
    rc, sha, _ = _run_git(project_root, "rev-parse", "--verify", "-q", f"{commit}^{{commit}}", timeout=_T)
    if rc != 0 or not sha.strip():
        return None
    for name in ("main", "master"):
        rc, out, _ = _run_git(project_root, "merge-base", name, sha.strip(), timeout=_T)
        if rc == 0 and out.strip():
            if out.strip() != sha.strip():
                return out.strip()
            rc, parent, _ = _run_git(project_root, "rev-parse", "--verify", "-q", f"{sha.strip()}^1", timeout=_T)
            return parent.strip() if rc == 0 and parent.strip() else None
    return None


def _trunk_base(project_root: Path, commit: str) -> str | None:
    """Where the branch left the trunk (``None`` when it cannot be told)."""
    return _branch_base_commit(project_root, commit) or _local_trunk_base(project_root, commit)


def _no_base(project_root: Path, commit: str, intent: str | None, files: dict[str, str]) -> list[str]:
    """No base resolves. "Not applicable" must come from HISTORY: only a repo that never had ``intent.md`` or a record has nothing
    to hide (the commit's own tree cannot say: deleting the file and its records would look like "none")."""
    red = ["no merge-base with the trunk resolves (cannot verify which elements changed)"]
    rc, seen, _ = _run_git(project_root, "log", "-1", "--format=%H", commit, "--", INTENT_REL, CONFIRM_DIR_REL, timeout=_T)
    if rc != 0:
        return red
    if not seen.strip():
        return []                                   # the repo never had either
    rc, _parent, _ = _run_git(project_root, "rev-parse", "--verify", "-q", f"{commit}^1", timeout=_T)
    if rc != 0:                                     # a root commit: its own content is all the history there is
        if files:
            return red
        try:
            return red if intent is not None and any(e["status"] == "confirmed" for e in elements_of(parse_intent(intent))) else []
        except ValueError:
            return red
    return red


def _append_only(project_root: Path, commit: str, files: dict[str, str]) -> list[str]:
    """A record file of the merge-base must survive in the commit and only grow (a cut tail hides a reject)."""
    base = _trunk_base(project_root, commit)
    if base and base == commit.strip():
        return []                    # the commit is the trunk itself
    if not base:
        return ["no merge-base with the trunk resolves (cannot verify the record files only grew)"] if files else []
    older = _drop_files(project_root, base)
    if older is None:
        return ["the record files of the merge-base cannot be read (cannot verify they only grew)"]
    out = []
    for name, text in sorted(older.items()):
        if name not in files:
            out.append(f"record file {name} was deleted")
        elif not files[name].startswith(text):
            out.append(f"record file {name} was shortened or rewritten (records are append-only)")
    return out


def _ignored(project_root: Path, rel: str) -> bool:
    rc, _out, _ = _run_git(project_root, "check-ignore", "-q", "--", rel)
    return rc == 0


def _worktree_drift(project_root: Path, files: dict[str, str]) -> list[str]:
    """A record the working tree has but the commit does not (staged before a later answer) was left out of the PR."""
    folder = project_root / CONFIRM_DIR_REL
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.jsonl")):
        body = path.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
        if path.name not in files:
            rel = f"{CONFIRM_DIR_REL}/{path.name}"
            out.append(f"record file {path.name} is gitignored, so it can never be committed (remove the ignore rule for {CONFIRM_DIR_REL})"
                       if _ignored(project_root, rel) else f"record file {path.name} is not in the commit")
        elif body != files[path.name]:
            out.append(f"record file {path.name} differs from the commit (a record was left out of it)")
    return out


def _changed(project_root: Path, commit: str, intent: str | None, files: dict[str, str]) -> list[str]:
    """U2c: a confirmed element this branch reworded (and set back) or removed needs a record of this branch."""
    base = _trunk_base(project_root, commit)
    if not base:
        return _no_base(project_root, commit, intent, files)
    if base == commit.strip():
        return []
    base_files = _drop_files(project_root, base)
    if base_files is None:
        return ["the records of the merge-base cannot be read (cannot verify which elements changed)"]
    base_intent = _show(project_root, base, INTENT_REL)
    if base_intent is None:                 # absent at the merge-base, or git failed: only ls-tree can tell them apart
        rc, out, _ = _run_git(project_root, "ls-tree", "--name-only", base, "--", INTENT_REL)
        if rc != 0 or out.strip():
            return ["the intent.md of the merge-base cannot be read (cannot verify which elements changed)"]
    return evaluate_change(base_intent, intent, files, base_files)


def check_intent_confirmation(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    if not commit_hash:
        return CheckResult(CHECK_NAME, None, "skipped (no --commit supplied)", severity=Severity.SKIPPED.value)
    ctx = git_context(project_root)
    if ctx == "not_git":
        return CheckResult(CHECK_NAME, None, "skipped: not a git work tree", severity=Severity.SKIPPED.value)
    if ctx != "work_tree":
        return CheckResult(CHECK_NAME, False, "git could not be read (cannot verify)", severity=Severity.ERROR.value)
    changed = _iterate_changed_paths(project_root, commit_hash)
    if not _branch_base_commit(project_root, commit_hash):        # no corroborated trunk: a remoteless branch is measured against the local one
        fallback = _local_trunk_base(project_root, commit_hash)
        if fallback:
            rc, out, _ = _run_git(project_root, "-c", "core.quotePath=false", "diff", "--name-only", f"{fallback}..{commit_hash}", timeout=_T)
            if rc == 0:
                changed = [ln for ln in out.splitlines() if ln.strip()]
    # an unknown diff is "blind, not clean": evaluate anyway (a repo with no intent.md still passes below)
    if changed is not None and not any(p == INTENT_REL or p.startswith(CONFIRM_DIR_REL + "/") for p in (q.replace("\\", "/") for q in changed)):
        # the scope skip never hides a record left out of the commit (a reject written after the commit was staged)
        committed = _drop_files(project_root, commit_hash) if (project_root / CONFIRM_DIR_REL).is_dir() else {}
        if committed is None:               # git could not say: not the same as "no record file is in the commit"
            return CheckResult(CHECK_NAME, False, "git could not list the confirmation records of the commit (cannot verify)",
                               severity=Severity.ERROR.value)
        left_out = _worktree_drift(project_root, committed) if committed or (project_root / CONFIRM_DIR_REL).is_dir() else []
        if left_out:
            return CheckResult(CHECK_NAME, False, "; ".join(left_out[:6]) + " - the record is part of the answer history: commit it",
                               severity=Severity.ERROR.value)
        return CheckResult(CHECK_NAME, None, "skipped: this change touches neither intent.md nor a confirmation record",
                           severity=Severity.SKIPPED.value)
    intent = _show(project_root, commit_hash, INTENT_REL)
    if intent is None:
        rc, out, _ = _run_git(project_root, "ls-tree", "--name-only", commit_hash, "--", INTENT_REL)
        if rc != 0 or out.strip():
            return CheckResult(CHECK_NAME, False, "cannot read the committed intent.md (cannot verify)", severity=Severity.ERROR.value)
        kept = _drop_files(project_root, commit_hash)
        gone = (_append_only(project_root, commit_hash, kept) + _worktree_drift(project_root, kept) + _changed(project_root, commit_hash, None, kept)
                if kept is not None else ["the confirmation records of the commit cannot be read (cannot verify)"])
        if gone:
            return CheckResult(CHECK_NAME, False, "; ".join(gone[:6]), severity=Severity.ERROR.value)
        return CheckResult(CHECK_NAME, True, "no committed intent.md (nothing to confirm)")
    files = _drop_files(project_root, commit_hash)
    if files is None:
        return CheckResult(CHECK_NAME, False, "cannot read the confirmation records of the commit (cannot verify)",
                           severity=Severity.ERROR.value)
    problems = _append_only(project_root, commit_hash, files) + _worktree_drift(project_root, files) + evaluate(intent, files) + _changed(project_root, commit_hash, intent, files)
    if problems:
        return CheckResult(CHECK_NAME, False, f"{len(problems)} problem(s): " + "; ".join(problems[:6]) +
                           " - confirm in a Claude Code session through the AskUserQuestion dialog (the hook writes the record), never by hand; under Codex elements stay assumption",
                           severity=Severity.ERROR.value)
    return CheckResult(CHECK_NAME, True, f"{len(files)} record file(s); every confirmed element is backed")
