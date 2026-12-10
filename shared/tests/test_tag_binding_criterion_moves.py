"""A split preserves only the same test's validated criterion bindings (real Git and collector)."""

from __future__ import annotations

import pytest

from lib.ac_move_map import render_section
from lib.fr_split_spec import split_spec
from shared.tests.test_tag_binding_gate_integration import RUN, _repo, _write
from tools.verifiers import tag_binding_gate as gate
from tools.verifiers._layer_coverage_regen import _load_collector

_SOURCE = "FR-02.01"
_DEST = "FR-02.02"
_SPEC = ".shipwright/planning/app/spec.md"
_TEST = "tests/test_a.py"
_ID = f"{_TEST}::test_same"
_TEXT = "Given an account, when it opens, then its balance is shown."
_OTHER = "Given an account, when it closes, then no new entries can be made."
_MOVE = {_SOURCE + "/AC01": _DEST + "/AC01"}


def _spec(*, before=False, existing=False, source_stays=False, text=_TEXT, ac="AC01", rows=None):
    dest_row = f"| {_DEST} | Balance | Must | unit |\n" if not before or existing else ""
    out = (
        "# Spec\n\n## Functional Requirements\n\n"
        "| FR | Description | Priority | Layers |\n|----|----|----|----|\n"
        f"| {_SOURCE} | Account | Must | unit |\n{dest_row}\n"
        f"### {_SOURCE} — Account\n\n"
        f"- (E) [AC02] {_OTHER}\n"
    )
    if before or source_stays:
        out += f"- (E) [AC01] {_TEXT}\n"
    if not before:
        out += f"\n### {_DEST} — Balance\n\n- (E) [{ac}] {text}\n"
    return out + ("\n" + render_section(rows) if rows else "")


def _test(*tags, name="test_same", inherited=False):
    args = ", ".join(f'"{t}"' for t in tags)
    if inherited:
        return f'import pytest\npytestmark = pytest.mark.covers({args})\ndef {name}():\n    assert 1\n'
    return f'import pytest\n@pytest.mark.covers({args})\ndef {name}():\n    assert 1\n'


