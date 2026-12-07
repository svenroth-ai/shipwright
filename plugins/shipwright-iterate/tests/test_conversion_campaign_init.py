"""``conversion_campaign.py init``: T0 only, the loop accepts it, the first unit is claimable, the gate hold is set (G6)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "tools"))

import conversion_campaign as cc  # noqa: E402
from _conversion_campaign_helpers import make_repo  # noqa: E402


@pytest.fixture(autouse=True)
def _cluster_report(monkeypatch):
    """The fixture repo has no requirement catalog: inject the cluster report the way the check tests do."""
    import tools.fr_cluster_report as fcr   # shared/scripts is on sys.path once the tool is imported
    monkeypatch.setattr(fcr, "build_report", lambda r: [{"fr": "FR-01.18", "verdict": "no", "ac_count": 8, "reason": "whole"}])


GOLDEN = Path(__file__).resolve().parent / "fixtures" / "conversion_campaign" / "units_grade.json"
LOOP_CLAIM = Path(__file__).resolve().parents[3] / "shared" / "scripts" / "lib" / "loop_claim.py"
SLUG = "dfp-grade"


def _init(root: Path, *extra: str) -> int:
    return cc.main(["init", "grade", "--repo-root", str(root), "--json", *extra])


def _paths(root: Path):
    cdir = root / ".shipwright" / "planning" / "iterate" / "campaigns" / SLUG
    return cdir, root / ".shipwright" / "loop_state.json"


def _loop_claim(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LOOP_CLAIM), *args, "--state", str(root / ".shipwright" / "loop_state.json")],
                          cwd=str(root), capture_output=True, text=True, timeout=120)


@pytest.fixture
def started(tmp_path):
    root = tmp_path / "campaign-dfp-grade"
    make_repo(root, with_remote=True)
    assert _init(root) == 0
    return root


@pytest.mark.covers("FR-01.11/AC81")
def test_init_writes_t0_and_the_panel_unit_and_the_units_list_matches_the_golden(started):
    cdir, state_path = _paths(started)
    units = json.loads((cdir / "UNITS.json").read_text(encoding="utf-8"))
    assert [u["id"] for u in units] == ["T0", "Tq"]
    assert units == json.loads(GOLDEN.read_text(encoding="utf-8"))
    status = json.loads((cdir / "status.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in status["sub_iterates"]] == ["T0", "Tq"] and status["branch_strategy"] == "serial"
    assert sorted(p.name for p in (cdir / "sub-iterates").iterdir()) == ["T0-inventory.md", "Tq-panel.md"]
    assert "Complexity: small" in (cdir / "sub-iterates" / "T0-inventory.md").read_text(encoding="utf-8")   # grade is a thin profile
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [u["id"] for u in state["units"]] == ["T0", "Tq"] and state["kind"] == "sub_iterate" and state["branch_strategy"] == "serial"
    assert state["gate_hold"]["campaign"] == SLUG


@pytest.mark.covers("FR-01.11/AC109")
def test_init_stamps_the_campaign_with_the_binding_version_and_t0_asks_for_binding_json(started):
    cdir, _ = _paths(started)
    assert json.loads((cdir / cc.cunits.BINDING_MARKER).read_text(encoding="utf-8")) == {"binding_version": cc.cunits.BINDING_VERSION}
    scope = json.loads((cdir / "UNITS.json").read_text(encoding="utf-8"))[0]
    assert "conversion_tools.py binding" in scope["scope"] and "binding.json" in scope["scope"] and "five tool outputs" in scope["acceptance_criteria"]


@pytest.mark.covers("FR-01.11/AC81")
def test_the_loop_accepts_the_campaign_and_claims_t0(started):
    r = _loop_claim(started, "next-batch", "--campaign-worktree", str(started), "--max-parallel", "2")
    assert r.returncode == 0, r.stderr
    claimed = json.loads(r.stdout)["claimed"]
    assert [c["id"] for c in claimed] == ["T0"] and claimed[0]["base_branch"] == "origin/main"


@pytest.mark.covers("FR-01.11/AC81")
def test_a_second_init_and_a_blocked_init_write_nothing(started, tmp_path, capsys):
    _, state_path = _paths(started)
    before = state_path.read_text(encoding="utf-8")
    assert _init(started) == 1 and "already exists" in capsys.readouterr().err
    assert state_path.read_text(encoding="utf-8") == before
    blocked = tmp_path / "x" / "campaign-dfp-grade"
    make_repo(blocked, q1=False)
    assert _init(blocked) == 1
    assert not _paths(blocked)[0].exists() and not _paths(blocked)[1].exists()
    capsys.readouterr()
    assert _init(blocked, "--skip", "q1") == 0   # the operator's explicit skip lets it through, and the report says so
    assert json.loads(capsys.readouterr().out)["skipped_checks"] == ["q1"]


@pytest.mark.covers("FR-01.11/AC82")
def test_with_t0_merged_next_batch_holds_instead_of_finishing(started):
    _, state_path = _paths(started)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    for u in state["units"]:   # T0 and the panel unit Tq
        u["status"] = "merged"
    state_path.write_text(json.dumps(state), encoding="utf-8")
    r = _loop_claim(started, "next-batch", "--campaign-worktree", str(started), "--max-parallel", "1")
    assert r.returncode == 7, r.stderr
    out = json.loads(r.stdout)
    assert out["gate_hold"] is True and out["done"] is False and out["campaign"] == SLUG and "age" in out
    # a fresh process sees the same flag (a new session), and a repeated init is refused and leaves the hold's set_at untouched
    assert _init(started) == 1
    assert json.loads(state_path.read_text(encoding="utf-8"))["gate_hold"]["set_at"] == state["gate_hold"]["set_at"]
    assert _loop_claim(started, "next-batch", "--campaign-worktree", str(started), "--max-parallel", "1").returncode == 7


@pytest.mark.covers("FR-01.11/AC81")
def test_init_refuses_a_root_that_is_not_the_campaign_worktree_unless_told(tmp_path, capsys):
    root = tmp_path / "somewhere"
    make_repo(root)
    assert cc.main(["init", "grade", "--repo-root", str(root)]) == 1
    assert "not the campaign worktree campaign-dfp-grade" in capsys.readouterr().err
    assert not _paths(root)[0].exists()
    assert cc.main(["init", "grade", "--repo-root", str(root), "--allow-root", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["loop_id"] == json.loads(_paths(root)[1].read_text(encoding="utf-8"))["loop_id"]


@pytest.mark.covers("FR-01.11/AC81")
def test_t0_outputs_live_on_a_tracked_path_and_a_second_init_names_the_recovery(started, capsys):
    scope = json.loads(GOLDEN.read_text(encoding="utf-8"))[0]["scope"]
    assert ".shipwright/planning/campaigns/dfp-grade-t0/inventory.json" in scope and "iterate/campaigns/dfp-grade/t0" not in scope
    ignored = subprocess.run(["git", "-C", str(Path(__file__).resolve().parents[3]), "check-ignore", "-q",
                              ".shipwright/planning/campaigns/dfp-grade-t0/inventory.json"])
    assert ignored.returncode == 1   # the real .gitignore does not hide it: it reaches T0's PR
    capsys.readouterr()
    assert _init(started) == 1
    assert "gate_hold.py set --state" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC81")
def test_a_part_way_failure_exits_1_and_names_the_recovery(tmp_path, monkeypatch, capsys):
    root = tmp_path / "campaign-dfp-grade"
    make_repo(root)
    monkeypatch.setattr(cc, "_run_loop_init", lambda *a: (1, "boom"))
    assert _init(root) == 1
    err = capsys.readouterr().err
    assert "autonomous_loop init failed" in err and "gate_hold.py set --state" in err and _paths(root)[0].exists()
    other = tmp_path / "x" / "campaign-dfp-grade"
    make_repo(other)
    monkeypatch.setattr(cc, "_run_loop_init", lambda *a: (_ for _ in ()).throw(subprocess.TimeoutExpired("x", 1)))
    assert _init(other) == 1 and "TimeoutExpired" in capsys.readouterr().err
    third = tmp_path / "y" / "campaign-dfp-grade"
    make_repo(third)
    monkeypatch.undo()
    monkeypatch.setattr(cc, "set_hold", lambda *a, **k: (_ for _ in ()).throw(ValueError("no lock")))
    assert _init(third) == 1 and "gate hold could not be set" in capsys.readouterr().err
    assert _paths(third)[1].exists()   # the loop exists: the recovery command in the message applies


@pytest.mark.covers("FR-01.11/AC81")
def test_init_refuses_a_definition_outside_the_repository(tmp_path, capsys):
    root = tmp_path / "campaign-dfp-grade"
    make_repo(root)
    outside = tmp_path / "def.json"
    outside.write_text((root / "plugins/shipwright-grade/conversion_definition.json").read_text(encoding="utf-8"), encoding="utf-8")
    assert cc.main(["init", "grade", "--repo-root", str(root), "--definition", str(outside)]) == 1
    assert "outside the repository" in capsys.readouterr().err and not _paths(root)[0].exists()


@pytest.mark.covers("FR-01.11/AC81")
def test_init_says_which_start_conditions_were_not_verified(tmp_path, capsys):
    root = tmp_path / "campaign-dfp-grade"
    make_repo(root)   # no cache-sync script in the fixture repo: an advisory, not a block
    assert _init(root) == 0
    assert any("cache-sync" in u for u in json.loads(capsys.readouterr().out)["unverified"])


@pytest.mark.covers("FR-01.11/AC81")
def test_a_failing_cluster_report_blocks_init_unless_skipped_on_purpose(tmp_path, monkeypatch, capsys):
    import tools.fr_cluster_report as fcr
    monkeypatch.setattr(fcr, "build_report", lambda r: 1 / 0)
    root = tmp_path / "campaign-dfp-grade"
    make_repo(root)
    assert _init(root) == 1 and not _paths(root)[0].exists()
    assert "could not be built" in capsys.readouterr().out
    assert _init(root, "--skip", "cluster") == 0
