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
from ._layer_coverage_regen import _merge_base, regenerate_base_head
from ._tag_binding_catalog import CatalogError
from ._tag_binding_class_set import ClassSet, class_set, declaring_ids, digest_reader, load_catalogs
from .git_helpers import _run_git, git_context
from .tag_binding_gate import _changed_paths

__all__ = ["tree_class_report"]


def tree_class_report(project_root: Path | str, manifest: dict) -> ClassSet:
    """Honoured classed tests of the tree at ``project_root`` (``manifest`` = the collector's manifest of it).
    Raises ``VocabularyError`` when the shipped vocabulary is missing - the caller decides what that costs."""
    root = Path(project_root)
    vocab = load_vocabulary()
    if git_context(root) != "work_tree":
        return ClassSet({}, [], ["not a git work tree: no catalog can be read at a merge-base, so no test is classed"])
    rc, head_sha, _ = _run_git(root, "rev-parse", "HEAD")
    if rc != 0 or not head_sha.strip():
        return ClassSet({}, [], ["the repository has no commit yet: no test is classed"])
    base_sha = _merge_base(root, head_sha.strip()) or head_sha.strip()

    def read(path: str, side: str) -> str | None:
        if side == "base":
            return spec_text_at(root, base_sha, path)
        try:
            return (root / path).read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""
        except (OSError, ValueError):
            return None

    try:
        catalogs = load_catalogs(read, vocab)
    except CatalogError as exc:
        return ClassSet({}, [], [f"the class catalog is refused ({exc}): no test is classed"])
    if not declaring_ids(read, manifest):
        return ClassSet({}, [], [])  # nothing declares a class: no base to regenerate, nothing to report
    base_manifest = changed = digests = None
    if base_sha != head_sha.strip():  # a branch: judge it as the gate does - a stand-in correction included
        regen = regenerate_base_head(root, head_sha.strip(), with_evidence=False, base_prune_only=True)
        changed = _changed_paths(root, base_sha, head_sha.strip())
        if regen is not None and changed is not None:
            base_manifest, digests = regen[0], digest_reader(read)
        else:
            changed = None
    result = class_set(read, manifest, catalogs, vocab, base=base_manifest, changed=changed, digests=digests)
    if base_manifest is None and base_sha != head_sha.strip():
        result.warnings.append("the merge-base manifest could not be regenerated: judged as a whole tree, "
                               "so a stand-in correction F11 would refuse is not seen here")
    return result
