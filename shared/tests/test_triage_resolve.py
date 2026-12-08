"""`triage_cli.py resolve` — close a card because its fix shipped (trg-71bbdb84)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_SHARED_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from tools import triage_cli  # noqa: E402
from triage import (  # noqa: E402
    TRIAGE_FILE,
    append_triage_item,
    append_triage_item_idempotent,
    mark_status,
    read_all_items,
)

pytestmark = pytest.mark.covers("FR-01.14/AC30")


@pytest.fixture
def card(tmp_path: Path) -> str:
    return append_triage_item(
        tmp_path, source="manual", severity="low", kind="bug", title="broken thing", detail="it breaks",
    )


def _cli(root: Path, *args: str) -> int:
    return triage_cli.main(["--project-root", str(root), *args])


def _item(root: Path, item_id: str) -> dict:
    return next(it for it in read_all_items(root) if it["id"] == item_id)


def _last_event(root: Path) -> dict:
    return json.loads((root / ".shipwright" / TRIAGE_FILE).read_text(encoding="utf-8").splitlines()[-1])


def test_resolve_records_the_fixing_change(tmp_path, card, capsys):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "PR #12") == 0

    event = _last_event(tmp_path)
    assert (event["newStatus"], event["fixRef"], event["by"]) == ("dismissed", "PR #12", "cli")
    item = _item(tmp_path, card)
    assert (item["status"], item["fixRef"], item["statusReason"]) == (
        "dismissed", "PR #12", "fixed by PR #12",
    )
    assert "resolved" in capsys.readouterr().err


def test_resolve_appends_the_optional_note_and_emits_json(tmp_path, card, capsys):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", " abc1234 ",
                "--reason", "guard added", "--json") == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["operation"] == "resolve"
    assert payload["item"]["fixRef"] == "abc1234"
    assert payload["item"]["statusReason"] == "fixed by abc1234: guard added"


def test_a_deferred_card_can_be_resolved(tmp_path, card, capsys):
    assert _cli(tmp_path, "defer", card, "--reason", "later", "--revisit", "2099-01-01") == 0
    capsys.readouterr()
    assert _cli(tmp_path, "list") == 0
    assert card in capsys.readouterr().out

    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 0

    item = _item(tmp_path, card)
    assert (item["status"], item["revisitAt"]) == ("dismissed", None)
    capsys.readouterr()
    assert _cli(tmp_path, "list") == 0
    assert card not in capsys.readouterr().out


def test_a_card_whose_park_date_has_passed_can_be_resolved(tmp_path, card):
    mark_status(tmp_path, card, new_status="snoozed", by="test", revisit_at="2000-01-01")

    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 0

    assert _item(tmp_path, card)["fixRef"] == "abc1234"


def test_a_note_that_overflows_the_reason_cap_is_refused(tmp_path, card, capsys):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc", "--reason", "n" * 495) == 2
    assert "room for 486" in capsys.readouterr().err
    assert _item(tmp_path, card)["status"] == "triage"


@pytest.mark.parametrize("ref", ["", "   ", "a\nb", "x" * 201])
def test_an_unusable_reference_is_refused_and_writes_nothing(tmp_path, card, ref):
    before = (tmp_path / ".shipwright" / TRIAGE_FILE).read_bytes()

    assert _cli(tmp_path, "resolve", card, "--fixed-by", ref) == 2

    assert (tmp_path / ".shipwright" / TRIAGE_FILE).read_bytes() == before


def test_a_control_character_in_the_note_is_refused(tmp_path, card):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc", "--reason", "\x1b") == 2
    assert _item(tmp_path, card)["status"] == "triage"


def test_an_already_decided_card_is_refused(tmp_path, card):
    assert _cli(tmp_path, "dismiss", card, "--reason", "notRelevant") == 0
    before = (tmp_path / ".shipwright" / TRIAGE_FILE).read_bytes()

    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 3

    assert (tmp_path / ".shipwright" / TRIAGE_FILE).read_bytes() == before


def test_an_unknown_card_is_not_found(tmp_path, card):
    assert _cli(tmp_path, "resolve", "trg-00000000", "--fixed-by", "abc") == 4


def test_a_plain_dismiss_carries_no_fix_reference(tmp_path, card):
    assert _cli(tmp_path, "dismiss", card, "--reason", "notRelevant") == 0

    assert "fixRef" not in _last_event(tmp_path)
    assert _item(tmp_path, card)["fixRef"] is None


def test_a_later_status_clears_the_fix_reference(tmp_path, card):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 0

    mark_status(tmp_path, card, new_status="triage", by="test", reason="regressed")

    assert _item(tmp_path, card)["fixRef"] is None


def test_the_store_refuses_a_fix_reference_on_another_status(tmp_path, card):
    before = (tmp_path / ".shipwright" / TRIAGE_FILE).read_bytes()

    with pytest.raises(ValueError, match="dismissed"):
        mark_status(tmp_path, card, new_status="promoted", by="test", fix_ref="abc")

    assert (tmp_path / ".shipwright" / TRIAGE_FILE).read_bytes() == before


def test_compaction_keeps_the_fix_reference(tmp_path, card):
    from lib.triage_gc_core import apply_gc, plan_gc

    churn = append_triage_item(
        tmp_path, source="manual", severity="low", kind="bug", title="noise", detail="n",
    )
    mark_status(tmp_path, churn, new_status="dismissed", by="githubImporter",
                reason="githubResolved")
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 0

    drop_ids = plan_gc(tmp_path)["drop_ids"]
    assert drop_ids == {churn}
    apply_gc(tmp_path, drop_ids)

    assert _item(tmp_path, card)["fixRef"] == "abc1234"


def test_show_names_the_state_and_the_fixing_change(tmp_path, card, capsys):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "PR #12") == 0
    capsys.readouterr()

    assert _cli(tmp_path, "show", card) == 0

    out = capsys.readouterr().out
    assert out.startswith(f"- [dismissed] {card}")
    assert "fixed by: PR #12" in out


def _schema_errors(event: dict) -> list:
    import jsonschema

    path = Path(__file__).resolve().parents[1] / "schemas" / "triage_item.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    return list(jsonschema.Draft202012Validator(schema).iter_errors(event))


def test_the_written_event_satisfies_the_wire_schema(tmp_path, card):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 0

    assert _schema_errors(_last_event(tmp_path)) == []


def test_the_wire_schema_rejects_a_fix_reference_on_another_status(tmp_path, card):
    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc1234") == 0

    assert _schema_errors({**_last_event(tmp_path), "newStatus": "promoted"})


def test_a_refusal_speaks_of_resolving(tmp_path, card, capsys):
    assert _cli(tmp_path, "dismiss", card, "--reason", "notRelevant") == 0

    assert _cli(tmp_path, "resolve", card, "--fixed-by", "abc") == 3

    assert "resolvable" in capsys.readouterr().err


def _report(root: Path, commit: str | None) -> str | None:
    return append_triage_item_idempotent(
        root, source="drift", severity="low", kind="bug", title="drifted", detail="d",
        dedup_key="drift:x", commit=commit, match_commit=False, window_seconds=None,
    )


def test_a_finding_that_comes_back_after_its_fix_is_filed_again(tmp_path):
    first = _report(tmp_path, "aaa")
    assert _cli(tmp_path, "resolve", first, "--fixed-by", "PR #12") == 0

    assert _report(tmp_path, "aaa") is None  # still the state the card was filed on
    second = _report(tmp_path, "bbb")

    assert second not in (None, first)


def test_a_plain_dismissal_still_silences_the_finding(tmp_path):
    first = _report(tmp_path, "aaa")
    assert _cli(tmp_path, "dismiss", first, "--reason", "notRelevant") == 0

    assert _report(tmp_path, "bbb") is None


def test_a_producer_without_a_commit_files_exactly_one_new_card(tmp_path):
    first = _report(tmp_path, None)
    assert _cli(tmp_path, "resolve", first, "--fixed-by", "PR #12") == 0

    assert _report(tmp_path, None) is not None
    assert _report(tmp_path, None) is None


def test_a_producer_can_reopen_its_card_after_an_earlier_one_was_resolved(tmp_path):
    first = _report(tmp_path, "aaa")
    assert _cli(tmp_path, "resolve", first, "--fixed-by", "PR #12") == 0
    second = _report(tmp_path, "bbb")
    mark_status(tmp_path, second, new_status="dismissed", by="producer", reason="cleared")

    mark_status(tmp_path, second, new_status="triage", by="producer",
                expected_status="dismissed", expected_by="producer",
                block_matching_terminal=("drift", "drift:x"))

    assert _item(tmp_path, second)["status"] == "triage"


def test_a_card_resolved_on_origin_does_not_silence_the_finding(tmp_path):
    from github_triage.origin_dedup import suppressing_keys_from_text

    first = _report(tmp_path, "aaa")
    log = tmp_path / ".shipwright" / TRIAGE_FILE
    assert suppressing_keys_from_text(log.read_text(encoding="utf-8"), source="drift") == {"drift:x"}

    assert _cli(tmp_path, "resolve", first, "--fixed-by", "PR #12") == 0

    assert suppressing_keys_from_text(log.read_text(encoding="utf-8"), source="drift") == set()
