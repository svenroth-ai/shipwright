"""``conversion_panel.py``: the commands, the authorization read from the main branch and the ledger (campaign dfp-binding, G12). Fake transport only."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_panel as cli  # noqa: E402
from conversion_panel_helpers import DEFINITION, ID, Fake, repo  # noqa: E402
from lib import conversion_panel_auth as auth  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC110")
T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
AUTH = f"{T0}/panel_authorization.json"
IDENT = "abc123def4567890"


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.org", *args], capture_output=True, text=True, check=True)
    return done.stdout


def grant(**over) -> dict:
    return {"version": 1, "repo": IDENT, "routes": {"gpt": ["codex", "openrouter"], "glm": ["openrouter"]}, "payload_class": auth.PAYLOAD_CLASS, "call_budget": 6,
            "expires": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(), "confirmed_by": "the operator", "external": "yes", **over}


def project(tmp_path, authorization: dict | None = None, on_main: bool = True) -> Path:
    root = repo(tmp_path)
    findings = root / DEFINITION["findings_file"]
    findings.parent.mkdir(parents=True, exist_ok=True)
    findings.write_text("# Findings\n", encoding="utf-8")
    (root / "def.json").write_text(json.dumps(DEFINITION), encoding="utf-8")
    (root / T0).mkdir(parents=True, exist_ok=True)
    if authorization is not None:
        (root / AUTH).write_text(json.dumps(authorization), encoding="utf-8")
    git(root, "init", "-q", "-b", "work")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    if on_main:
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return root


def run(root: Path, *args: str, transport=None, identity: str | None = IDENT, commit_ledger: bool = True):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main([*args, "--definition", str(root / "def.json"), "--repo-root", str(root)], transport=transport, identity=identity, commit_ledger=commit_ledger)
    return rc, out.getvalue(), err.getvalue()


def flow(root: Path, transport, extra=()):
    assert run(root, "prepare")[0] == 0
    rep = root / "replies"
    rep.mkdir(exist_ok=True)
    (rep / reply_name(root)).write_text(json.dumps({"disposition": "remove", "reason": "r", "needs_promise": False}), encoding="utf-8")
    assert run(root, "internal", "--replies", str(rep))[0] == 0
    return run(root, "external", *extra, transport=transport, commit_ledger=False)


def reply_name(root: Path) -> str:
    c = record(root)["candidates"][ID]
    return f"{c['id']}.{c['dossier'][:16]}.json"


def record(root: Path) -> dict:
    return json.loads((root / T0 / "panel.json").read_text(encoding="utf-8"))


def test_the_full_flow_with_a_committed_authorization_resolves_a_unanimous_remove(tmp_path):
    root = project(tmp_path, grant())
    fake = Fake()
    assert flow(root, fake)[0] == 0 and len(fake.calls) == 2
    rc, out, _ = run(root, "finish", "--json")
    assert rc == 0 and json.loads(out)["remove"] == 1
    assert record(root)["resolved"][ID]["outcome"] == "remove" and run(root, "check")[0] == 0
    assert run(root, "internal", "--replies", str(root / "replies"))[0] == 2   # sealed: a late answer is refused


@pytest.mark.parametrize("make_auth, on_main", [
    (None, True), (grant(external="no"), True), (grant(repo="0000000000000000"), True), (grant(expires="2020-01-01T00:00:00+00:00"), True),
    (grant(call_budget=-1), True), (grant(payload_class="whole-repository"), True), (grant(routes={"gpt": ["claude"], "glm": ["openrouter"]}), True),
    (grant(confirmed_by=""), True), ({**grant(), "extra": 1}, True), (grant(), False)])
def test_a_missing_no_wrong_or_expired_authorization_makes_zero_outbound_calls(tmp_path, make_auth, on_main):
    root = project(tmp_path, make_auth, on_main)
    fake = Fake()
    rc, out, _ = flow(root, fake)
    assert rc == 0 and fake.calls == [] and "external voices off" in out
    run(root, "finish")
    assert record(root)["resolved"][ID]["cause"] == "authorization_off"


def test_an_authorization_added_only_on_the_branch_is_never_read(tmp_path):
    root = project(tmp_path, None)
    (root / AUTH).write_text(json.dumps(grant()), encoding="utf-8")   # written in the checkout, not committed on origin/main
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "grant myself")
    fake = Fake()
    assert flow(root, fake)[0] == 0 and fake.calls == []
    assert run(root, "check")[0] == 1 and "cannot change its own right" in run(root, "check")[1]   # and the checker names the edit


def test_the_checker_passes_when_the_branch_leaves_the_authorization_alone(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0 and run(root, "check")[0] == 0


def test_the_ledger_is_committed_before_the_call_and_a_fresh_worktree_sees_it(tmp_path):
    root = project(tmp_path, grant(call_budget=2))
    seen = []

    def spy(voice, system, user):   # at the moment of the call the reservation is already committed
        seen.append(git(root, "show", f"HEAD:{T0}/panel_ledger.json"))
        return {"status": "success", "feedback": json.dumps({"disposition": "remove", "reason": "r", "needs_promise": False}), "route": "openrouter",
                "model": "z-ai/glm-5.3" if voice == "glm" else "openai/gpt-6.2-sol"}
    assert run(root, "prepare")[0] == 0
    assert run(root, "external", transport=spy)[0] == 0
    assert len(seen) == 2 and '"voice": "gpt"' in seen[0] and '"voice": "glm"' not in seen[0] and '"voice": "glm"' in seen[1]
    git(root, "commit", "-q", "--allow-empty", "-m", "x")
    assert len(json.loads(git(root, "show", f"HEAD:{T0}/panel_ledger.json"))) == 2
    entries = json.loads(git(root, "show", f"HEAD:{T0}/panel_ledger.json"))
    assert {e["authorization_commit"] for e in entries} == {git(root, "rev-parse", "origin/main").strip()} and all(e["screen"] == [] for e in entries)   # who allowed it, what the screen found


def test_prepare_with_no_candidates_writes_an_empty_sealable_record(tmp_path):
    root = project(tmp_path, grant())
    (root / "plugins/acme/tests/test_cand_a.py").unlink()
    assert run(root, "prepare", "--json")[0] == 0 and record(root)["candidates"] == {}
    assert run(root, "finish")[0] == 0 and record(root)["sealed_at"]


def test_the_dossiers_command_writes_the_prompt_for_the_internal_voice(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    out = root / "scratch"
    assert run(root, "dossiers", "--out", str(out))[0] == 0
    text = (out / (reply_name(root)[:-5] + ".prompt.txt")).read_text(encoding="utf-8")
    assert "<dossier>" in text and "def test_alone_a" in text and json.loads((out / (reply_name(root)[:-5] + ".dossier.json")).read_text(encoding="utf-8"))["test_id"] == ID


def test_a_changed_tree_refuses_the_dossiers_and_writes_nothing(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    (root / "plugins/acme/tests/test_cand_a.py").write_text("def test_alone_a():\n    assert True\n", encoding="utf-8")
    rc, _o, err = run(root, "dossiers", "--out", str(root / "scratch"))
    assert rc == 2 and "differs from the recorded" in err and not (root / "scratch").exists()


def test_an_unsound_record_makes_the_checker_fail(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    rec = record(root)
    rec["answers"] = [{"voice": "glm", "test": ID, "route": "", "model": "", "at": "x", "dossier": "bad", "verdict": None, "cause": "missing"}]
    (root / T0 / "panel.json").write_text(json.dumps(rec), encoding="utf-8")
    assert run(root, "check")[0] == 2   # panel.load refuses to read an unsound record
