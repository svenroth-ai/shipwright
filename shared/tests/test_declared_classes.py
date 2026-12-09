"""Declared "proves no requirement" classes (S1b): vocabulary, rules, marker grammar in three languages.

Hand-built manifests over :func:`evaluate`; the real-git end-to-end cases live in ``test_declared_classes_gate.py``.
Each case is red before S1b (new machinery: no vocabulary, no TS/JS marker, no catalog mapping) and green after.
"""

from __future__ import annotations

import json

import pytest

from lib import test_class_marks as marks
from tools.verifiers._tag_binding_infra import ClassMarks, class_marks
from tools.verifiers._tag_binding_infra_pass import (
    CATALOG_PATH, LEGACY_CATALOG_PATH, CatalogError, parse_catalog, select_catalog_text)
from tools.verifiers._tag_binding_ts import unattached_markers

from shared.tests._tag_binding_infra_fixtures import _manifest, _run

pytestmark = pytest.mark.covers("FR-01.11/AC55")

EXTS = ["ts", "tsx", "js", "jsx", "mjs"]
LANG = {"ts": "typescript", "tsx": "typescript", "js": "javascript", "jsx": "javascript", "mjs": "javascript"}
TITLE = "flow works"
BODY = "test('flow works', async () => {\n  expect(1).toBe(1);\n});\n"


def _ts(ext: str, head: str, catalog=None, base_text: str = "", classes=("tooling",)):
    """An added TS/JS test judged by evaluate; ``catalog`` defaults to naming the file."""
    path = f"e2e/flow.spec.{ext}"
    tid = f"{path}::{TITLE}"
    allowed = parse_catalog(json.dumps({"version": 1, "files": {path: list(classes)}}))[0]
    v = _run(_manifest(), _manifest([tid]), {}, {path: head}, allowed if catalog is None else catalog)
    return v, tid


# --- the shipped vocabulary -------------------------------------------------------------------------------

def test_the_shipped_vocabulary_holds_exactly_tooling_and_infra_and_every_rule_is_evaluable():
    vocab = marks.load_vocabulary()
    assert set(vocab) == {"tooling", "infra"}
    assert all(marks.evaluable(c, vocab) for c in vocab)
    assert all(set(marks.RULES[rule]) == set(marks.LANGUAGES) for rule in vocab.values())


@pytest.mark.parametrize("label", ["browser", "module", "e2e", "Tooling"])
def test_browser_and_module_are_not_declarable_classes(label):
    assert marks.refusal(label, marks.load_vocabulary()) is not None


def test_the_vocabulary_is_read_from_the_plugin_root_not_the_project():
    assert marks.VOCAB_PATH.parts[-2:] == ("config", "test_classes.json")
    assert marks.VOCAB_PATH.is_file()
    assert (marks.VOCAB_PATH.parents[1] / "scripts" / "lib" / "test_class_marks.py").is_file()


@pytest.mark.parametrize("content", [None, "", "not json", "[]", json.dumps({"version": 1, "classes": {}}),
                                     json.dumps({"version": 2, "classes": {"x": {"rule": "r"}}}),
                                     json.dumps({"version": 1, "classes": {"x": {}}})])
def test_a_missing_or_malformed_vocabulary_is_a_hard_failure_never_an_empty_one(tmp_path, content):
    target = tmp_path / "test_classes.json"
    if content is not None:
        target.write_text(content, encoding="utf-8")
    with pytest.raises(marks.VocabularyError):
        marks.load_vocabulary(target)


def test_a_class_whose_rule_cannot_be_evaluated_is_refused():
    vocab = {"tooling": "no-requirement-link", "weird": "no-such-rule"}
    assert marks.evaluable("tooling", vocab) and not marks.evaluable("weird", vocab)
    assert "cannot be evaluated" in marks.refusal("weird", vocab)
    partial = {"half": "half-rule"}
    marks.RULES["half-rule"] = {"python": lambda info: None}
    try:
        assert not marks.evaluable("half", partial)  # a rule missing for TS/JS is not evaluable either
    finally:
        del marks.RULES["half-rule"]


