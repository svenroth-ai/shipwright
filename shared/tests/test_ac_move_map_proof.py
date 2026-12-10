"""The strict move-proof reader distinguishes comments from literal Markdown."""

import pytest

from lib.ac_move_map import parse_move_map, render_section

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