def _check(tmp_path, old_tags, new_tags, *, changed_spec=None, existing=False, name="test_same", inherited=False):
    base = {_SPEC: _spec(before=True, existing=existing), _TEST: _test(*old_tags, inherited=inherited)}
    root, head = _repo(tmp_path, base, {
        _SPEC: _spec(rows=_MOVE) if changed_spec is None else changed_spec,
        _TEST: _test(*new_tags, name=name, inherited=inherited),
    })
    return gate.check_test_tag_binding(root, RUN, head)


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("bare", [(), (_SOURCE,)])
def test_valid_move_conserves_the_criterion_with_or_without_a_retained_bare_mark(tmp_path, bare):
    result = _check(tmp_path, (_SOURCE + "/AC01", *bare), (_DEST + "/AC01", *bare))
    assert result.data["lost_links"] == [], result.detail
    assert result.ok or result.severity == "warning", result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("spec,tag,existing", [
    (_spec(), "/AC01", False),
    (_spec(rows={_SOURCE + "/AC01": _DEST + "/AC02"}, ac="AC02"), "/AC02", False),
    (_spec(rows=_MOVE, text=_TEXT.replace("shown", "hidden")), "/AC01", False),
    (_spec(rows=_MOVE, text=_TEXT + "\nChanged lazy continuation."), "/AC01", False),
    (_spec(rows=_MOVE, source_stays=True), "/AC01", False),
    (_spec(rows=_MOVE), "/AC01", True),
    (_spec(rows=_MOVE, ac="AC03"), "/AC01", False),  # a destination tag does not write a criterion
    (_spec(rows=_MOVE), "", False),  # a destination FR alone never preserves a criterion
])
def test_an_unproven_split_never_pays_for_the_lost_link(tmp_path, spec, tag, existing):
    result = _check(tmp_path, (_SOURCE + "/AC01",), (_DEST + tag,), changed_spec=spec, existing=existing)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_same_body_under_a_different_test_id_cannot_use_a_criterion_move(tmp_path):
    result = _check(tmp_path, (_SOURCE + "/AC01",), (_DEST + "/AC01",), name="test_renamed")
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("remaining", [(), (_SOURCE + "/AC02",)])
def test_independent_bare_mark_drops_even_when_another_criterion_retains_the_pair(tmp_path, remaining):
    result = _check(tmp_path, (_SOURCE, _SOURCE + "/AC01", *remaining),
                    (_DEST + "/AC01", *remaining), inherited=True)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_bare_loss_still_counts_when_only_another_test_carried_the_moved_criterion(tmp_path):
    another = "tests/test_other.py"
    still = _SOURCE + "/AC02"
    root, head = _repo(tmp_path, {
        _SPEC: _spec(before=True), _TEST: _test(_SOURCE, still), another: _test(_SOURCE + "/AC01"),
    }, {
        _SPEC: _spec(rows=_MOVE), _TEST: _test(still), another: _test(_DEST + "/AC01"),
    })
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_a_live_criterion_dropped_under_the_retained_pair_is_still_lost(tmp_path):
    result = _check(tmp_path, (_SOURCE + "/AC01", _SOURCE + "/AC02", _SOURCE),
                    (_DEST + "/AC01", _SOURCE))
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}/AC02"], result.detail
    assert f"lost-link-uncovered: no other test is linked to {_SOURCE}/AC02" in result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_retained_pair_cannot_hide_a_move_without_a_destination_mark(tmp_path):
    result = _check(tmp_path, (_SOURCE + "/AC01", _SOURCE + "/AC02"), (_SOURCE + "/AC02",))
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}/AC01"], result.detail
    assert f"lost-link-uncovered: no other test is linked to {_DEST}/AC01" in result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_invalid_or_missing_move_record_cannot_preserve_a_binding_under_a_retained_pair(tmp_path):
    result = _check(tmp_path, (_SOURCE + "/AC01", _SOURCE),
                    (_DEST + "/AC01", _SOURCE), changed_spec=_spec())
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}/AC01"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_source_catalog_read_failure_cannot_establish_continuity(tmp_path, monkeypatch):
    original = gate.spec_text_at
    root, head = _repo(tmp_path, {_SPEC: _spec(before=True), _TEST: _test(_SOURCE + "/AC01")},
                       {_SPEC: _spec(rows=_MOVE), _TEST: _test(_DEST + "/AC01")})
    monkeypatch.setattr(gate, "spec_text_at", lambda root, sha, path:
                        None if path == _SPEC and sha != head else original(root, sha, path))
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "cannot read both spec texts" in result.detail, result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_explicit_binding_evidence_does_not_alter_published_manifest(tmp_path):
    test_links, _, _ = _load_collector()
    _write(tmp_path, {_SPEC: _spec(before=True), _TEST: _test(_SOURCE + "/AC01", _SOURCE, inherited=True)})
    published = test_links.build_manifest(tmp_path, spec_files=[tmp_path / _SPEC])
    enriched = test_links.build_manifest(tmp_path, spec_files=[tmp_path / _SPEC], include_bare_bindings=True)
    assert enriched == {**published, "bare_fr_bindings": [(_ID, _SOURCE)]}
    parent = published["requirements"][f"02::{_SOURCE}"]["tests"]["unit"]
    assert len(parent) == 1 and parent[0]["ac_id"] == "AC01"  # not discernible from the published link


