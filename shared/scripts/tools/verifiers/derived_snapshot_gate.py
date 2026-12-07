"""F11 gate — an iterate commit carries no derived snapshot
(iterate-2026-07-27-derived-snapshots-off-branch).

F6's add-list is *prose*. Prose does not stop a stray ``git add -A``, a hook, a
repair path, or a future implementation from staging the shared snapshots again —
and one such commit silently reinstates the conflict class this change removed
(external review, openai #5). ``restore_derived_to_head`` covers the producer that
writes them mid-run; this covers the commit itself.

An ERROR, not a warning. It was written as a WARNING first, on the reasoning that
the failure mode is a merge nuisance rather than a safety breach — external review
rejected that, correctly: F11 invokes the verifier WITHOUT ``--strict``, so a
warning here is indistinguishable from no check at all, and the stray commit merges
anyway. A thing called a gate has to gate. The remedy is cheap and local (unstage
the paths, amend), and the regression it prevents is the entire point of the
change.

Own module (not folded into ``iterate_checks.py``) because that file sits at 1054
of a 1062-line bloat baseline (ADR-093); adding a check body there would ratchet it.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.churn_merge import norm  # noqa: E402
from lib import shipwright_paths as _sp  # noqa: E402
from lib.derived_snapshots import (  # noqa: E402
    DERIVED_SNAPSHOTS,
    RESTORABLE_SNAPSHOTS,
)
from .common import CheckResult, Severity  # noqa: E402
from .git_helpers import _branch_base_commit, _iterate_changed_paths, _run_git  # noqa: E402

__all__ = ["check_no_derived_snapshots_committed"]

_NAME = "no derived snapshots in the iterate commit"


def _restore_flags(offenders: list[str]) -> str:
    """The `git restore` flags this remedy may safely suggest.

    ``--worktree`` on a RUN-WRITTEN path resets the file on disk to its pre-iterate
    state, destroying the ledger F5 just wrote — ``iterate_latest``, the test totals,
    ``test_completeness``, ``surface_verification``, ``ci_supplychain_ack``. That is
    trg-ad29a709 verbatim, and printing it here made it reachable by following this
    gate's own instructions, which is exactly what an operator copies under time
    pressure. Unstaging is enough to clear the gate; the worktree copy is the run's
    own evidence and must survive.
    """
    if set(offenders) - RESTORABLE_SNAPSHOTS:
        return "--staged"
    return "--staged --worktree"


def _remedy(project_root: Path, commit_hash: str, offenders: list[str]) -> str:
    """The instruction that actually clears this gate (trg-d0e4592e).

    The restore source is the branch's **merge-base with the default branch** —
    the state before the branch touched anything — resolved by the same
    ``_branch_base_commit`` the offender list itself comes from, so the command
    and the finding can never disagree about where the branch began.

    It used to say ``--source=HEAD~1``, which is a **no-op on the very shape this
    gate was taught to catch**. On a merge HEAD — the offender in an earlier
    commit with an ``ensure_current`` merge on top — ``HEAD~1`` is the FIRST
    PARENT, i.e. the branch's own pre-merge tip: precisely the commit carrying the
    offending snapshot. The restore writes the offending content over itself, the
    amend changes nothing the gate looks at, and the next run fails identically.
    Following the printed instruction was a dead end, not a fix.

    When no base resolves, **no command is printed at all**. A gate that already
    misdirected an operator once does not get to guess a second commit; the
    instruction is given in words instead, and clearing it stays possible.
    """
    base = _branch_base_commit(project_root, commit_hash)
    if base and base == (commit_hash or "").strip():
        # The commit is already CONTAINED in the trunk, so its own base is itself
        # — and `--source=<itself>` restores the offending content over itself.
        # That is trg-d0e4592e's exact shape returning through the side door
        # (Stage-3 doubt D9): reachable by re-running the verifier against a
        # commit that has since landed, which is an ordinary diagnostic. Fall
        # through to words rather than print a command that cannot work.
        base = None
    if not base:
        return (
            "Fix: restore these paths to the state your branch forked from and "
            "amend. No command is printed: the merge-base with the default branch "
            "did not resolve here, and naming the wrong commit is exactly what "
            "made the previous remedy a no-op on a merge HEAD"
        )
    return (
        f"Fix: `git restore --source={base[:12]} {_restore_flags(offenders)} "
        "-- <paths>` then amend"
    )


def _is_unchanged_relocation(project_root: Path, commit_hash: str, path: str) -> bool:
    """A snapshot that only MOVED: its blob at the commit equals the blob of its root-named file at the
    merge-base (the layout flip relocates the ledger into ``.shipwright/config/``). A relocation is not a
    rewrite: it adds no content two open PRs could collide on, and the tests that read the ledger need it
    to stay tracked. Any changed byte is still an offender."""
    base = _branch_base_commit(project_root, commit_hash)
    # The origin comes from the layout registry (the key that owns this new path), never from the file name alone.
    legacy = next((rels[-1] for rels in map(_sp.known_rels, _sp.keys_of(moves=True)) if rels[0] == path), None)
    if not base or not legacy or legacy == path:
        return False
    rc_new, new, _ = _run_git(project_root, "rev-parse", f"{commit_hash}:{path}")
    rc_old, old, _ = _run_git(project_root, "rev-parse", f"{base}:{legacy}")
    return rc_new == 0 and rc_old == 0 and bool(new.strip()) and new.strip() == old.strip()


def _is_ignored_removal(project_root: Path, commit_hash: str, path: str) -> bool:
    """The branch stopped tracking an ignored view (agent-docs C1): present at the merge base, absent at the
    commit, and covered by an ignore rule the COMMIT carries (a local-only exclude does not count). A removal
    collides with nothing, and refusing it would make untracking impossible."""
    # Without a resolvable base the offender list is the single commit's, so its parent is the matching side.
    base = _branch_base_commit(project_root, commit_hash) or f"{commit_hash}^"
    at_base, _, _ = _run_git(project_root, "cat-file", "-e", f"{base}:{path}")
    rc, listed, _ = _run_git(project_root, "ls-tree", "--name-only", commit_hash, "--", path)
    return at_base == 0 and rc == 0 and not listed.strip() and _committed_rule_covers(project_root, commit_hash, path)


def _committed_rule_covers(project_root: Path, commit_hash: str, path: str) -> bool:
    """The rule that ignores ``path`` is in a ``.gitignore`` the commit itself holds, unchanged since."""
    rc, out, _ = _run_git(project_root, "check-ignore", "--no-index", "-v", "--", path)
    if rc != 0 or "\t" not in out:
        return False
    source, _, pattern = out.split("\t", 1)[0].split(":", 2)
    if Path(source).is_absolute() or Path(source).name != ".gitignore" or pattern.startswith("!"):
        return False
    rc, committed, _ = _run_git(project_root, "show", f"{commit_hash}:{source}")
    if rc != 0:
        return False
    try:
        current = (Path(project_root) / source).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    # Same file, so the same rule order: a negation present in only one of the two cannot be masked.
    lines = [line.strip() for line in committed.splitlines() if line.strip()]
    return pattern in lines and lines == [line.strip() for line in current.splitlines() if line.strip()]


def check_no_derived_snapshots_committed(
    project_root: Path,
    run_id: str,
    commit_hash: str = "",
) -> CheckResult:
    """Fail when the iterate's commit touches any :data:`DERIVED_SNAPSHOTS` path.

    Skipped without a ``--commit`` (nothing to inspect) and when git cannot be
    read — this gate must never invent a finding out of an unreadable repo, the
    same fail-open posture the other commit-scoped iterate checks take. A project
    that does not track these paths simply never trips it.
    """
    if not commit_hash:
        return CheckResult(
            _NAME, None, "skipped (no --commit supplied)",
            severity=Severity.SKIPPED.value,
        )

    paths = _iterate_changed_paths(project_root, commit_hash)
    if paths is None:
        return CheckResult(
            _NAME, None,
            "skipped — the branch diff is unavailable. An EMPTY answer lands here "
            "too: `git show --name-only` prints nothing for a merge commit, so on a "
            "merge HEAD with no resolvable merge-base 'clean' cannot be told from "
            "'blind' — and this gate must never report the second as the first.",
            severity=Severity.SKIPPED.value,
        )

    offenders = sorted(p for p in {norm(p) for p in paths} & DERIVED_SNAPSHOTS
                       if not _is_unchanged_relocation(project_root, commit_hash, p)
                       and not _is_ignored_removal(project_root, commit_hash, p))
    # (see _restore_flags and _remedy for why the remedy is not a fixed string)
    if not offenders:
        return CheckResult(_NAME, True, f"{len(paths)} path(s), none derived")

    return CheckResult(
        _NAME, False,
        f"{len(offenders)} derived snapshot(s) committed: {', '.join(offenders)} — "
        "these are regenerated outside the iterate branch and must stay out of the PR "
        "(every iterate rewrites them, so N open PRs collide N(N-1)/2 times). "
        f"{_remedy(project_root, commit_hash, offenders)}; "
        "see shared/scripts/lib/derived_snapshots.py",
        severity=Severity.ERROR.value,
    )
