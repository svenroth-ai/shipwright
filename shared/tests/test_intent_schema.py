"""intent.md format (campaign intent-pyramid U0): the schema validates a sample file and rejects a malformed one.

The files are read by the shipped parser, ``lib/intent_parser.py`` (U1b), which must produce this same shape.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest

pytestmark = pytest.mark.covers("FR-01.16")  # the format of the human-owned intent file; no AC is claimed

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "lib"))
import intent_parser  # noqa: E402

SCHEMA = json.loads((ROOT / "shared" / "schemas" / "intent.schema.json").read_text(encoding="utf-8"))
FIXTURES = ROOT / "shared" / "tests" / "fixtures" / "intent"
_parse = intent_parser.parse_intent
_ELEMENT = intent_parser.ELEMENT_RE


def _sample() -> dict:
    return _parse((FIXTURES / "sample_intent.md").read_text(encoding="utf-8"))


def test_sample_validates() -> None:
    jsonschema.validate(_sample(), SCHEMA)


def test_malformed_file_is_rejected() -> None:
    doc = _parse((FIXTURES / "malformed_intent.md").read_text(encoding="utf-8"))
    errors = list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(doc))
    by_rule = {(tuple(e.absolute_path), e.validator) for e in errors}
    cap = ("capabilities", 0)
    assert (cap + ("status",), "enum") in by_rule, by_rule      # bad status
    assert (cap + ("id",), "pattern") in by_rule, by_rule       # bad id
    assert (cap + ("text",), "not") in by_rule, by_rule         # FR id in human text
    assert (cap, "required") in by_rule, by_rule                # no capability name


def test_no_upper_limits() -> None:
    doc = _sample()
    doc["capabilities"] = [{"id": f"CAP-{n:02d}", "name": "n", "status": "assumption", "text": "x" * 5000} for n in range(1, 60)]
    jsonschema.validate(doc, SCHEMA)


@pytest.mark.parametrize("name,ok", [("Collection: recipes", False), ("FR-01.02", False), ("Pantry search", True)])
def test_capability_name_rules(name: str, ok: bool) -> None:
    doc = _sample()
    doc["capabilities"][0]["name"] = name
    assert jsonschema.Draft202012Validator(SCHEMA).is_valid(doc) is ok


def test_fr_like_words_that_are_not_catalog_ids_are_allowed() -> None:
    doc = _sample()
    doc["capabilities"][0]["text"] = "Design FR4 circuit boards for hobbyists."
    jsonschema.validate(doc, SCHEMA)
    doc["capabilities"][0]["text"] = "Design boards (see FR-01.02)."
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(doc)


@pytest.mark.parametrize("old,new", [
    ("- NG-01: Not a meal-delivery or grocery-ordering service. [confirmed]", "- NG-01 [confirmed]: Not a meal-delivery or grocery-ordering service."),
    ("- CAP-01 Collection: Keep recipes in a personal collection. [confirmed]", "- CAP-01 [confirmed] Collection: Keep recipes in a personal collection."),
])
def test_the_old_status_before_the_text_form_is_rejected(old: str, new: str) -> None:
    text = (FIXTURES / "sample_intent.md").read_text(encoding="utf-8")
    assert old in text
    with pytest.raises(ValueError):
        _parse(text.replace(old, new))


def test_a_status_inside_the_capability_name_is_rejected() -> None:
    doc = _sample()
    doc["capabilities"][0]["name"] = "[confirmed] Collection"
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(doc)


def test_an_unparseable_element_line_is_an_error_not_dropped() -> None:
    bad = (FIXTURES / "sample_intent.md").read_text(encoding="utf-8").replace("- NG-01: Not a meal-delivery or grocery-ordering service. [confirmed]", "- NG-01: Not a meal-delivery service. confirmed")
    with pytest.raises(ValueError):
        _parse(bad)


@pytest.mark.parametrize("text", ["x\n", "\tx", "x\ty\n", "a\nb", "links CAP-02 here", "see SCN-01", "FR-03.10 holds"])
def test_text_must_be_one_trimmed_line_without_ids(text: str) -> None:
    doc = _sample()
    doc["scenarios"][0]["text"] = text
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(doc)


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(intent=[]),                      # the intent text is required
    lambda d: d["scenarios"][0].update(text=" padded "),  # untrimmed text
    lambda d: d["scenarios"][0].update(id="CAP-01"),      # id of the wrong kind
    lambda d: d["non_goals"][0].update(extra=1),          # unknown key
    lambda d: d.update(intent_version=2),
    lambda d: d["capabilities"][0].pop("name"),            # a capability needs its short name
])
def test_structural_violations_are_rejected(mutate) -> None:
    doc = _sample()
    mutate(doc)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)


@pytest.mark.parametrize("kind,section", [("INT", "intent"), ("NG", "non_goals"), ("CAP", "capabilities"), ("SCN", "scenarios")])
def test_an_id_with_a_trailing_newline_is_rejected(kind: str, section: str) -> None:
    doc = _sample()
    doc[section][0]["id"] = f"{kind}-01\n"
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(doc)


def test_a_status_token_inside_the_text_is_rejected() -> None:
    line = "- NG-01: [confirmed] Not a delivery service [assumption]"
    m = _ELEMENT.match(line)
    doc = _sample()
    doc["non_goals"][0] = {"id": m[1], "text": m[3], "status": m[4]}
    assert m[3] == "[confirmed] Not a delivery service" and m[4] == "assumption"
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(doc)


def test_a_bad_status_parses_and_is_flagged_by_the_schema_but_brackets_in_the_text_are_refused() -> None:
    head = "---\nintent_version: 1\nproduct: P\n---\n\n## Intent\n\n"
    doc = _parse(head + "- INT-01: Cooks keep recipes. [maybe]\n")
    assert doc["intent"][0]["status"] == "maybe"
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(doc)
    for text in ("Cooks [keep](x) recipes.", "Cooks keep ] recipes."):
        with pytest.raises(ValueError, match="markup can use it"):
            _parse(head + f"- INT-01: {text} [confirmed]\n")
