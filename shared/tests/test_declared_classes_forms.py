"""Declared classes (S1b), second part: declaration forms, catalog path normalisation, scan edge cases.

Shares the helpers of ``test_declared_classes.py``; split out for file size.
"""

from __future__ import annotations

import json

import pytest

from lib import test_class_marks as marks

from tools.verifiers._tag_binding_infra import class_marks
from tools.verifiers._tag_binding_infra_pass import CATALOG_PATH, LEGACY_CATALOG_PATH, parse_catalog, select_catalog_text

from shared.tests._tag_binding_infra_fixtures import _manifest, _run
from shared.tests.test_declared_classes import BODY, EXTS, TITLE, _ts

pytestmark = pytest.mark.covers("FR-01.11/AC55")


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


def test_an_unknown_class_in_an_uncatalogued_file_fails_instead_of_only_warning():
    path = "e2e/flow.spec.ts"
    head = "// @covers-none browser\n" + BODY
    base = {path: "test('old', () => {});\n"}
    v = _run(_manifest([f"{path}::old"]), _manifest([f"{path}::old", f"{path}::{TITLE}"]), base,
             {path: base[path] + head}, frozenset())
    assert [k for k, _t, _w in v.findings] == ["bad-infra-class"] and "not a shipped class" in v.findings[0][2]


def test_a_marker_on_a_line_that_starts_several_tests_attaches_to_none_of_them():
    head = "test('a', async () => {}); test('flow works', async () => {}); // @covers-none tooling\n"
    v, tid = _ts("ts", head)
    assert v.infra == set() and [k for k, _t, _w in v.findings] == ["bad-infra-class"]


@pytest.mark.parametrize("prefix", ["const s = `foo // @covers-none tooling\n`;\n",
                                    "// see /* here\n// @covers-none tooling\n"])
def test_comment_and_template_openers_do_not_confuse_the_marker_scan(prefix):
    v, tid = _ts("ts", prefix + BODY)
    if prefix.startswith("//"):
        assert v.findings == [] and v.infra == {tid}  # a `/*` inside a line comment opens no block
    else:
        assert v.infra == set() and [k for k, _t, _w in v.findings] == ["untagged-added"]
