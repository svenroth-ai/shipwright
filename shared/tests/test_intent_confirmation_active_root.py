"""U2b: the confirmation hook records into the worktree the run pointer names, not blindly into the asking session's cwd tree."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib.intent_active_root import resolve_active_root
from lib.intent_confirmation_rule import evaluate
from lib.iterate_entry import entry_file_for, sanitize_run_id_for_filename
from shared.tests._intent_confirmation_fixtures import verifier_only  # noqa: F401  (a fixture, used through usefixtures)
from shared.tests._intent_confirmation_fixtures import CAP1, INT1, drops, hook, intent, payload, put

pytestmark = pytest.mark.covers("FR-01.11/AC72", "FR-01.11/AC80")
pytestmark = [pytestmark, pytest.mark.usefixtures("verifier_only")]

SESSION = "c7be30c9-d0a8-4936-98b6-bb359d9e8446"


def _plain(path, with_intent=True):
    (path / ".git").mkdir(parents=True)
    (path / ".shipwright/planning").mkdir(parents=True)
    if with_intent:
        put(path, intent(CAP1))
    return path


def _worktree(main, name, with_intent=True):
    """A linked worktree the way git lays it out: a .git FILE plus the admin dir's back-link."""
    wt = main / ".worktrees" / name
    admin = main / ".git" / "worktrees" / name
    admin.mkdir(parents=True)
    wt.mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {admin}\n", encoding="utf-8")
    (admin / "gitdir").write_text(f"{wt / '.git'}\n", encoding="utf-8")
    (wt / ".shipwright/planning").mkdir(parents=True)
    if with_intent:
        put(wt, intent(CAP1))
    return wt


def _point(main, target, session=SESSION, owner=SESSION):
    d = main / ".shipwright/iterate_active"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{sanitize_run_id_for_filename(session)}.json").write_text(
        json.dumps({"worktree_path": str(target), "session_id": owner}), encoding="utf-8")


@pytest.fixture
def trees(tmp_path):
    main = _plain(tmp_path / "main", with_intent=False)
    campaign = _worktree(main, "campaign-x", with_intent=False)
    unit = _worktree(main, "campaign-x--U2b")
    return main, campaign, unit


def _question(text):
    return payload("PostToolUse", "unused", session=SESSION, text=text)["tool_input"]


def test_record_lands_in_the_pointed_worktree_not_the_cwd_tree(trees):
    main, campaign, unit = trees
    _point(main, unit)
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=intent(CAP1)))
    assert len(drops(unit)) == 1 and drops(campaign) == {} and drops(main) == {}
    (name,) = drops(unit)
    assert name.startswith(f"{SESSION}.") and "U2b" in name


def test_the_record_is_accepted_by_the_f11_rule_in_the_pointed_tree(trees):
    main, campaign, unit = trees
    _point(main, unit)
    text = intent(CAP1)
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=text))
    assert evaluate(text, drops(unit)) == []


def test_without_a_pointer_the_cwd_tree_is_used_as_before(trees):
    main, _, unit = trees
    hook.handle_payload(payload("PostToolUse", unit, session=SESSION, text=intent(CAP1)))
    assert len(drops(unit)) == 1


def test_the_pointer_is_authoritative_even_when_the_dialog_showed_the_cwd_trees_text(trees):
    main, campaign, unit = trees
    other = intent(INT1, CAP1)
    put(campaign, other)                       # the cwd tree has a DIFFERENT intent, and the dialog showed exactly that
    _point(main, unit)
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, tuid="a", text=other, ids=("INT-01",)))
    assert len(drops(unit)) == 1 and drops(campaign) == {}          # still the running change's tree: F11 reads it there
    assert evaluate(intent(CAP1), drops(unit)) != []                # ...where the stale digest leaves the element unconfirmed


def test_the_pointed_tree_equal_to_the_cwd_tree_is_the_answer(trees):
    main, _, unit = trees
    _point(main, unit)
    assert resolve_active_root(unit, SESSION)[0] == unit.resolve()


