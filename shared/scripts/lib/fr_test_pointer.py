"""The ``(T)`` test-pointer criterion, and when a rewrite of it is only a correction.

A requirement criterion can point at the test that covers it::

    - (T) the reset mail carries a signed link — `tests/test_reset.py::test_mail_link`

That is the **``(T)`` grammar**: a bullet opening with the marker ``(T)`` (after an
optional checkbox) and carrying exactly ONE backticked ``path::name`` token. A bullet
with no token, or with two, is not a pointer line.

The I7 criterion-shape check (``fr_criterion_shape``) treats every changed criterion
text as new and asks for ``Given ... when ... then ...``. A pointer line has no such
shape, so correcting one whose test moved was blocked. This module answers the one
narrow question that lifts the block:

    Is this new pointer line the base pointer line with ONLY its token replaced, and
    does the new token name a test that exists at the head?

Both must hold: the text equal after masking the token, and the token resolving.
Anything else stays under the shape rule. Only the criterion's FORMAT is excepted —
whether the named test really covers the requirement is the binding gate's question,
not this one (a token naming an existing but unrelated test passes here). Filler
detection is out of scope: a rewrite that keeps the wording and swaps the token is
all this recognises.

Only a bare test name is supported: `path::Class::method` and parametrised ids
(`name[a-b]`) name no declared test and so are reported as an unresolved pointer.
A Python token resolves only to a MODULE-LEVEL ``test*`` function (a class method or
a nested helper of that name does not count); TS/JS resolves to an ``it``/``test``
title. A file under a directory the collector prunes (``node_modules``, ``build``,
``dist``, ``.venv``, ...) never resolves.

Accepted limits, by design:

* Resolution is name-in-blob: the named function must be declared in the file at the
  head, nothing more (no collection, no run).
* Data fixtures: the collector's ``traceability.exclude_dirs`` (e.g. ``fixtures``) is
  project configuration read inside the compliance plugin; importing it here would be
  a cross-plugin import, so a test-shaped file under such a directory still resolves.
* The token grammar takes ANY single backticked ``x::y`` span as the token, so a code
  span like ``std::fs::read`` inside a pointer line is a token and can be replaced.
* A file-only pointer without ``::name`` (as in real consumer specs) is not a token:
  it is not covered by this exception and still needs Given/When/Then.

Pure: no I/O. The caller supplies ``test_exists(path, name)``.
"""

from __future__ import annotations

import re
from typing import Callable

from lib import fr_criteria
from lib import backfill_scan
from lib._ac_markers import strip_leading_ac_marker as _strip_ac_marker

#: A bullet opening ``(T)`` — after the bullet glyph and an optional checkbox. Swapped
#: for a sentinel word so ``criteria_texts`` (which strips ANY ``(x)`` marker) keeps it.
_T_LINE_RE = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s*)?)\(T\)(?=\s)")
_SENTINEL = "\x00T\x00"

#: One backticked ``path::name`` token. The path has no whitespace/colon; the name may
#: hold spaces (a TS/JS test title).
TOKEN_RE = re.compile(r"`(?P<path>[^`\s:]+)::(?P<name>[^`]+?)`")
_MASK = "\x00TOKEN\x00"

TestExists = Callable[[str, str], bool]


def pointer_criteria(content: str, fr_id: str) -> set[str]:
    """Every ``(T)`` criterion of ``fr_id`` in ``content`` — the text AFTER the
    marker, in the same normalised form ``fr_criteria.criteria_for`` yields for the
    non-pointer part of a criterion (marker stripped)."""
    target = fr_criteria.normalise_fr_id(fr_id)
    out: set[str] = set()
    for anchored_id, block in fr_criteria.iter_anchored_blocks(content or ""):
        if anchored_id != target:
            continue
        marked = [_T_LINE_RE.sub(lambda m: m.group(1) + _SENTINEL, ln, count=1) for ln in block]
        for text in fr_criteria.block_criteria(marked, strict=False):
            if text.startswith(_SENTINEL):
                # `[ACnn]` is minted AFTER the `(T)` marker, so strip it here too.
                out.add(_strip_ac_marker(text[len(_SENTINEL):].strip()).strip())
    return out


def split_token(text: str) -> tuple[str, str, str] | None:
    """``(masked_text, path, name)`` when ``text`` carries exactly one token, else
    ``None``. ``masked_text`` has the token replaced by a fixed mask."""
    found = list(TOKEN_RE.finditer(text))
    if len(found) != 1:
        return None
    m = found[0]
    return text[:m.start()] + _MASK + text[m.end():], m.group("path"), m.group("name")


def _safe_path(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    return (
        not path.startswith(("/", "\\")) and ":" not in path
        and all(p not in ("", ".", "..") for p in parts)
    )


def _is_test_file(path: str) -> bool:
    """The collector's eligibility rule: a test-shaped file name outside the pruned
    directories (the same set ``backfill_scan.iter_test_files`` skips)."""
    *dirs, base = path.replace("\\", "/").split("/")
    if any(d in backfill_scan._PRUNE_DIRS for d in dirs):
        return False
    low = base.lower()
    return (
        low.startswith("test_") or low.endswith("_test.py") or ".test." in low or ".spec." in low
    )


def test_names_in(path: str, source: str) -> list[str]:
    """Every test name declared in one eligible test file, from the ONE extraction
    the backfill scan uses (pytest ``test*`` functions; the ``it``/``test`` title for
    TS/JS) — so a pointer resolves as a tag would, with no second copy. Python names
    are kept only at module level (indent 0): a method or nested helper is no
    bare-token target."""
    if not _is_test_file(path):
        return []
    py = path.lower().endswith(backfill_scan._PY_SUFFIXES)
    try:
        return [
            name for name, _line, indent in backfill_scan._enumerate(path, source)
            if not py or indent == 0
        ]
    except (ValueError, RecursionError, MemoryError):
        return []  # un-parseable source (NUL byte, absurd nesting): no tests, fail closed


def classify_correction(
    new_text: str, base_candidates: list[str], head_pointers: set[str],
    test_exists: TestExists | None,
) -> str | None:
    """How ``new_text`` (a new criterion) relates to a pointer correction.

    ``base_candidates`` are the base pointer lines that no longer exist at head, and
    this call CONSUMES the one it matches: each lost base line explains at most one new
    line, so a net addition that happens to share wording with a replaced line is not
    waved through. Equality is exact after masking the one token: any other byte
    difference (wording, whitespace the reader keeps) is a wording change.

    * ``None`` — not a correction: stays under the shape rule.
    * ``"ok"`` — only the token changed vs a lost base pointer line, and it resolves.
    * ``"unresolved"`` — only the token changed, but it names no test at the head.
    """
    if test_exists is None or new_text not in head_pointers:
        return None
    new = split_token(new_text)
    if new is None:
        return None
    masked, path, name = new
    for base_text in base_candidates:
        base = split_token(base_text)
        if base is not None and base[0] == masked:
            base_candidates.remove(base_text)
            # An unsafe path (traversal, absolute) is a token change that never resolves.
            return "ok" if _safe_path(path) and test_exists(path, name) else "unresolved"
    return None


__all__ = ["TOKEN_RE", "classify_correction", "pointer_criteria", "split_token", "test_names_in"]