@pytest.mark.covers("FR-01.11/AC148")
def test_real_split_keeps_a_binding_when_the_source_has_introductory_prose(tmp_path):
    before = (
        "# Spec\n\n## Functional Requirements\n\n"
        "| ID | Name | Description | Priority | Layers |\n|---|---|---|---|---|\n"
        f"| {_SOURCE} | Account | Account balances | Must | unit |\n\n"
        f"### {_SOURCE} — Account\n\nThe account has a running balance.\n\n"
        + "".join(f"- (E) [AC{n:02d}] The account shows balance {n}.\n" for n in range(1, 7))
    )
    after, moves, _ = split_spec(before, {"source": _SOURCE, "parts": [
        {"title": "Balance display", "description": "View balance history", "acs": [1, 2, 3]},
    ]})
    source = _SOURCE + "/AC01"
    before += "\nSome deployments show balances in their local currency.\n"
    root, head = _repo(tmp_path, {_SPEC: before, _TEST: _test(source)}, {_SPEC: after, _TEST: _test(moves[source])})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == [] and (result.ok or result.severity == "warning"), result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("historic", [False, True])
def test_ambiguous_or_historically_claimed_move_row_cannot_keep_a_link(tmp_path, historic):
    source, dest = next(iter(_MOVE.items()))
    earlier = render_section({"FR-02.10/AC01": dest}) if historic else ""
    before = _spec(before=True) + "\n" + earlier
    after = _spec() + "\n" + (earlier or render_section({source: "FR-02.03/AC01"}))
    after += f"| `{source}` | `{dest}` |\n"
    root, head = _repo(tmp_path, {_SPEC: before, _TEST: _test(source)}, {_SPEC: after, _TEST: _test(dest)})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_an_end_note_cannot_hide_a_criterion_still_in_the_live_source_catalog(tmp_path):
    unchanged_source = f"\nA note about the account.\n\n* (E) [AC01] {_TEXT}\n\n"
    after = _spec(rows=_MOVE).replace(f"\n### {_DEST}", unchanged_source + f"### {_DEST}")
    result = _check(tmp_path, (_SOURCE + "/AC01",), (_DEST + "/AC01",), changed_spec=after)
    assert result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail
    assert "lost-link-uncovered" in result.detail, result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("missing", ["| Old id | New id |\n", "|---|---|\n", "| Old id | New id |\n|---|---|\n"])
def test_move_rows_need_a_canonical_header_and_separator(tmp_path, missing):
    after = _spec(rows=_MOVE).replace(missing, "")
    result = _check(tmp_path, (_SOURCE + "/AC01",), (_DEST + "/AC01",), changed_spec=after)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_unpaired_backtick_does_not_prove_a_criterion_move(tmp_path):
    source, dest = next(iter(_MOVE.items()))
    after = _spec(rows=_MOVE)
    assert f"`{dest}`" in after
    after = after.replace(f"`{dest}`", f"`{dest}", 1)
    result = _check(tmp_path, (source,), (dest,), changed_spec=after)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("opening,closing,live", [
    ("```markdown", "```", False), ("~~~~markdown", "~~~~", False), ("<!--", "-->", False),
    ("An example follows <!--", "-->", False), ("<!--\n```", "-->", True), ("```\n<!--", "```", True),
])
def test_only_an_active_table_can_prove_a_move(tmp_path, opening, closing, live):
    after = _spec() + f"\n{opening}\n{render_section(_MOVE)}{closing}\n" + ("\n" + render_section(_MOVE) if live else "")
    result = _check(tmp_path, tuple(_MOVE), tuple(_MOVE.values()), changed_spec=after)
    assert result.data["lost_links"] == ([] if live else [f"{_ID}::{_SOURCE}"]), result.detail
    assert (result.ok or result.severity == "warning") == live, result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("keep_bare", [False, True])
