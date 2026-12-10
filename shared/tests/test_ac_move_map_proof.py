"""The strict move-proof reader distinguishes comments from literal Markdown."""

import pytest

from lib.ac_move_map import parse_move_map, render_section
from shared.tests.test_tag_binding_criterion_moves import _check, _DEST, _ID, _SOURCE, _SPEC, _spec, _TEST, _test, _TEXT
from shared.tests.test_tag_binding_gate_integration import RUN, _repo
from tools.verifiers import tag_binding_gate as gate

_MOVES = {"FR-02.01/AC01": "FR-02.02/AC01"}


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("prose", [
    "Use `<!--` to open a comment.",
    "Use `` `<!--` `` to show the literal Markdown.",
    r"An escaped \<!-- stays visible.",
    "An HTML comment <!-- containing `code` --> ends on this line.",
])
def test_visible_table_counts_after_comment_syntax_in_prose(prose):
    assert parse_move_map(f"{prose}\n\n{render_section(_MOVES)}", strict=True) == _MOVES


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("prose", [
    "An unmatched backtick ` does not quote this opener <!--",
    "Quoted `<!--` first, then an actual comment <!--",
    "An earlier comment <!-- `code` --> and a second <!--",
])
def test_a_real_open_comment_still_hides_a_table(prose):
    assert parse_move_map(f"{prose}\n\n{render_section(_MOVES)}-->\n", strict=True) == {}


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("opening,closing", [("```markdown", "```"), ("<!--", "-->"), ("<pre>", "</pre>")])
@pytest.mark.parametrize("rewritten", [False, True])
def test_only_the_active_criterion_body_can_prove_a_move(tmp_path, opening, closing, rewritten):
    example = (f"{opening}\n### {_DEST} Example\n\n- (E) [AC01] {_TEXT}\n"
               f"\n### Example boundary\n{closing}\n\n")
    after = _spec(rows=_MOVES, text=_TEXT.replace("shown", "hidden") if rewritten else _TEXT)
    after = after.replace(f"### {_DEST}", example + f"### {_DEST}", 1)
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == ([f"{_ID}::{_SOURCE}"] if rewritten else []), result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("prefix", ["", "| "])
def test_a_multiline_code_literal_does_not_hide_a_valid_table(tmp_path, prefix):
    intro = f"Use `this marker\n{prefix}literally <!--` here.\n\n"
    after = _spec(rows=_MOVES).replace("## Functional Requirements", intro + "## Functional Requirements", 1)
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == [], result.detail
    assert result.ok or result.severity == "warning", result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_a_preformatted_example_is_not_a_move_record(tmp_path):
    after = _spec() + f"\n<pre>\n{render_section(_MOVES)}</pre>\n"
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_a_commented_source_criterion_is_not_still_active(tmp_path):
    commented = f"<!--\n### {_SOURCE} Example\n\n- (E) [AC01] {_TEXT}\n-->\n\n"
    after = _spec(rows=_MOVES).replace(f"### {_DEST}", commented + f"### {_DEST}", 1)
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == [], result.detail
    assert result.ok or result.severity == "warning", result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("indent", ["    ", "\t"])
@pytest.mark.parametrize("moves", [False, True])
def test_an_indented_literal_hides_neither_active_criterion_nor_move(tmp_path, indent, moves):
    example = f"# Spec\n\n{indent}<!--\n\n"
    after = _spec(rows=_MOVES) if moves else _spec(before=True)
    after = after.replace("# Spec\n\n", example, 1)
    new_tags = tuple(_MOVES.values()) if moves else (_SOURCE,)
    result = _check(tmp_path, (_SOURCE + "/AC01", _SOURCE), (*new_tags, _SOURCE) if moves else new_tags,
                    changed_spec=after)
    assert result.data["lost_links"] == ([] if moves else [f"{_ID}::{_SOURCE}/AC01"]), result.detail
    assert (result.ok or result.severity == "warning") == moves, result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_nested_criterion_in_an_unchanged_spec_still_requires_its_test_binding(tmp_path):
    spec = _spec(before=True).replace("- (E) [AC01]", "- Nested group\n\n    - (E) [AC01]", 1)
    root, head = _repo(tmp_path, {_SPEC: spec, _TEST: _test(_SOURCE, _SOURCE + "/AC01")},
                       {_SPEC: spec, _TEST: _test(_SOURCE)})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}/AC01"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_thematic_break_before_indented_literal_does_not_hide_a_move(tmp_path):
    after = _spec(rows=_MOVES).replace("# Spec\n\n", "# Spec\n\n---\n    <!--\n\n", 1)
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == [], result.detail
    assert result.ok or result.severity == "warning", result.detail