@pytest.mark.parametrize("raw", ["", "not json", "[]"])
def test_an_unreadable_pointer_counts_as_no_pointer(trees, raw):
    main, campaign, unit = trees
    d = main / ".shipwright/iterate_active"
    d.mkdir(parents=True)
    (d / f"{sanitize_run_id_for_filename(SESSION)}.json").write_text(raw, encoding="utf-8")
    assert resolve_active_root(campaign, SESSION)[0] == campaign


@pytest.mark.parametrize("raw", ['{"worktree_path": 5, "session_id": "%s"}' % SESSION, '{"worktree_path": "", "session_id": "%s"}' % SESSION,
                                 '{"session_id": "%s"}' % SESSION, '{"worktree_path": "x"}'])
def test_a_pointer_without_a_usable_path_or_owner_records_nothing(trees, raw):
    main, campaign, unit = trees
    d = main / ".shipwright/iterate_active"
    d.mkdir(parents=True)
    (d / f"{sanitize_run_id_for_filename(SESSION)}.json").write_text(raw, encoding="utf-8")
    assert resolve_active_root(campaign, SESSION)[0] is None


def test_a_pointer_owned_by_another_session_records_nothing(trees):
    main, campaign, unit = trees
    _point(main, unit, owner="someone-else")
    assert resolve_active_root(campaign, SESSION)[0] is None


def test_a_stale_foreign_or_unlinked_pointer_writes_to_neither_tree(trees, tmp_path):
    main, campaign, unit = trees
    put(campaign, intent(CAP1))              # the cwd tree HAS an intent: a silent fallback would write there
    plain_dir = main / ".worktrees/plain"    # under .worktrees, has a .git DIRECTORY, no back-link to the main repo
    (plain_dir / ".git").mkdir(parents=True)
    (plain_dir / ".shipwright/planning").mkdir(parents=True)
    put(plain_dir, intent(CAP1))
    for target in (_plain(tmp_path / "elsewhere"), main / ".worktrees/gone", plain_dir):
        _point(main, target)
        assert resolve_active_root(campaign, SESSION)[0] is None
        hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=intent(CAP1)))
        assert drops(campaign) == {} and drops(main) == {} and drops(plain_dir) == {}


def test_a_pointer_to_a_run_without_an_intent_yet_resolves_to_that_run_not_the_asking_tree(trees):
    main, campaign, unit = trees
    other = _worktree(main, "other-run", with_intent=False)
    put(campaign, intent(CAP1))
    _point(main, other)
    assert resolve_active_root(campaign, SESSION)[0] == other.resolve()          # no silent reroute to the asking tree


def test_no_session_id_means_the_cwd_tree(trees):
    main, campaign, unit = trees
    _point(main, unit, session="")
    assert resolve_active_root(campaign, "")[0] == campaign


def test_a_unit_of_a_wave_is_never_redirected_to_a_sibling_unit_that_wrote_the_shared_pointer(trees):
    main, _, unit = trees
    sibling = _worktree(main, "campaign-x--U3")
    _point(main, sibling)                                      # one session, one pointer file: the sibling wrote last
    hook.handle_payload(payload("PostToolUse", unit, session=SESSION, text=intent(CAP1)))
    assert len(drops(unit)) == 1 and drops(sibling) == {}      # the asking unit keeps its own record


def test_a_wave_caller_that_is_no_unit_records_nothing_when_the_pointer_cannot_be_tied_to_it(trees, monkeypatch):
    main, campaign, unit = trees
    _point(main, unit)
    monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", "__campaign_wave__")
    assert resolve_active_root(campaign, SESSION)[0] is None


def test_a_stale_sibling_pointer_does_not_swallow_a_units_own_answer(trees):
    main, _, unit = trees
    gone = main / ".worktrees/campaign-x--U9"      # the sibling's worktree no longer exists
    _point(main, gone)
    assert resolve_active_root(unit, SESSION)[0] == unit.resolve()


