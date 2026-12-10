"""The set of tests a tree HONOURS as a declared class: ONE decision for the F11 gate, the ratchet and the report.

:func:`class_set` runs the gate's own :func:`._tag_binding_infra_pass.classify` (what a marker SAYS is
:class:`lib.test_class_marks.ClassMarks`; what is HONOURED is ``InfraResult.classed``) over every test of a tree
that carries a marker. Two callers, one rule:

* the per-diff callers (the F11 gate, the classed-set ratchet) hand in the merge-base manifest, the changed paths
  and the body digests - so a stand-in correction is judged exactly as the gate judges it;
* the whole-repo report (``test-traceability.json``) hands in no base: the head manifest stands for both sides and
  nothing is "changed", so only the catalog-at-the-merge-base, the vocabulary and the marker rules decide.

No git here: the caller supplies ``read(path, side)``. A missing shipped vocabulary raises
:class:`lib.test_class_marks.VocabularyError` - never an empty vocabulary.
"""

from __future__ import annotations

from typing import Callable, NamedTuple

from lib.test_class_marks import language_of

from ._tag_binding_catalog import CATALOG_PATH, LEGACY_CATALOG_PATH, parse_catalog, select_catalog_text
from ._tag_binding_core import _digests, _is_test_id, _split, manifest_tagged_ids
from ._tag_binding_infra import class_marks
from ._tag_binding_infra_pass import classify, units_by_test

__all__ = ["Catalogs", "ClassSet", "class_set", "declaring_ids", "digest_reader", "load_catalogs", "marked_files",
           "memo_reader"]

Reader = Callable[[str, str], "str | None"]
_MARKERS = ("covers_none", "@covers-none")  # a file without either substring declares no class


class Catalogs(NamedTuple):
    catalog: object            # the merge-base catalog (``None`` = unreadable: nothing can be granted)
    catalog_warning: str | None
    head_catalog: object       # the head catalog, for the "added in this change" explanation only
    head_warning: str | None
    base_text: str | None
    head_text: str | None
    base_legacy: bool          # the base is the pre-S1b list (the one migration change)


class ClassSet(NamedTuple):
    classed: dict[str, str]    # honoured test id (``file::name``) -> its class
    bad: list[tuple[str, str]]  # (test id, why) a declaration the rules refuse
    warnings: list[str]


def load_catalogs(read: Reader, vocab: dict[str, str], *, strict_head: bool = True) -> Catalogs:
    """The merge-base catalog (granting) and the head catalog (explaining), the way the gate has always read them.
    A refused class in the HEAD catalog raises :class:`CatalogError` (a bad head catalog must not reach main) unless
    ``strict_head`` is off (the tree read as ``head`` is itself the merge-base: a refused class already on main is dropped)."""
    head_text, _ = select_catalog_text(read, "head")
    migrating = bool((head_text or "").strip()) and read(LEGACY_CATALOG_PATH, "head") == ""
    base_text, base_legacy = select_catalog_text(read, "base", migrating)
    catalog, catalog_warning = parse_catalog(base_text, vocab, base_legacy, strict=False)
    head_catalog, head_warning = parse_catalog(head_text, vocab, strict=strict_head)
    head_catalog = head_catalog if head_catalog is not None else parse_catalog("", vocab)[0]
    return Catalogs(catalog, catalog_warning, head_catalog, head_warning, base_text, head_text, base_legacy)


def memo_reader(read: Reader) -> Reader:
    """``read`` remembered per ``(path, side)``: a tree file is fetched once however many passes look at it."""
    seen: dict[tuple[str, str], str | None] = {}

    def memo(path: str, side: str) -> str | None:
        key = (path, side)
        if key not in seen:
            seen[key] = read(path, side)
        return seen[key]
    return memo


def marked_files(run_git: Callable[..., tuple[int, str, str]], rev: str) -> set[str] | None:
    """The files of commit ``rev`` that contain a class marker, by ONE ``git grep`` instead of a ``git show`` per test
    file. ``None`` = git could not answer (the caller then reads every file, as before). Exit 1 with no output and no
    error text is "no file marked" only when git really ran: the runner reports a failed spawn as ``(1, "", "")`` too,
    so a clean answer is confirmed by a ``git --version`` probe."""
    args = ["-c", "grep.fullName=false", "grep", "-l", "-z", "-F", "--full-name"]
    for marker in _MARKERS:
        args += ["-e", marker]
    rc, out, _ = run_git(*args, rev, "--", ":/")
    if rc == 1 and not out:
        return set() if run_git("--version")[0] == 0 else None
    if rc != 0:
        return None
    prefix = f"{rev}:"
    return {part[len(prefix):] for part in out.split("\0") if part.startswith(prefix)}


def declaring_ids(read: Reader, head: dict, marked: set[str] | None = None) -> list[str]:
    ids = set(head.get("untagged_tests") or []) | manifest_tagged_ids(head)
    seen: dict[str, bool] = {}
    out = []
    for test in sorted(ids):
        path, name = _split(test)
        if not (_is_test_id(test) and name and language_of(path)):
            continue
        if marked is not None and path not in marked:
            continue  # the one git grep already said this file carries no marker
        if path not in seen:
            text = read(path, "head")
            seen[path] = bool(text) and any(m in text for m in _MARKERS)
        if seen[path]:
            out.append(test)
    return out


def class_set(read: Reader, head: dict, catalogs: Catalogs, vocab: dict[str, str], *, base: dict | None = None,
              changed: set[str] | None = None, digests=None, marked: set[str] | None = None) -> ClassSet:
    """Honoured classed tests of ``head``. ``base``/``changed``/``digests`` all given = the per-diff decision of the
    gate; all absent = the whole-repo decision (the head manifest is its own base, nothing changed)."""
    read = memo_reader(read)
    base = head if base is None else base
    changed = set() if changed is None else changed
    if digests is None:
        digests = lambda _t, _side: ("unchanged",)  # noqa: E731 - a whole-repo tree has no diff: no test is new
    if catalogs.catalog is None:
        return ClassSet({}, [], [f"{CATALOG_PATH} could not be read at the merge-base, so no test is classed"])
    ids = declaring_ids(read, head, marked)
    head_ids = set(head.get("untagged_tests") or []) | manifest_tagged_ids(head)
    res = classify(ids, read, digests, catalogs.catalog, units_by_test(base), units_by_test(head), head_ids,
                   changed, _is_test_id, vocab, catalogs.head_catalog)
    classed: dict[str, str] = {}
    for test in sorted(res.classed):
        path, name = _split(test)
        infos = class_marks(read(path, "head") or "", path, name) or []
        labels = sorted({label for info in infos for label in info.labels})
        if len(labels) == 1:
            classed[test] = labels[0]
        else:  # honoured with no single class cannot happen (the verdict demands one) - fail closed regardless
            res.bad.append((test, "its class could not be read back as one class"))
    return ClassSet(classed, list(res.bad), list(res.warnings))


def digest_reader(read: Reader):
    """The gate's body digests over ``read`` (the per-diff callers' ``digests`` argument)."""
    return lambda test, side: _digests(read, test, side)
