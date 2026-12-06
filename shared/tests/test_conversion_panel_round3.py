"""G12 fix round 1: the GPT voice has no tools, the main ref is the full ref name, a failed panel leaves no trace."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from conversion_panel_helpers import ID, Fake  # noqa: E402
from lib import conversion_panel_auth as auth  # noqa: E402
from lib import conversion_panel_voices as voices  # noqa: E402
from test_conversion_panel_cli import AUTH, T0, git, grant, project, record, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC110")


def test_an_authorization_that_names_the_codex_route_is_refused_and_nothing_is_sent(tmp_path):
    root = project(tmp_path, grant(routes={"gpt": ["codex", "openrouter"], "glm": ["openrouter"]}))
    fake = Fake()
    assert run(root, "prepare")[0] == 0
    rc, out, _ = run(root, "external", transport=fake)
    assert rc == 0 and fake.calls == [] and "Codex route" in out


def test_the_codex_leg_is_never_called_by_the_default_transport(monkeypatch):
    from lib import external_review_default_legs as legs
    monkeypatch.setattr(legs, "review_codex", lambda *a, **k: pytest.fail("the Codex leg has tools and must never be used"))
    monkeypatch.setattr(legs, "review_openrouter", lambda *a, **k: {"status": "error", "reason": "x"})
    assert voices.default_transport({}, {"gpt": ["openrouter"], "glm": ["openrouter"]})("gpt", "s", "u")["route"] == "openrouter"
    assert voices.default_transport({}, {"gpt": ["codex"], "glm": ["openrouter"]})("gpt", "s", "u")["status"] == "skipped"
    assert not voices.MODEL_OK["gpt"].match("codex")


def test_a_local_branch_or_tag_called_origin_main_never_stands_in_for_the_remote_ref(tmp_path):
    root = project(tmp_path, None)   # nothing granted on the remote ref
    (root / AUTH).write_text(json.dumps(grant()), encoding="utf-8")
    git(root, "add", "-f", str(root / AUTH))
    git(root, "commit", "-q", "-m", "grant on the work branch")
    git(root, "branch", "origin/main", "HEAD")   # a local branch with the short name of the remote one
    git(root, "tag", "origin/main", "HEAD")
    assert run(root, "prepare")[0] == 0
    fake = Fake()
    rc, out, _ = run(root, "external", transport=fake)
    assert rc == 0 and fake.calls == [] and "not committed" in out
    assert auth.MAIN_REF == "refs/remotes/origin/main" and auth.touches_authorization(root, T0 + "/" + auth.AUTH_FILE)


def test_the_checker_has_no_flag_that_points_the_base_away_from_main(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    with pytest.raises(SystemExit):
        run(root, "check", "--base", "HEAD")
    assert record(root)["candidates"][ID]

def test_a_reply_with_a_repeated_key_is_not_one_answer():
    from lib import conversion_panel_dossier as doss
    twice = '{"disposition": "keep", "disposition": "remove", "reason": "r", "needs_promise": false}'
    assert doss.parse_verdict(twice)[0] is None
    assert doss.parse_verdict('{"disposition": "remove", "reason": "r", "needs_promise": false}')[0]["disposition"] == "remove"


def test_the_screen_finds_live_payment_keys_and_a_bare_hex_key_under_a_key_name():
    from lib import conversion_panel_dossier as doss
    live = "sk_" + "live_" + "A1b2C3d4E5f6G7h8"
    assert doss.screen(f"k = '{live}'") and doss.screen("rk_" + "live_" + "A1b2C3d4E5f6G7h8")
    assert "hex key under a key or token name" in doss.screen("api_key = " + "0123456789abcdef" * 2) and "hex key under a key or token name" in doss.screen("TOKEN: " + "0123456789abcdef" * 2)
    assert doss.screen("checksum = " + "0123456789abcdef" * 2) == [] and doss.screen("x = 1") == []


def test_the_permission_being_off_does_not_hide_that_a_text_was_screened():
    from lib import conversion_panel_resolve as res
    cand = {"id": "T-01", "eligible": True, "screen": ["email address"]}
    rec = {"candidates": {"t::a": cand}, "answers": []}
    got = res.resolve(rec, {"t::a": {"eligible": True}}, auth_on=False)
    assert got["t::a"]["cause"] == "screen"
    rec["candidates"]["t::a"] = {**cand, "screen": []}
    assert res.resolve(rec, {"t::a": {"eligible": True}}, auth_on=False)["t::a"]["cause"] == "authorization_off"

def test_a_branch_that_adds_another_campaigns_authorization_fails_the_check_and_a_url_password_is_screened(tmp_path):
    from lib import conversion_panel_dossier as doss
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0 and run(root, "check")[0] == 0
    other = root / ".shipwright/planning/campaigns/dfp-other-t0"
    other.mkdir(parents=True)
    (other / "panel_authorization.json").write_text(json.dumps(grant()), encoding="utf-8")
    git(root, "add", "-f", str(other / "panel_authorization.json"))
    git(root, "commit", "-q", "-m", "a grant for another campaign")
    rc, out, _ = run(root, "check")
    assert rc == 1 and "adds or edits a panel_authorization.json" in out
    assert doss.screen('DB_URL = "postgres://admin:S3cretPass@localhost:5432/db"') == ["credentials in a URL"]

def test_the_ledger_commit_needs_no_git_identity_of_the_machine(tmp_path, monkeypatch):
    cfg = tmp_path / "bare.gitconfig"
    cfg.write_text("[user]\n\tuseConfigOnly = true\n", encoding="utf-8")   # a runner with no user.name and no user.email, and git may not guess one
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "EMAIL"):
        monkeypatch.delenv(name, raising=False)
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    rc, out, err = run(root, "external", transport=Fake())
    assert rc == 0, err
    assert "chore(panel): reserve call" in git(root, "log", "-1", "--format=%s")
    assert git(root, "log", "-1", "--format=%an").strip() == "Shipwright panel"