def test_a_relative_gitdir_link_is_read_against_the_worktree_not_the_process_cwd(trees, tmp_path, monkeypatch):
    main, campaign, unit = trees
    (campaign / ".git").write_text("gitdir: ../../.git/worktrees/campaign-x\n", encoding="utf-8")      # the ASKING tree has a relative link
    _point(main, unit)
    monkeypatch.chdir(tmp_path)                                  # the process runs somewhere else
    assert resolve_active_root(campaign, SESSION)[0] == unit.resolve()      # the old reading resolved against the process cwd and fell back to the asking tree


def test_a_relative_worktree_path_in_the_pointer_is_read_against_the_main_checkout(trees):
    main, campaign, unit = trees
    _point(main, Path(".worktrees") / "campaign-x--U2b")
    assert resolve_active_root(campaign, SESSION)[0] == unit.resolve()


def test_the_hook_says_so_when_the_pointed_tree_has_no_intent_and_stays_quiet_for_other_questions(trees, capsys):
    main, campaign, unit = trees
    other = _worktree(main, "campaign-x--U9", with_intent=False)
    put(campaign, intent(CAP1))
    _point(main, other)
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=intent(CAP1)))
    assert "has no intent.md" in capsys.readouterr().err and drops(campaign) == {}
    _point(main, main / ".worktrees/gone")
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=intent(CAP1)))
    assert "not a linked worktree" in capsys.readouterr().err
    (campaign / ".shipwright/planning/intent.md").unlink()                      # no intent here: an ordinary question
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=intent(CAP1)))
    assert capsys.readouterr().err == ""


# ---------------------------------------------------------------------------- U2b-2: every refusal names its reason
def test_a_pointer_to_the_main_checkout_is_refused_with_a_named_reason(trees):
    main, campaign, _unit = trees
    _point(main, main)
    root, why = resolve_active_root(campaign, SESSION)
    assert root is None and "main checkout" in why


def test_a_pointer_left_after_a_finished_run_is_refused_and_a_running_one_is_not(trees):
    main, campaign, unit = trees
    d = main / ".shipwright/iterate_active"
    d.mkdir(parents=True, exist_ok=True)
    pointer = d / f"{sanitize_run_id_for_filename(SESSION)}.json"
    pointer.write_text(json.dumps({"worktree_path": str(unit), "session_id": SESSION, "run_id": "iterate-2026-12-03-x"}), encoding="utf-8")
    assert resolve_active_root(campaign, SESSION) == (unit.resolve(), "run pointer")          # the run is still going: no entry yet
    entry = entry_file_for(unit, "iterate-2026-12-03-x")
    entry.parent.mkdir(parents=True)
    entry.write_text("{}", encoding="utf-8")                                                   # F5c wrote the run's iterate entry: it is over
    root, why = resolve_active_root(campaign, SESSION)
    assert root is None and "finished run" in why and "iterate-2026-12-03-x" in why


def test_the_hook_prints_the_named_reason_and_records_nothing_for_a_refused_pointer(trees, capsys):
    main, campaign, _unit = trees
    put(campaign, intent(CAP1))
    _point(main, main)
    hook.handle_payload(payload("PostToolUse", campaign, session=SESSION, text=intent(CAP1)))
    assert "names the main checkout" in capsys.readouterr().err and drops(campaign) == {} and drops(main) == {}


def test_the_pointer_must_name_this_session_as_its_owner_with_a_named_reason(trees):
    main, campaign, unit = trees
    _point(main, unit, owner="another-session")
    root, why = resolve_active_root(campaign, SESSION)
    assert root is None and "names another session" in why


def test_a_pointer_without_a_run_id_cannot_be_called_finished_and_stays_accepted(trees):
    main, campaign, unit = trees
    _point(main, unit)                                    # the writer always sets run_id; a pointer without one has no run to be finished
    assert resolve_active_root(campaign, SESSION)[0] == unit.resolve()