def test_an_unevaluable_class_in_a_marker_fails_the_check():
    vocab = {"tooling": "no-requirement-link", "weird": "no-such-rule"}
    path = "shared/tests/test_harness.py"
    head = '@pytest.mark.covers_none("weird")\ndef test_probe():\n    assert True\n'
    from tools.verifiers import _tag_binding_infra_pass as p
    res = p.classify([f"{path}::test_probe"], lambda pt, side: head if side == "head" else "",
                     lambda t, side: ("d",) if side == "head" else (), frozenset({path}), {}, {},
                     {f"{path}::test_probe"}, {path}, lambda t: True, vocab)
    assert res.bad and "cannot be evaluated" in res.bad[0][1] and not res.classed


def test_an_unknown_class_name_in_a_marker_fails_the_check():
    path = "shared/tests/test_harness.py"
    src = '@pytest.mark.covers_none("browser")\ndef test_probe():\n    assert True\n'
    old = "def test_old():\n    assert 1 + 1 == 2\n"
    v = _run(_manifest([f"{path}::test_old"]), _manifest([f"{path}::test_old", f"{path}::test_probe"]),
             {path: old}, {path: old + "\n\n" + src}, frozenset({path}))
    assert [k for k, _t, _w in v.findings] == ["bad-infra-class"] and "not a shipped class" in v.findings[0][2]


# --- the repo catalog ---------------------------------------------------------------------------------------

def test_a_catalog_can_only_name_shipped_classes():
    text = json.dumps({"version": 1, "files": {"e2e/a.spec.ts": ["browser"]}})
    with pytest.raises(CatalogError, match="not a shipped class"):
        parse_catalog(text)


def test_a_catalog_class_with_an_unevaluable_rule_is_refused():
    text = json.dumps({"version": 1, "files": {"e2e/a.spec.ts": ["weird"]}})
    with pytest.raises(CatalogError, match="cannot be evaluated"):
        parse_catalog(text, {"weird": "no-such-rule"})


def test_a_catalog_cannot_redefine_a_rule():
    text = json.dumps({"version": 1, "files": {"e2e/a.spec.ts": ["tooling"]}, "rules": {"tooling": "anything"}})
    catalog, warning = parse_catalog(text)
    assert warning is None and catalog.allowed == {"e2e/a.spec.ts": frozenset({"tooling"})}
    assert marks.load_vocabulary()["tooling"] == "no-requirement-link"  # the shipped rule is untouched


@pytest.mark.parametrize("entry", ["e2e/*.spec.ts", "e2e/**", "src/app.ts", "e2e/../x.spec.ts", "/abs/a.spec.ts",
                                   "e2e/a.spec.ts/", "e2e/a.spec.[jt]s", "e2e/readme.md"])
def test_ts_catalog_entries_are_exact_paths_to_test_files_without_globs(entry):
    paths, warning = parse_catalog(json.dumps({"version": 1, "files": {entry: ["tooling"]}}))
    assert paths == frozenset() and warning


@pytest.mark.parametrize("entry", ["e2e/flow.spec.ts", "src/__tests__/a.ts", "web/a.test.mjs", "tests/x.spec.jsx"])
def test_exact_ts_js_test_file_paths_are_valid_entries(entry):
    paths, warning = parse_catalog(json.dumps({"version": 1, "files": {entry: ["tooling"]}}))
    assert warning is None and entry in paths


def test_the_catalog_text_selection_reads_the_legacy_path_only_in_the_migration_change():
    new = json.dumps({"version": 1, "files": {}})
    legacy = json.dumps(["tests/test_a.py"])

    def reader(files):
        return lambda path, side: files.get(path, "")

    only_legacy = reader({LEGACY_CATALOG_PATH: legacy})
    assert select_catalog_text(only_legacy, "base", migrating=True) == (legacy, True)
    assert select_catalog_text(only_legacy, "base") == ("", False)  # not the migration change: grants nothing
    both = reader({CATALOG_PATH: new, LEGACY_CATALOG_PATH: legacy})
    assert select_catalog_text(both, "base", migrating=True) == (new, False)  # the new path wins, legacy ignored
    assert select_catalog_text(reader({}), "base", migrating=True) == ("", True)  # no catalog at all counts as empty
    assert select_catalog_text(lambda p, s: None if p == CATALOG_PATH else "x", "base") == (None, False)
    catalog, warning = parse_catalog(legacy, legacy=True)
    assert warning is None and catalog == frozenset({"tests/test_a.py"})
    assert catalog.allowed["tests/test_a.py"] == frozenset({"tooling", "infra"})  # the old catalog allowed both labels


