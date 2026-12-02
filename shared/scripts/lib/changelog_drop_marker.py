"""The breaking marker of a changelog drop (Q9): the one definition every reader and writer shares.

A drop that is breaking on purpose is named ``<run_id>_NNN.breaking.md`` instead of ``<run_id>_NNN.md``. The marker is
in the file NAME, not in the text, so nothing is guessed from what the bullet says (a ``**BREAKING**`` in the text with no
marker stays a plain bullet) and an old reader that knows no marker still reads the file as a normal drop. A drop with no
marker means "not breaking": every drop written before this field existed reads exactly as it did.

Stdlib only. ``write_changelog_drop.py`` (the writer, used by iterate F4 and the finalize bundle), ``aggregate_changelog.py``
(the Breaking Changes heading) and the changelog plugin's version suggestion (``checks/setup-changelog.py``, which loads this
file by path because the plugin and ``shared/scripts`` each have a ``lib`` package) all read the marker through here.
"""

from __future__ import annotations

from pathlib import Path

BREAKING_SUFFIX = ".breaking"  # sits between the counter and ``.md``
BREAKING_HEADING = "Breaking Changes"
DROP_DIRNAME = "CHANGELOG-unreleased.d"
CATEGORIES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")  # the aggregator's render order
MAX_DROP_FILE_BYTES = 64 * 1024  # the aggregator skips a larger drop


def is_breaking(name: str) -> bool:
    """True for a drop's file name or stem that carries the marker."""
    return (name[:-3] if name.endswith(".md") else name).endswith(BREAKING_SUFFIX)


def drop_filename(safe_run_id: str, counter: int, breaking: bool) -> str:
    return f"{safe_run_id}_{counter:03d}{BREAKING_SUFFIX if breaking else ''}.md"


def counter_taken(cat_dir: Path, safe_run_id: str, counter: int) -> bool:
    """A counter belongs to the plain AND the marked name: two drops of one run never share a number."""
    return any((cat_dir / drop_filename(safe_run_id, counter, marked)).exists() for marked in (False, True))


def count_breaking(project_root: Path) -> int:
    """How many pending drops carry the marker, counted by the aggregator's own rules (a drop it would not read, an
    unknown category folder, an empty or oversized file, a ``_`` name, a symlink, does not raise the version)."""
    base = project_root / DROP_DIRNAME
    found = 0
    for category in CATEGORIES:
        for path in (sorted(p for p in (base / category).glob("*.md") if is_breaking(p.name)) if (base / category).is_dir() else ()):  # one predicate for both sides, case-sensitive on every OS
            try:
                readable = (path.is_file() and not path.is_symlink() and not path.name.startswith("_")
                            and 0 < path.stat().st_size <= MAX_DROP_FILE_BYTES and bool(path.read_text(encoding="utf-8").strip()))
            except (OSError, UnicodeDecodeError):
                readable = False
            found += readable
    return found


def split_breaking(by_category: dict, order: tuple[str, ...]) -> tuple[list, dict]:
    """``(marked, rest)``: the marked ``(stem, text)`` bullets in category order, and the other bullets per category."""
    marked = [b for category in order for b in by_category.get(category) or [] if is_breaking(b[0])]
    return marked, {c: [b for b in bullets if not is_breaking(b[0])] for c, bullets in by_category.items()}
