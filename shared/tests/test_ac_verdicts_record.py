"""Q2 phase 1: the spec-reviewer's per-AC verdicts survive ``record_review_pass.py`` onto the ``spec`` row (and nowhere else)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _review_cli_harness import RUN_ID, make_project, payload, run_tool  # noqa: E402

_SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SHARED / "scripts"))

from lib import ac_verdicts as av  # noqa: E402
from lib.review_payloads import CANONICAL_PAYLOAD_BASENAMES  # noqa: E402
from lib.review_record import read_record, validate_record  # noqa: E402

_GOOD = {"ac": "FR-01.03.AC06", "verdict": "diverges", "diff_location": "src/a.py:12", "reason": "saved twice overwrites the first copy"}
_REPLY = {"stage": "spec-compliance", "verdict": "PASS", "spec_citations": [], "summary": "ok",
          "ac_verdicts": [_GOOD, {"ac": "item-1", "verdict": "matches"}]}


def _record_spec(project, tmp_path, reply: dict, status: str = "completed", review_type: str = "spec"):
    adapter = {"spec": "spec-reviewer", "code": "code-reviewer"}[review_type]
    run_tool(project, "init")
    from _review_cli_harness import pin_reply
    reply_path = payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES[review_type], json.dumps(reply))
    args = ["record", "--review-type", review_type, "--status", status, "--from", adapter,
            "--verdict", "pass", *pin_reply(project, reply_path), "--model-tier", "opus"]
    return run_tool(project, *args)


@pytest.fixture
def project(tmp_path):
    return make_project(tmp_path)


@pytest.mark.covers("FR-01.11/AC50")
def test_the_per_ac_verdicts_land_on_the_completed_spec_row_and_the_record_stays_valid(project, tmp_path):
    code, out = _record_spec(project, tmp_path, _REPLY)
    assert code == 0, out
    record = read_record(project, RUN_ID)
    assert record["reviews"]["spec"]["ac_verdicts"] == [{**_GOOD, "weakens": None}, {"ac": "item-1", "verdict": "matches", "diff_location": None, "reason": "", "weakens": None}]
    assert validate_record(record) == (True, None)


@pytest.mark.covers("FR-01.11/AC50")
def test_a_reply_without_ac_verdicts_records_exactly_as_before(project, tmp_path):
    code, out = _record_spec(project, tmp_path, {k: v for k, v in _REPLY.items() if k != "ac_verdicts"})
    assert code == 0, out
    assert "ac_verdicts" not in read_record(project, RUN_ID)["reviews"]["spec"]


@pytest.mark.covers("FR-01.11/AC50")
def test_other_review_types_never_carry_ac_verdicts(project, tmp_path):
    code, out = _record_spec(project, tmp_path, {"stage": "code-review", "review": [], "ac_verdicts": [_GOOD]}, review_type="code")
    assert code == 0, out
    assert "ac_verdicts" not in read_record(project, RUN_ID)["reviews"]["code"]


@pytest.mark.covers("FR-01.11/AC50")
def test_clean_keeps_only_well_formed_entries_and_caps_text():
    raw = [_GOOD, "junk", {"ac": "", "verdict": "matches"}, {"ac": "x", "verdict": "maybe"}, {"ac": "y", "verdict": "diverges", "reason": "r" * 900, "weakens": True}]
    out = av.clean(raw)
    assert [v["ac"] for v in out] == ["FR-01.03.AC06", "y"]
    assert len(out[1]["reason"]) <= av.MAX_REASON and out[1]["weakens"] is True


@pytest.mark.covers("FR-01.11/AC50")
def test_clean_bounds_the_number_of_entries_and_ignores_a_non_list():
    assert len(av.clean([{"ac": f"a{i}", "verdict": "matches"} for i in range(500)])) == av.MAX_ENTRIES
    assert av.clean({"ac": "x"}) == [] and av.clean(None) == []


@pytest.mark.covers("FR-01.11/AC50")
def test_an_unreadable_payload_yields_no_fields_instead_of_failing_the_record(tmp_path):
    assert av.verdict_fields("spec", "completed", str(tmp_path / "missing.json")) == {}
    bad = tmp_path / "bad.json"
    bad.write_text("not json at all", encoding="utf-8")
    assert av.verdict_fields("spec", "completed", str(bad)) == {}
    assert av.verdict_fields("spec", "not_run", str(bad)) == {} and av.verdict_fields("spec", "completed", None) == {}


@pytest.mark.covers("FR-01.29/AC53")
def test_code_reviewer_notes_are_kept_beside_the_findings_and_are_not_findings(project, tmp_path):
    code, out = _record_spec(project, tmp_path, {"section": "x", "review": [], "notes": "architecture rules: conventions file unreadable, check did not run"}, review_type="code")
    assert code == 0, out
    row = read_record(project, RUN_ID)["reviews"]["code"]
    assert row["reviewer_notes"] == "architecture rules: conventions file unreadable, check did not run"
    assert row["findings"] == [] and row["findings_count"] == 0
    assert validate_record(read_record(project, RUN_ID)) == (True, None)


@pytest.mark.covers("FR-01.29/AC53")
def test_a_code_reply_without_notes_or_with_unusable_notes_records_no_notes_key(project, tmp_path):
    for i, reply in enumerate(({"review": []}, {"review": [], "notes": "   "}, {"review": [], "notes": ["x"]})):
        sub = tmp_path / str(i)
        sub.mkdir()
        p = make_project(sub)
        code, out = _record_spec(p, sub, reply, review_type="code")
        assert code == 0, out
        assert "reviewer_notes" not in read_record(p, RUN_ID)["reviews"]["code"]


@pytest.mark.covers("FR-01.29/AC53")
def test_long_notes_are_bounded_and_other_review_types_never_carry_notes(project, tmp_path):
    code, out = _record_spec(project, tmp_path, {"review": [], "notes": "n" * 5000}, review_type="code")
    assert code == 0, out
    assert len(read_record(project, RUN_ID)["reviews"]["code"]["reviewer_notes"]) <= 1000
    sub = tmp_path / "spec"
    sub.mkdir()
    p2 = make_project(sub)
    code, out = _record_spec(p2, sub, {**_REPLY, "notes": "should not land"})
    assert code == 0, out
    assert "reviewer_notes" not in read_record(p2, RUN_ID)["reviews"]["spec"]


@pytest.mark.covers("FR-01.29/AC53")
def test_a_codex_shaped_code_reply_carries_its_notes_and_a_null_note_records_none(project, tmp_path):
    schema = json.loads((_SHARED / "schemas" / "codex_code_review_schema.json").read_text(encoding="utf-8"))
    assert "notes" in schema["properties"] and "notes" in schema["required"]  # the Codex transport can emit it
    code, out = _record_spec(project, tmp_path, {"section": "x", "review": [], "notes": "architecture check did not run"}, review_type="code")
    assert code == 0, out
    assert read_record(project, RUN_ID)["reviews"]["code"]["reviewer_notes"] == "architecture check did not run"
    sub = tmp_path / "null"
    sub.mkdir()
    p2 = make_project(sub)
    code, out = _record_spec(p2, sub, {"section": "x", "review": [], "notes": None}, review_type="code")
    assert code == 0, out
    assert "reviewer_notes" not in read_record(p2, RUN_ID)["reviews"]["code"]


@pytest.mark.covers("FR-01.29/AC53")
def test_notes_fields_in_process(tmp_path):
    from types import SimpleNamespace

    from lib.review_notes import MAX_NOTES, notes_fields

    reply = tmp_path / "code_review_reply.json"

    def args(**kw):
        base = {"review_type": "code", "review_from": "code-reviewer", "status": "completed", "payload_file": str(reply)}
        return SimpleNamespace(**{**base, **kw})

    reply.write_text(json.dumps({"review": [], "notes": "  check could not run  "}), encoding="utf-8")
    assert notes_fields(args()) == {"reviewer_notes": "check could not run"}
    reply.write_text(json.dumps({"review": [], "notes": "n" * 5000}), encoding="utf-8")
    assert len(notes_fields(args())["reviewer_notes"]) == MAX_NOTES
    reply.write_text(json.dumps({"review": [], "notes": None}), encoding="utf-8")
    assert notes_fields(args()) == {}
    reply.write_text("not json at all", encoding="utf-8")
    assert notes_fields(args()) == {}
    assert notes_fields(args(payload_file=str(tmp_path / "missing.json"))) == {}
    assert notes_fields(args(review_type="spec")) == {} and notes_fields(args(status="not_run")) == {}


@pytest.mark.covers("FR-01.29/AC53")
def test_the_code_reviewer_is_told_to_put_notes_in_the_field_the_adapter_reads(tmp_path):
    """The agent text and ``review_notes`` must agree on the key, or notes silently never reach the record."""
    import re
    from types import SimpleNamespace

    from lib.review_notes import notes_fields

    agent = (_SHARED.parent / "plugins" / "shipwright-build" / "agents" / "code-reviewer.md").read_text(encoding="utf-8")
    named = set(re.findall(r'optional top-level `"(\w+)"` string', agent))
    assert len(named) == 1, f"code-reviewer.md must name exactly one top-level notes key, found {sorted(named)}"
    key = named.pop()
    reply = tmp_path / "code_review_reply.json"
    reply.write_text(json.dumps({"section": "x", "review": [], key: "architecture check did not run"}), encoding="utf-8")
    args = SimpleNamespace(review_type="code", review_from="code-reviewer", status="completed", payload_file=str(reply))
    assert notes_fields(args) == {"reviewer_notes": "architecture check did not run"}


@pytest.mark.covers("FR-01.29/AC11")
@pytest.mark.parametrize(("kind", "field", "value", "row_field"), [
    ("spec", "ac_verdicts", [_GOOD], "ac_verdicts"),
    ("code", "notes", "Pinned notes", "reviewer_notes"),
])
def test_native_extras_cannot_come_from_a_second_file_read(project, tmp_path, monkeypatch, kind, field, value, row_field):
    from _review_cli_harness import pin_reply
    from test_review_round_history import _record
    from tools import record_review_pass as recorder

    data = {"verdict": "PASS", "spec_citations": []} if kind == "spec" else {"review": []}
    reply = payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES[kind], json.dumps({**data, field: value}))
    _, pin, _, _ = pin_reply(project, reply)
    read = recorder.build_round_evidence

    def replace_after_read(*args, **kwargs):
        snapshot = read(*args, **kwargs)
        Path(reply).write_text(json.dumps({**data, "reviewed_commit": pin}), encoding="utf-8")
        return snapshot

    monkeypatch.setattr(recorder, "build_round_evidence", replace_after_read)
    rc, out = _record(project, kind, pin, verdict="pass", extra=("--from", f"{kind}-reviewer", "--payload-file", str(reply)))
    assert rc == 0, out
    row = read_record(project, RUN_ID)["reviews"][kind]
    assert row[row_field] == (av.clean(value) if kind == "spec" else value)