# --- the marker grammar, three languages ---------------------------------------------------------------------

@pytest.mark.parametrize("ext", EXTS)
@pytest.mark.parametrize("head", [
    "// @covers-none tooling\n" + BODY,
    BODY.replace("async () => {", "async () => { // @covers-none tooling", 1),
    "//@covers-none tooling\n" + BODY,
    "//   @covers-none   tooling   \n" + BODY,
])
def test_a_valid_ts_js_marker_classes_the_test(ext, head):
    v, tid = _ts(ext, head)
    assert v.findings == [] and v.infra == {tid}
    [info] = class_marks(head, f"e2e/flow.spec.{ext}", TITLE)
    assert isinstance(info, ClassMarks) and info.labels == {"tooling"} and info.language == LANG[ext]
    assert info.bad == () and info.declared and info.direct


@pytest.mark.parametrize("ext", EXTS)
@pytest.mark.parametrize("head", [
    "// @covers-none\n" + BODY,                                   # no class name
    "// @covers-none tooling infra\n" + BODY,                     # two words
    "// @covers-none Tooling\n" + BODY,                           # not the class-name shape
    "// @covers-none tooling.\n" + BODY,
    "/* @covers-none tooling */\n" + BODY,                        # block comment form
    "/**\n * @covers-none tooling\n */\n" + BODY,
    "// @covers-none tooling\n// @covers-none infra\n" + BODY,    # two markers
    "// @covers-none tooling\n" + BODY.replace("{\n", "{ // @covers-none infra\n", 1),
    "// @covers-none browser\n" + BODY,                           # unknown class
    "// @covers-none tooling\n\n" + BODY,                         # blank line: not directly above
    "// @covers-none-tooling\n" + BODY,
])
def test_an_invalid_ts_js_marker_classes_nothing(ext, head):
    v, tid = _ts(ext, head)
    assert v.infra == set() and tid not in v.infra
    assert [k for k, _t, _w in v.findings] in (["bad-infra-class"], ["untagged-added"])


@pytest.mark.parametrize("ext", EXTS)
def test_the_marker_attaches_to_one_declaration_and_is_not_inherited(ext):
    head = ("// @covers-none tooling\ntest.describe('suite', () => {\n  test('inner', async () => {});\n});\n")
    path = f"e2e/flow.spec.{ext}"
    v = _run(_manifest(), _manifest([f"{path}::inner"]), {}, {path: head}, frozenset({path}))
    assert [k for k, _t, _w in v.findings] == ["untagged-added"] and v.infra == set()
    assert any("next to no test declaration" in w for w in v.warnings)


@pytest.mark.parametrize("ext", EXTS)
def test_a_marker_covers_only_its_own_test_not_the_next_one(ext):
    head = BODY + "\n// @covers-none tooling\ntest('second', async () => {});\ntest('third', async () => {});\n"
    path = f"e2e/flow.spec.{ext}"
    ids = [f"{path}::{t}" for t in (TITLE, "second", "third")]
    v = _run(_manifest(), _manifest(ids), {}, {path: head}, frozenset({path}))
    assert v.infra == {f"{path}::second"}
    assert sorted(t for _k, t, _w in v.findings) == [f"{path}::{TITLE}", f"{path}::third"]


@pytest.mark.parametrize("ext", EXTS)
def test_a_ts_js_test_with_a_tag_and_a_class_together_is_a_contradiction(ext):
    head = "// @covers-none tooling\ntest('flow works', { tag: ['@FR-01.11'] }, async () => {});\n"
    path = f"e2e/flow.spec.{ext}"
    tid = f"{path}::{TITLE}"
    v = _run(_manifest(), _manifest(links=[tid]), {}, {path: head}, frozenset({path}))
    assert [k for k, _t, _w in v.findings] == ["bad-infra-class"] and v.infra == set()
    assert "requirement" in v.findings[0][2]


def test_unattached_markers_are_found_with_their_line_numbers():
    text = "// @covers-none tooling\n\nconst x = 1;\n// @covers-none tooling\ntest('a', () => {});\n"
    assert unattached_markers(text) == [1]


