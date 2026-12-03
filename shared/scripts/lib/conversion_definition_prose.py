"""Prose-input facts of a conversion definition (campaign dfp-generator, unit G5).

``prose_inputs`` are the prompt files a conversion moves into code; ``prose_exclude`` names parts of them that stay.
Split from ``conversion_definition`` to keep each module small. Pure helpers over a repository view (``exists``,
``is_dir``, ``list_dir``): :func:`prose_files` is also what the pin search and the inventory use.
"""

from __future__ import annotations

__all__ = ["covered_by", "prose_files", "prose_problems"]


def covered_by(rel: str, roots) -> bool:
    """True when ``rel`` is one of ``roots`` or lies below one of them (POSIX, whole path segments)."""
    return any(rel == r or rel.startswith(r + "/") for r in roots)


def prose_files(definition: dict, view) -> list[str]:
    """Every prose file (repo-relative, sorted): the files of ``prose_inputs`` minus ``prose_exclude``, directories expanded."""
    out: set[str] = set()

    def walk(rel: str) -> None:
        if view.is_dir(rel):
            for name in view.list_dir(rel):
                walk(f"{rel}/{name}")
        elif view.exists(rel):
            out.add(rel)

    for root in definition["prose_inputs"]:
        walk(root)
    exclude = definition.get("prose_exclude", [])
    return sorted(f for f in out if not covered_by(f, exclude))


def prose_problems(d: dict, view) -> list[tuple[str, str]]:
    """``(pointer, message)`` pairs: the skill must be prose and not excluded, an exclusion must lie inside the prose."""
    out: list[tuple[str, str]] = []
    if not covered_by(d["skill_path"], d["prose_inputs"]):
        out.append(("/skill_path", "skill_path is not covered by prose_inputs (the skill is the first prose input)"))
    elif covered_by(d["skill_path"], d.get("prose_exclude", [])):
        out.append(("/skill_path", "skill_path is excluded by prose_exclude"))
    for i, rel in enumerate(d.get("prose_exclude", [])):
        if not covered_by(rel, d["prose_inputs"]):
            out.append((f"/prose_exclude/{i}", f"{rel!r} does not lie inside prose_inputs"))
    return out
