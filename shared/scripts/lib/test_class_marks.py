"""Declared "proves no requirement" classes of a test: the shipped vocabulary, the rules, the marker grammar.

One place decides what a class marker may say, for every language the collector reads. :class:`ClassMarks` is what
a marker SAYS; nothing but the reader ``tools/verifiers/_tag_binding_infra.class_marks`` builds it. What is HONOURED
(shipped class, catalog at the merge-base, rule holds, no requirement tag) is decided by ONE rule,
``tools/verifiers/_tag_binding_infra_pass.classify``: the F11 gate runs it over the tests of the changed files, and
``_tag_binding_class_set.class_set`` (the ratchet and the traceability output) runs the SAME function over every test
of a marker-bearing file. All read ITS result - never a raw :class:`ClassMarks`, which would class a test the gate
refuses. Neither the gate nor the report parses a marker on its own.

**Vocabulary.** ``shared/config/test_classes.json`` ships with the plugin and is read from the installed
plugin root (the path is derived from this file's location), NEVER from the project under test. A missing,
unreadable or malformed vocabulary raises :class:`VocabularyError` - a hard failure, never an empty vocabulary
(an empty one would silently refuse - or worse, wave through - every declaration). A class is *declarable*
only while its rule (``RULES``) has an implementation for every language in ``LANGUAGES``; a class whose rule
cannot be evaluated is refused (fail closed). A repo catalog can only name shipped classes and cannot redefine
a rule: the rule lives in code, keyed by the rule name the vocabulary carries.

**Marker grammar** (what a declaration looks like; ``docs/hooks-and-pipeline.md`` repeats it for operators):

* Python - ``pytest.mark.covers_none("<class>")``, written exactly so, one string literal and nothing else;
  as a decorator of the test function or of its class, or in a ``pytestmark`` of the module or of a class.
  A ``pytestmark`` that is not a literal list/tuple/mark, a ``from m import covers_none`` alias, an extra
  argument or keyword is INVALID.
* TypeScript (``.ts .tsx .mts .cts``) and JavaScript (``.js .jsx .mjs .cjs``) - a line comment
  ``// @covers-none <class>`` with ONE class name (``[a-z][a-z0-9-]*``) and nothing after it. It attaches to
  ONE ``test(``/``it(`` declaration: on the line directly above it, or on the declaration's own line. It is
  never inherited by the tests of a ``describe``, and never covers a test added later. A block-comment form
  (``/* @covers-none x */``), a second marker for the same declaration, a missing or extra word, or a marker
  that sits next to no declaration is INVALID (the last one classes nothing and is warned about).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable, NamedTuple

__all__ = [
    "LANGUAGES", "RULES", "TS_MARKER_RE", "VOCAB_PATH", "ClassMarks", "VocabularyError", "evaluable",
    "language_of", "load_vocabulary", "parse_ts_marker", "refusal", "rule_failure",
]

LANGUAGES = ("python", "typescript", "javascript")
_EXT = {".py": "python", ".ts": "typescript", ".tsx": "typescript", ".mts": "typescript", ".cts": "typescript",
        ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript"}
VOCAB_PATH = Path(__file__).resolve().parents[2] / "config" / "test_classes.json"
#: ``// @covers-none <rest of the line>``; ``\b`` keeps ``@covers-nonesuch`` out, a ``-x`` tail is read and refused.
TS_MARKER_RE = re.compile(r"//\s*@covers-none\b(?P<rest>[^\n]*)")
_BLOCK_MARKER_RE = re.compile(r"(?:/\*+|^\s*\*)\s*@covers-none\b")
_CLASS_NAME_RE = re.compile(r"[a-z][a-z0-9-]*")


class VocabularyError(Exception):
    """The shipped vocabulary cannot be read: the gate must fail, never continue with an empty one."""


class ClassMarks(NamedTuple):
    """What one declaration says about its class, for ANY language: ``labels`` the class names written in a
    well-formed marker, ``bad`` why a marker it carries cannot be read, ``has_covers`` any requirement tag in
    reach (a contradiction), ``declared`` whether it carries any class marker at all, ``direct`` whether the
    marker sits on the test itself rather than only in a module/class-wide mark, ``language`` its language."""
    labels: frozenset[str]
    bad: tuple[str, ...]
    has_covers: bool
    declared: bool
    direct: bool = False
    language: str = "python"


def language_of(path: str) -> str | None:
    """``python`` / ``typescript`` / ``javascript`` by file suffix, ``None`` for a file no marker is read in."""
    return _EXT.get(Path(path.replace("\\", "/")).suffix.lower())


def parse_ts_marker(rest: str, block: bool = False) -> tuple[str | None, str | None]:
    """``(class name, None)`` for a well-formed ``// @covers-none <class>`` tail, else ``(None, why)``."""
    if block:
        return None, "the block-comment form is not supported - write `// @covers-none <class>`"
    word = rest.strip()
    if not _CLASS_NAME_RE.fullmatch(word):
        return None, "a marker takes exactly one class name: `// @covers-none <class>`"
    return word, None


