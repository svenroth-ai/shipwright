"""The repo catalog of declared test classes: where it lives, how it is read, what an entry may say.

``.shipwright/config/shipwright_test_classes.json`` maps exact repo-relative test-file paths to shipped class names
(``lib/test_class_marks.py``). The gate reads it at the merge-base only (``_tag_binding_infra_pass``); on the one
change that introduces it, the pre-S1b list ``shared/config/infra_test_paths.json`` of the merge-base is the base.
"""

from __future__ import annotations

import json
import re
from typing import Callable

from lib.test_class_marks import language_of, load_vocabulary, refusal

__all__ = ["CATALOG_PATH", "LEGACY_CATALOG_PATH", "Catalog", "CatalogError", "parse_catalog", "select_catalog_text"]

#: The two labels the pre-S1b catalog allowed. Fixed here, so a legacy entry never widens when the vocabulary grows.
LEGACY_LABELS = ("tooling", "infra")
Reader = Callable[[str, str], "str | None"]
CATALOG_PATH = ".shipwright/config/shipwright_test_classes.json"
#: The pre-S1b catalog (a JSON list of paths): the base ONLY for the one change that introduces ``CATALOG_PATH``.
LEGACY_CATALOG_PATH = "shared/config/infra_test_paths.json"
_TEST_DIRS = frozenset({"tests", "test", "__tests__", "e2e", "integration-tests"})
_TEST_NAMED = re.compile(r"^(?:test_.*\.py|.*_test\.py|.*\.(?:test|spec)\.[cm]?[jt]sx?)$")


class CatalogError(ValueError):
    """The catalog names a class that is not shipped or cannot be evaluated: the check fails, never skips."""


class Catalog(frozenset):
    """The exact repo-relative test-file paths of a catalog (a plain ``frozenset`` of paths to every consumer);
    ``allowed`` maps each path to the shipped classes the repo permits for it."""
    allowed: dict[str, frozenset[str]]

    def __new__(cls, allowed: dict[str, frozenset[str]] | None = None):
        obj = super().__new__(cls, allowed or ())
        obj.allowed = dict(allowed or {})
        return obj




def _valid_entry(entry: object) -> bool:
    if (not isinstance(entry, str) or entry.startswith("/") or entry.endswith("/") or entry[1:2] == ":"
            or not language_of(entry)):
        return False
    name = entry.rsplit("/", 1)[-1]
    if not _TEST_NAMED.match(name) and not (language_of(entry) != "python" and _TEST_DIRS & set(entry.split("/")[:-1])):
        return False  # a catalog lists test files, never production modules
    parts = entry.split("/")  # exact and normalised: no `./`, `..`, empty component or glob character
    return not any(c in entry for c in "*?[]\\") and not {"", ".", ".."} & set(parts)


def select_catalog_text(read: Reader, side: str, migrating: bool = False) -> tuple[str | None, bool]:
    """``(text, legacy)`` of the catalog at ``side``: the new path when it has content there. The legacy list is
    read ONLY in the one migration change (``migrating``: the merge-base has no new catalog, head has one and no
    longer holds the legacy file - decided by the gate); in every other case it grants nothing, so a repo that never
    migrates, or a stale legacy file, approves nothing. ``""`` = absent, ``None`` = unreadable."""
    text = read(CATALOG_PATH, side)
    if text is None or text.strip() or not migrating:
        return text, False
    return read(LEGACY_CATALOG_PATH, side), True


def parse_catalog(text: str | None, vocab: dict[str, str] | None = None, legacy: bool = False,
                  strict: bool = True) -> tuple[Catalog | None, str | None]:
    """``(catalog, warning)`` of the catalog text read at the merge-base: ``""`` (absent: a repo with no catalog
    counts as empty) is the silent empty case, ``None`` (unreadable) means nothing can be granted, a malformed or
    invalid file is empty plus a WARNING. Exact repo-relative test-file paths only - a wildcard would let a future
    file approve itself. The file maps each path to shipped class names; a class that is not shipped or whose rule
    cannot be evaluated raises :class:`CatalogError` (fail closed) when ``strict`` (the head catalog: a bad one must
    not reach main); with ``strict`` off (the merge-base catalog) the refused class is dropped, so it grants nothing, and
    a WARNING names it - otherwise a bad entry already on main could never be repaired. ``legacy``: the pre-S1b JSON
    list of paths, each allowed exactly ``LEGACY_LABELS``."""
    if text is None:
        return None, None
    if not text.strip():
        return Catalog(), None
    vocab = vocab if vocab is not None else load_vocabulary()
    where = LEGACY_CATALOG_PATH if legacy else CATALOG_PATH
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    files = data if legacy else (data.get("files") if isinstance(data, dict) and data.get("version") == 1 else None)
    if legacy and isinstance(files, list) and all(isinstance(entry, str) for entry in files):
        files = {entry: list(LEGACY_LABELS) for entry in files}  # the old catalog allowed exactly these two labels
    classes_ok = isinstance(files, dict) and all(
        isinstance(v, list) and v and all(isinstance(c, str) for c in v) for v in files.values())
    if not isinstance(files, dict) or not classes_ok or not all(_valid_entry(e) for e in files):
        return Catalog(), (f"{where} is malformed or holds an entry that is not an exact repo-relative "
                           "test-file path with a list of class names (no wildcard, '..', backslash or absolute "
                           "path); treated as empty")
    allowed: dict[str, frozenset[str]] = {}
    refused = [f"{entry}: {refusal(c, vocab)}" for entry, classes in files.items() for c in classes if refusal(c, vocab)]
    if refused and strict and not legacy:
        raise CatalogError(f"{where} names a class the shipped vocabulary refuses - " + "; ".join(refused))
    for entry, classes in files.items():
        allowed[entry] = frozenset(c for c in classes if not refusal(c, vocab))
    note = f"{where} names a class the shipped vocabulary refuses, so it grants nothing - " + "; ".join(refused)
    return Catalog(allowed), (note if refused and not legacy else None)