@pytest.mark.parametrize("src,labels,bad", [
    ('@pytest.mark.covers_none("tooling")\ndef test_probe():\n    pass\n', {"tooling"}, False),
    ('pytestmark = pytest.mark.covers_none("infra")\ndef test_probe():\n    pass\n', {"infra"}, False),
    ('@pytest.mark.covers_none("tooling")\nclass TestA:\n    def test_probe(self):\n        pass\n', {"tooling"}, False),
    ('@pytest.mark.covers_none(label)\ndef test_probe():\n    pass\n', set(), True),
    ('@pytest.mark.covers_none("a", "b")\ndef test_probe():\n    pass\n', set(), True),
    ('@mark.covers_none("tooling")\ndef test_probe():\n    pass\n', set(), True),
    ('pytestmark = marks\n@pytest.mark.covers_none("tooling")\ndef test_probe():\n    pass\n', {"tooling"}, True),
])
def test_python_markers_through_the_shared_object(src, labels, bad):
    [info] = class_marks(src, "tests/test_x.py", "test_probe")
    assert info.labels == labels and bool(info.bad) is bad and info.language == "python"


def test_a_file_in_another_language_carries_no_marker():
    assert class_marks("// @covers-none tooling\n", "src/app.go", "x") is None
    assert marks.language_of("a/b.py") == "python" and marks.language_of("a/b.MJS") == "javascript"


@pytest.mark.parametrize("ext", EXTS)
@pytest.mark.parametrize("decl", ["test.only('flow works', async () => {});", "test.skip('flow works', async () => {});",
                                  "it('flow works', async () => {});", "it.only('flow works', () => {});",
                                  "test.each([1, 2])('flow works', async () => {});"])
def test_the_marker_attaches_to_every_declaration_form_the_collector_knows(ext, decl):
    v, tid = _ts(ext, "// @covers-none tooling\n" + decl + "\n")
    assert v.findings == [] and v.infra == {tid}


@pytest.mark.parametrize("entry", ["./e2e/flow.spec.ts", "e2e//flow.spec.ts", "e2e/./flow.spec.ts"])
def test_catalog_entries_are_exact_normalised_paths(entry):
    paths, warning = parse_catalog(json.dumps({"version": 1, "files": {entry: ["tooling"]}}))
    assert paths == frozenset() and warning


def test_a_legacy_entry_allows_exactly_the_two_old_labels_even_when_the_vocabulary_grows():
    vocab = {**marks.load_vocabulary(), "newclass": "no-requirement-link"}
    catalog, _ = parse_catalog(json.dumps(["tests/test_a.py"]), vocab, legacy=True)
    assert catalog.allowed["tests/test_a.py"] == frozenset({"tooling", "infra"})


def test_a_present_but_malformed_new_catalog_is_not_replaced_by_the_legacy_list():
    files = {CATALOG_PATH: "{broken", LEGACY_CATALOG_PATH: json.dumps(["tests/test_a.py"])}
    text, legacy = select_catalog_text(lambda p, s: files.get(p, ""), "base")
    assert (text, legacy) == ("{broken", False)
    assert parse_catalog(text, legacy=legacy)[0] == frozenset()


@pytest.mark.parametrize("line", ["test('flow works', async () => { const s = '// @covers-none tooling'; });",
                                  'test("flow works", async () => { const s = "// @covers-none tooling"; });'])
def test_text_inside_a_string_literal_is_no_marker(line):
    [info] = class_marks(line + "\n", "e2e/flow.spec.ts", "flow works")
    assert not info.declared and info.labels == frozenset()


def test_a_class_decorator_marker_is_direct_so_a_test_added_to_that_class_needs_no_own_marker():
    """Pinned on purpose (grammar: docs/hooks-and-pipeline.md): only a module/class ``pytestmark`` is not direct."""
    src = '@pytest.mark.covers_none("tooling")\nclass TestA:\n    def test_probe(self):\n        pass\n'
    [info] = class_marks(src, "tests/test_x.py", "test_probe")
    assert info.direct and info.labels == {"tooling"}
    src = 'class TestA:\n    pytestmark = pytest.mark.covers_none("tooling")\n    def test_probe(self):\n        pass\n'
    [info] = class_marks(src, "tests/test_x.py", "test_probe")
    assert not info.direct
