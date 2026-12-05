"""intent_note - what the grade says about product intent (intent pyramid U6c).

The Control Grade never scores a product intent: no dimension, no weight, no field in the report model (the WebUI renders
that model field for field, so the wire shape stays as it is). Without a declared intent the grade must still say so, in
words, instead of leaving a reader to wonder whether a missing intent was counted as a gap. This module owns the two
sentences; the renderers print one line from them, and nothing here reads or judges the content of the file.

A repository declares its intent in ``.shipwright/planning/intent.md``. The check is the file's existence inside the
repository: a directory of that name does not count, and neither does a symlink that leaves the repository (the same rule
``repo_context`` keeps for every read).
"""

from __future__ import annotations

from pathlib import Path

INTENT_RELPATH = ".shipwright/planning/intent.md"

NOT_APPLICABLE = (
    "not applicable - this repository declares no product intent (no .shipwright/planning/intent.md); "
    "intent is never scored, so its absence is not a gap and does not lower the grade."
)
DECLARED = (
    "not scored - this repository has a .shipwright/planning/intent.md; "
    "the grade does not use it (the compliance dashboard reports on it)."
)


def _declared(root: Path) -> bool:
    path = Path(root) / INTENT_RELPATH
    try:
        inside = path.resolve().is_relative_to(Path(root).resolve())
        return inside and path.is_file()
    except (OSError, RuntimeError, ValueError):  # RuntimeError: a symlink loop on Python 3.10-3.12; the note must never stop a grade
        return False


def intent_note(root: Path) -> str:
    """The one sentence the grade says about intent for the repository at ``root``."""
    return DECLARED if _declared(root) else NOT_APPLICABLE