def test_same_requirement_rename_cannot_replace_a_bare_tag_with_an_implied_link(tmp_path, keep_bare):
    another = "tests/test_other.py"
    sibling = _SOURCE + "/AC02"
    root, head = _repo(tmp_path, {
        _SPEC: _spec(before=True), _TEST: _test(_SOURCE, sibling), another: _test(_SOURCE + "/AC01"),
    }, {
        _SPEC: _spec(rows=_MOVE), _TEST: _test(sibling, *((_SOURCE,) if keep_bare else ()), name="test_renamed"),
        another: _test(_DEST + "/AC01"),
    })
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == ([] if keep_bare else [f"{_ID}::{_SOURCE}"]), result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_split_does_not_tighten_the_rename_rule_for_another_requirement(tmp_path):
    unrelated, moving = "FR-02.03", "tests/test_other.py"
    row = f"| {unrelated} | Another account | Must | unit |\n"
    section = f"\n### {unrelated} — Another account\n\n- (E) [AC03] {_OTHER}\n"
    before = _spec(before=True).replace(f"\n### {_SOURCE}", row + f"\n### {_SOURCE}") + section
    after = _spec().replace(f"\n### {_SOURCE}", row + f"\n### {_SOURCE}") + section + "\n" + render_section(_MOVE)
    root, head = _repo(tmp_path, {_SPEC: before, _TEST: _test(unrelated, unrelated + "/AC03"), moving: _test(_SOURCE + "/AC01")},
                       {_SPEC: after, _TEST: _test(unrelated + "/AC03", name="test_renamed"), moving: _test(_DEST + "/AC01")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == [], result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("missing_source", [False, True])
def test_old_map_rows_and_unwritten_base_criteria_do_not_prove_moves(tmp_path, missing_source):
    source, dest = next(iter(_MOVE.items()))
    before = _spec(before=True)
    if missing_source:
        before = before.replace(f"- (E) [AC01] {_TEXT}\n", "")
    else:
        before += "\n" + render_section(_MOVE)
    root, head = _repo(tmp_path, {_SPEC: before, _TEST: _test(source)},
                       {_SPEC: _spec(rows=_MOVE), _TEST: _test(dest)})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("retire_sibling", [False, True])
def test_moving_one_criterion_does_not_excuse_losing_the_source_link_for_another(tmp_path, retire_sibling):
    before, after = _spec(before=True), _spec(rows=_MOVE)
    if retire_sibling:
        after = after.replace(f"- (E) [AC02] {_OTHER}", "- (E) [AC03] A different criterion remains.")
    root, head = _repo(tmp_path, {_SPEC: before, _TEST: _test(_SOURCE + "/AC01", _SOURCE + "/AC02")},
                       {_SPEC: after, _TEST: _test(_DEST + "/AC01")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == [f"{_ID}::{_SOURCE}"], result.detail
    assert "lost-link" in result.detail, result.detail
    assert f"no other test is linked to {_DEST}/AC01" not in result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("detach", [False, True])
def test_complete_move_table_can_end_with_prose_but_not_resume_after_it(tmp_path, detach):
    before = (
        "# Spec\n\n## Functional Requirements\n\n"
        "| ID | Name | Description | Priority | Layers |\n|---|---|---|---|---|\n"
        f"| {_SOURCE} | Account | Account balances | Must | unit |\n\n"
        f"### {_SOURCE} — Account\n\n"
        + "".join(f"- (E) [AC{n:02d}] The account shows balance {n}.\n" for n in range(1, 7))
        + "\n" + render_section({"FR-02.10/AC01": "FR-02.11/AC01"})
        + "\nEarlier moves keep their references readable.\n\n## Provenance\n"
    )
    after, moves, _ = split_spec(before, {"source": _SOURCE, "parts": [
        {"title": "Balance display", "description": "View balance history", "acs": [1, 2, 3]},
    ]})
    source = _SOURCE + "/AC01"
    if detach:
        row = f"| `{source}` | `{moves[source]}` |\n"
        after = after.replace(row, "").replace("\n## Provenance", "\n" + row + "\n## Provenance")
    root, head = _repo(tmp_path, {_SPEC: before, _TEST: _test(source)}, {_SPEC: after, _TEST: _test(moves[source])})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == ([f"{_ID}::{_SOURCE}"] if detach else []), result.detail
