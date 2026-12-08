"""Canon self-heal + outbox sweep run right after a fresh worktree is created
(steps 4.6/4.7/5 of ``setup_iterate_worktree.setup()`` — AFTER step 4.5's
``lib.layer_promotion_sweep``, deliberately: that sweep needs ``HEAD`` to
still equal the worktree's freshly-fetched base, before either self-heal or
the outbox sweep can add a commit of their own).

Split out of that orchestrator purely to keep it under the file-size
guideline — no behavior change versus the pre-split code, same call order,
same reported warnings shape.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.gitattributes_selfheal import self_heal_gitattributes  # noqa: E402
from lib.gitignore_selfheal import self_heal_gitignore  # noqa: E402
from lib.ci_env import ci_active  # noqa: E402
from lib.local_views import SPARE_DIR, untrack_local_views  # noqa: E402
from lib.sweep_outbox import sweep_outbox_to_branch, sweep_warnings  # noqa: E402


def run_canon_and_outbox_sweeps(
    main_root: Path,
    worktree_path: Path,
    default_branch: str,
    *,
    note: Callable[[str], None],
    skip_committing_sweeps: bool = False,
) -> list[str]:
    """Self-heal the canon ``.gitattributes``/``.gitignore`` scaffolds into the
    worktree, then sweep the gitignored main-tree triage outbox into this
    worktree's tracked log + commit. Ordered deliberately: gitattributes
    before gitignore (D3 outbox-ignore block), both before the outbox sweep —
    either self-heal leaving the index dirty would false-skip the sweep's own
    staged-changes guard.

    ``skip_committing_sweeps`` is the caller's escape hatch for the one case
    where landing ANY commit here is unsafe: ``layer_promotion_sweep``
    reporting ``rollback_failed`` means its promotion commit may still be
    sitting on this branch, and the SKILL.md-documented recovery only knows
    how to drop it as the branch's TOP commit — a self-heal/outbox commit
    landing on top of it here would bury it and make that recovery refuse to
    act (external review, PR #725 round 13). Returns ``[]`` without touching
    the worktree when set.

    ``note`` is the caller's own stderr printer, kept as a callback so this
    module carries no opinion about the ``setup_iterate_worktree:`` prefix.
    Returns the operator-facing warning strings (already passed to ``note``
    for the ones that need it), for the caller to fold into its own payload.
    """
    if skip_committing_sweeps:
        return []
    warnings: list[str] = []

    ga = self_heal_gitattributes(worktree_path)
    gi = self_heal_gitignore(worktree_path)
    for label, heal in (("gitattributes", ga), ("gitignore", gi)):
        if heal.status == "error":
            note(f"{label} self-heal {heal.reason}")
        if heal.status != "no_change":
            warnings.append(
                f"{label} self-heal {heal.status}" + (f": {heal.reason}" if heal.reason else "")
            )

    if gi.config_hidden:  # R1d-2: a deliberate rule or an excluded parent hides moved config files
        warnings.append("gitignore hides Shipwright config files (a rule naming the file, or an ignored parent folder; check by hand): " + ", ".join(gi.config_hidden))

    sweep = sweep_outbox_to_branch(main_root, worktree_path, default_branch=default_branch)
    for note_text in sweep_warnings(sweep):
        note(note_text)
        warnings.append(note_text)

    # agent-docs C1, LAST: the staged removal would trip the sweep's own staged-changes guard.
    if not ci_active():
        views = untrack_local_views(worktree_path, main_root)
        if views["staged"]:
            text = ("staged the removal from git of " + ", ".join(views["staged"]) + " (ignored local views; the files "
                    "stay on disk, nothing is committed yet: it goes into this iterate's commit; `git restore --staged "
                    "<path>` keeps one tracked for this iterate only, a committed `!/<path>` line after the Shipwright "
                    f".gitignore block keeps it for good; a copy of the main checkout's file is in {SPARE_DIR}/, because pulling "
                    "the merged change removes it there, or refuses while that copy has local edits: then run "
                    "`git checkout -- <path>` there and pull again)")
            note(text)
            warnings.append(text)
        if views["skipped"]:
            warnings.append("local views still tracked: " + "; ".join(views["skipped"]))

    return warnings


__all__ = ["run_canon_and_outbox_sweeps"]
