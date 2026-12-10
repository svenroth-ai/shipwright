"""The strict move-proof reader distinguishes comments from literal Markdown."""

import os
import subprocess
from pathlib import Path

import pytest

from lib._spec_markdown_proof import MoveProofError
from lib.ac_move_map import parse_move_map, render_section
from shared.tests.test_tag_binding_criterion_moves import (
    _check, _DEST, _ID, _OTHER, _SOURCE, _SPEC, _spec, _TEST, _test, _TEXT,
)
from shared.tests.test_tag_binding_gate_integration import RUN, _repo
from tools.verifiers import tag_binding_gate as gate

_MOVES = {"FR-02.01/AC01": "FR-02.02/AC01"}


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("prose", [
    "Use `<!--` to open a comment.",
    "Use `` `<!--` `` to show the literal Markdown.",
    r"An escaped \<!-- stays visible.",
    r"An escaped \<!-- and a code literal `<!--` stay visible.",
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
    with pytest.raises(ValueError, match="inline comment"):
        parse_move_map(f"{prose}\n\n{render_section(_MOVES)}-->\n", strict=True)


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


_MAP = render_section(_MOVES)
_ROWS = _MAP.split("\n\n", 1)[1]


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("text", [
    "```\n" + _MAP + "```\n",
    "\n".join("    " + line if line else "" for line in _MAP.splitlines()) + "\n",
    "<![CDATA[\n" + _MAP + "]]>\n",
    "<!--\n" + _MAP + "-->\n",
    "<pre>\n" + _MAP + "</pre>\n",
    "- Example\n\n" + "\n".join("  " + line for line in _MAP.splitlines()) + "\n",
    "\n".join("> " + line for line in _MAP.splitlines()) + "\n",
    "<details>\n" + _MAP + "</details>\n",
    "<div>\n\n" + _MAP,
    "## AC-Move-Map\n\nNote <!-- not a proof\n\n" + _ROWS,
    "```\n## AC-Move-Map\n```\n\n" + _ROWS,
], ids=["fence", "indented-code", "cdata", "comment", "pre", "list", "blockquote", "details",
        "open-div", "midline-comment", "fenced-heading"])
def test_ineligible_table_never_proves_a_move(text):
    try:
        proof = parse_move_map(text, strict=True)
    except ValueError:
        proof = {}
    assert proof == {}


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("text", [
    "## AC-Move-Map\n\nAn introductory paragraph.\n" + _ROWS,
    "---\ntitle: Example\n---\n\n" + _MAP,
    "---\n" + _MAP,
    "AC-Move-Map\n-----------\n\n" + _ROWS,
], ids=["after-paragraph", "front-matter", "after-rule", "setext-heading"])
def test_top_level_table_with_active_heading_proves_a_move(text):
    assert parse_move_map(text, strict=True) == _MOVES


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("prefix,message", [
    ("```markdown\n", "unclosed Markdown fence"),
    ("<!--\n", "unclosed HTML comment"),
    ("> " * 22 + "text\n\n", "exceeds 20 levels"),
])
def test_ambiguous_structure_is_a_finding(prefix, message):
    with pytest.raises(MoveProofError, match=message):
        parse_move_map(prefix + _MAP, strict=True)


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("shape", ["canonical", "without-header", "without-leading-pipe"])
def test_a_setext_map_claim_keeps_an_invalid_move_checkable(tmp_path, shape):
    after = _spec(rows=_MOVES, text=_TEXT.replace("shown", "hidden"))
    after = after.replace("## AC-Move-Map\n", "AC-Move-Map\n-----------\n")
    if shape == "without-header":
        after = after.replace("| Old id | New id |\n|---|---|\n", "")
    elif shape == "without-leading-pipe":
        after = after.replace(f"\n| `{_SOURCE}/AC01`", f"\n`{_SOURCE}/AC01`")
    result = _check(tmp_path, (_SOURCE, *_MOVES), (_SOURCE, *_MOVES.values()), changed_spec=after)
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}/AC01"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_a_setext_heading_bounds_the_destination_criterion_section(tmp_path):
    after = _spec(rows=_MOVES).replace(
        "## AC-Move-Map", "Separate section\n----------------\n\n- A note unrelated to the criteria.\n\n## AC-Move-Map",
    )
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == [] and (result.ok or result.severity == "warning"), result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_a_setext_heading_bounds_the_live_source_veto(tmp_path):
    after = _spec(rows=_MOVES).replace(
        f"### {_DEST}",
        f"Separate section\n----------------\n\n- (E) [AC01] Outside the source.\n\n### {_DEST}",
    )
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == [] and (result.ok or result.severity == "warning"), result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("marker", ["* (E) [AC01]", "* (E)\n  [AC01]"])
def test_indented_example_cannot_end_the_live_source_section(tmp_path, marker):
    after = _spec(rows=_MOVES).replace(
        f"- (E) [AC02] {_OTHER}",
        f"    **FR-02.99: Example**\n\n- (E) [AC02] {_OTHER}\n\nA note.\n\n{marker} {_TEXT}",
    )
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("context,anchor", [
    ("active", f"**{_SOURCE}: Account**"),
    ("active", f"**{_SOURCE}: Account _legacy_**"),
    ("active", f"##### {_SOURCE}: Account"),
    ("fence", f"**{_SOURCE}: Account**"),
    ("fence", f"##### {_SOURCE}: Account"),
    ("inline-code", f"**{_SOURCE}: Account**"),
    ("prose", f"**{_SOURCE}** and **another requirement**"),
])
def test_a_second_active_source_definition_vetoes_the_move(tmp_path, context, anchor):
    second = f"{anchor}\n\n- (E) [AC01] {_TEXT}\n"
    if context == "fence":
        second = f"```markdown\n{second}```\n"
    elif context == "inline-code":
        second = f"Example: `Start\n{anchor}\nEnd` and **note**.\n"
    after = _spec(rows=_MOVES) + "\n## Notes\n\n" + second
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert result.data["lost_links"] == ([f"{_ID}::{_SOURCE}"] if context == "active" else []), result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_destination_cannot_borrow_a_criterion_from_an_alternate_anchor(tmp_path):
    after = _spec(rows=_MOVES).replace(
        f"### {_DEST} — Balance\n\n", f"### {_DEST} — Balance\n\n**FR-02.03: Other requirement**\n\n",
    )
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_independent_requirement_loss_does_not_need_a_split_claim(tmp_path):
    sibling = _SOURCE + "/AC02"
    result = _check(tmp_path, (_SOURCE, sibling, *_MOVES), (sibling, *_MOVES.values()),
                    changed_spec=_spec(text=_TEXT.replace("shown", "hidden")))
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_refused_infrastructure_class_counts_the_claimed_criterion_in_loss_share(tmp_path):
    unchanged = "import pytest\n\n" + "\n".join(
        f'@pytest.mark.covers("{_SOURCE}")\ndef test_other{i}():\n    assert True\n' for i in range(8)
    )
    base = {_SPEC: _spec(before=True), _TEST: _test(*_MOVES), "tests/test_others.py": unchanged}
    classified = 'import pytest\n\n@pytest.mark.covers_none("infra")\ndef test_same():\n    assert 1\n'
    root, head = _repo(tmp_path, base, {_SPEC: _spec(rows=_MOVES), _TEST: classified})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail
    assert "bad-infra-class" in result.detail and "lost-link-share" in result.detail, result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_cdata_example_cannot_hide_the_lost_link(tmp_path):
    after = _spec() + "\n<![CDATA[\n" + _MAP + "]]>\n"
    result = _check(tmp_path, tuple(_MOVES), tuple(_MOVES.values()), changed_spec=after)
    assert not result.ok and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("via_delivery", [False, True], ids=["uv-verifier", "uv-delivery-child"])
def test_missing_parser_is_a_finding_through_both_uv_entry_points(tmp_path, via_delivery):
    root, sha = _repo(tmp_path, {_SPEC: _spec(before=True), _TEST: _test(*_MOVES)},
                      {_SPEC: _spec(rows=_MOVES), _TEST: _test(*_MOVES.values())})
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    entry = scripts / "tools" / "verify_iterate_finalization.py"
    args = ["--project-root", str(root), "--run-id", RUN, "--commit", sha]
    if via_delivery:
        # Use the delivery entry's exact environment and real reverify child;
        # do not enter the unrelated GitHub delivery loop.
        delivery = scripts / "tools" / "deliver_pr.py"
        metadata = delivery.read_text(encoding="utf-8").split("# ///\n", 1)[0] + "# ///\n"
        entry = tmp_path / "delivery_probe.py"
        entry.write_text(metadata + (
            "import runpy, sys\nfrom pathlib import Path\n"
            f"runpy.run_path({str(delivery)!r}, run_name='delivery_probe')\n"
            "from lib.pr_delivery_host import reverify\n"
            "raise SystemExit(0 if reverify(Path(sys.argv[1]), sys.argv[2], sys.argv[3]) else 1)\n"
        ), encoding="utf-8")
        args = [str(root), RUN, sha]
    (tmp_path / "sitecustomize.py").write_text(
        "import builtins\n"
        "real_import = builtins.__import__\n"
        "def no_parser(name, *args, **kwargs):\n"
        "    if name == 'markdown_it' or name.startswith('markdown_it.'):\n"
        "        raise ImportError('simulated missing Markdown library')\n"
        "    return real_import(name, *args, **kwargs)\n"
        "builtins.__import__ = no_parser\n", encoding="utf-8",
    )
    result = subprocess.run(
        ["uv", "run", "--no-project", "--no-config", "--offline", "--script", str(entry), *args],
        cwd=root, env={**os.environ, "PYTHONPATH": str(tmp_path), "PYTHONIOENCODING": "utf-8"},
        capture_output=True, text=True, encoding="utf-8", timeout=90, check=False,
    )
    report = result.stdout + result.stderr
    assert result.returncode == 1 and gate.CHECK_NAME in report, report
    assert "Markdown move proof requires markdown-it-py==4.0.0 and mdurl==0.1.2" in report, report
    assert "Traceback" not in report, report
