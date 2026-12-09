"""The class report of a working tree: the entry point the traceability collector loads.

``tree_class_report(project_root, manifest)`` answers "which tests of this tree does finishing count as a declared
class?" - by the SAME :func:`._tag_binding_class_set.class_set` the F11 gate and the ratchet run. The head side is
the working tree (the collector scanned it); the merge-base side is git: the catalog as it stood at the merge-base
with the default branch, or at HEAD itself when HEAD IS the trunk tip (a tree at rest has no earlier base, and a
catalog entry that is not committed grants nothing). No git work tree, or an unreadable catalog, classes nothing.

Why it lives here and not in the compliance plugin: the marker grammar and the honouring rules are shared code
(``lib/test_class_marks.py``, ``_tag_binding_infra_pass.py``); a second reader in a plugin could drift from the gate.
On a branch (a real merge-base) the merge-base manifest is regenerated and the pass runs per diff, exactly as the gate
does, so a test the gate refuses is not reported as classed; at rest (HEAD is the trunk tip) the head manifest stands
for both sides.
"""

from __future__ import annotations

from pathlib import Path

from lib.test_class_marks import load_vocabulary

from ._layer_coverage_ac import spec_text_at
from ._layer_coverage_regen import _base_and_renames, _load_collector, _merge_base
from ._tag_binding_catalog import CatalogError
from ._tag_binding_class_set import ClassSet, class_set, declaring_ids, digest_reader, load_catalogs
from .git_helpers import _run_git, git_context
from .tag_binding_gate import _changed_paths

__all__ = ["tree_class_report"]


def _at_rest(root: Path, head: str) -> bool:
    """HEAD IS the tip of a resolvable default branch (no earlier base exists, so the committed catalog is the base).
    ``_merge_base`` answers ``""`` both then and when NO default-branch ref resolves; only the first is at rest."""
    refs = ["origin/main", "origin/master", "main", "master"]
    rc, sym, _ = _run_git(root, "rev-parse", "--abbrev-ref", "origin/HEAD")
    refs += [sym.strip()] if rc == 0 and sym.strip().startswith("origin/") else []
    rc, up, _ = _run_git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    refs += [up.strip()] if rc == 0 and up.strip() and up.strip() != "@{u}" else []
    return any(_run_git(root, "rev-parse", "--verify", "-q", ref)[1].strip() == head for ref in refs)


def tree_class_report(project_root: Path | str, manifest: dict) -> ClassSet:
    """Honoured classed tests of the tree at ``project_root`` (``manifest`` = the collector's manifest of it).
    Raises ``VocabularyError`` when the shipped vocabulary is missing - the caller decides what that costs.
    The head side is the working tree: an uncommitted edit is judged without its diff (F11 judges the commit), so
    a dirty tree is reported with a warning."""
    root = Path(project_root)

    def head_read(path: str) -> str | None:
        try:
            return (root / path).read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""
        except (OSError, ValueError):
            return None

    if not declaring_ids(lambda p, _s: head_read(p), manifest):
        return ClassSet({}, [], [])  # nothing declares a class: no git, no vocabulary, nothing to report
    vocab = load_vocabulary()
    if git_context(root) != "work_tree":
        return ClassSet({}, [], ["not a git work tree: no catalog can be read at a merge-base, so no test is classed"])
    rc, head_out, _ = _run_git(root, "rev-parse", "HEAD")
    head = head_out.strip()
    if rc != 0 or not head:
        return ClassSet({}, [], ["the repository has no commit yet: no test is classed"])
    base_sha = _merge_base(root, head)
    if not base_sha and not _at_rest(root, head):
        return ClassSet({}, [], ["no merge-base with a default branch can be resolved (fetch it), so F11 could not "
                                 "judge this tree either: no test is classed"])
    base_sha = base_sha or head

    def read(path: str, side: str) -> str | None:
        return spec_text_at(root, base_sha, path) if side == "base" else head_read(path)

    try:
        catalogs = load_catalogs(read, vocab)
    except CatalogError as exc:
        return ClassSet({}, [], [f"the class catalog is refused ({exc}): no test is classed"])
    base_manifest = changed = digests = None
    if base_sha != head:  # a branch: judge it as the gate does - a stand-in correction included
        loaded = _load_collector()
        built = _base_and_renames(root, head, loaded[0], loaded[1]) if loaded else None
        changed = _changed_paths(root, base_sha, head)
        if built is None or changed is None:
            return ClassSet({}, [], ["the merge-base manifest could not be regenerated, so F11 could not judge this "
                                     "branch either: no test is classed"])
        base_manifest, digests = built[0], digest_reader(read)
    result = class_set(read, manifest, catalogs, vocab, base=base_manifest, changed=changed, digests=digests)
    if result.classed and _run_git(root, "status", "--porcelain", "--untracked-files=no")[1].strip():
        result.warnings.append("the tree has uncommitted changes: they are judged without their diff (F11 judges "
                               "the commit)")
    return result