def marker_is_block(line: str) -> bool:
    return bool(_BLOCK_MARKER_RE.search(line)) and not TS_MARKER_RE.search(line)


def _no_requirement_link(info: ClassMarks) -> str | None:
    if info.has_covers:
        return ("carries a requirement tag as well as a class marker - a test proves a requirement or none, "
                "not both")
    return None


#: rule name -> language -> check. A rule is evaluable only when EVERY language has one.
RULES: dict[str, dict[str, Callable[[ClassMarks], str | None]]] = {
    "no-requirement-link": {lang: _no_requirement_link for lang in LANGUAGES},
}


def load_vocabulary(path: Path | str | None = None) -> dict[str, str]:
    """Class name -> rule name, from the plugin root's ``test_classes.json`` (``path`` is for tests only)."""
    target = Path(path) if path is not None else VOCAB_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise VocabularyError(f"the shipped class vocabulary {target} cannot be read ({type(exc).__name__}: {exc}); "
                              "reinstall the shipwright plugin - the project cannot supply it") from exc
    if not isinstance(data, dict) or data.get("version") != 1:
        raise VocabularyError(f"the shipped class vocabulary {target} is not a version 1 file")
    classes = data.get("classes")
    if not isinstance(classes, dict) or not classes:
        raise VocabularyError(f"the shipped class vocabulary {target} defines no class")
    out: dict[str, str] = {}
    for name, node in classes.items():
        rule = node.get("rule") if isinstance(node, dict) else None
        if not _CLASS_NAME_RE.fullmatch(str(name)) or not isinstance(rule, str) or not rule:
            raise VocabularyError(f"the shipped class vocabulary {target}: class {name!r} has no valid name and rule")
        out[str(name)] = rule
    return out


def evaluable(label: str, vocab: dict[str, str]) -> bool:
    """Is ``label`` shipped AND is its rule implemented for every supported language?"""
    rule = RULES.get(vocab.get(label, ""))
    return bool(rule) and all(lang in rule for lang in LANGUAGES)


def refusal(label: str, vocab: dict[str, str]) -> str | None:
    """Why ``label`` cannot be declared (unknown class, or a rule that cannot be evaluated), ``None`` if it can."""
    if label not in vocab:
        return f"class {label!r} is not a shipped class ({', '.join(sorted(vocab))})"
    if not evaluable(label, vocab):
        return (f"class {label!r} is refused: its rule {vocab[label]!r} cannot be evaluated for "
                f"{', '.join(LANGUAGES)}")
    return None


def rule_failure(label: str, vocab: dict[str, str], info: ClassMarks) -> str | None:
    """The class's rule applied to one declaration, in the declaration's own language; ``None`` = holds."""
    return RULES[vocab[label]][info.language](info)
