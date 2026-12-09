"""Tests for the canonical shared/scripts/hooks/capture_session_id.py.

This hook replaces the 8 per-plugin duplicates that used to live in
plugins/*/scripts/hooks/. All plugin hooks.json files reference this
single script now.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

CAPTURE_SCRIPT = str(
    Path(__file__).resolve().parent.parent / "scripts" / "hooks" / "capture_session_id.py"
)


def _run(payload: str, **env) -> subprocess.CompletedProcess:
    """Run the hook with the given stdin payload and env overrides."""
    import os
    merged_env = {**os.environ, **env}
    return subprocess.run(
        [sys.executable, CAPTURE_SCRIPT],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=merged_env,
    )


def test_outputs_session_id_and_plugin_root(monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/plugin/root")

    result = _run(json.dumps({"session_id": "test-session-abc"}))

    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_SESSION_ID=test-session-abc" in context
    assert "SHIPWRIGHT_PLUGIN_ROOT=/fake/plugin/root" in context
    # No upstream references — confirms we're not pulling in deep-project vars
    assert "DEEP_" not in context


def test_outputs_plugin_root_from_codex_native_var(monkeypatch):
    """M2: PLUGIN_ROOT (Codex's own native variable) must resolve too, not
    just CLAUDE_PLUGIN_ROOT — this is the SessionStart hook that actually
    derives SHIPWRIGHT_PLUGIN_ROOT for everything downstream."""
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_PLUGIN_ROOT", raising=False)
    monkeypatch.delenv("CLAUDE_PLUGIN_ROOT", raising=False)
    monkeypatch.setenv("PLUGIN_ROOT", "/codex/plugin/root")

    result = _run(json.dumps({"session_id": "test-session-abc"}))
    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_PLUGIN_ROOT=/codex/plugin/root" in context


def test_outputs_project_root(monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/plugin/root")

    result = _run(json.dumps({"session_id": "test-session-abc"}))
    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_PROJECT_ROOT=" in context


def test_emits_loop_vars_when_set(monkeypatch):
    """Loop env vars (ROOT_SESSION_ID, LOOP_ID, LOOP_UNIT_ID) must propagate."""
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/root")
    monkeypatch.setenv("SHIPWRIGHT_ROOT_SESSION_ID", "root-sess-123")
    monkeypatch.setenv("SHIPWRIGHT_LOOP_ID", "loop-abc")
    monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", "01-models")

    result = _run(json.dumps({"session_id": "sess-xyz"}))
    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_ROOT_SESSION_ID=root-sess-123" in context
    assert "SHIPWRIGHT_LOOP_ID=loop-abc" in context
    assert "SHIPWRIGHT_LOOP_UNIT_ID=01-models" in context


def test_omits_loop_vars_when_unset(monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_ROOT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_LOOP_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/root")

    result = _run(json.dumps({"session_id": "sess-xyz"}))
    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_ROOT_SESSION_ID" not in context
    assert "SHIPWRIGHT_LOOP_ID" not in context
    assert "SHIPWRIGHT_LOOP_UNIT_ID" not in context


def test_no_session_id_no_output():
    """Empty payload → no output."""
    result = _run("{}")
    assert result.stdout.strip() == ""


def test_invalid_json_no_crash():
    """Invalid JSON → exit 0, no output (hooks must never fail)."""
    result = _run("not json")
    assert result.returncode == 0


def test_existing_matching_session_id_omits_reassignment(monkeypatch):
    """If SHIPWRIGHT_SESSION_ID already matches, do not re-emit it (noise)."""
    monkeypatch.setenv("SHIPWRIGHT_SESSION_ID", "already-set")
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/root")

    result = _run(json.dumps({"session_id": "already-set"}))
    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_SESSION_ID" not in context
    # Other context still emitted
    assert "SHIPWRIGHT_PLUGIN_ROOT=/fake/root" in context


def test_resolve_project_root_via_subdirectory(monkeypatch, tmp_path):
    """When cwd has no marker but exactly one child does, project root
    should resolve to that child (monorepo subdirectory support)."""
    child = tmp_path / "app"
    child.mkdir()
    (child / "shipwright_run_config.json").write_text("{}", encoding="utf-8")

    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_PROJECT_ROOT", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/root")
    monkeypatch.chdir(tmp_path)

    result = _run(json.dumps({"session_id": "root-resolve-test"}))
    output = json.loads(result.stdout)
    context = output["hookSpecificOutput"]["additionalContext"]

    project_root_line = [
        line for line in context.split("\n") if line.startswith("SHIPWRIGHT_PROJECT_ROOT=")
    ][0]
    assert str(child) in project_root_line


# --- Phase-Quality block dedup (once per SessionStart event) ------------------

_PQ_MARKER = "[Shipwright Phase-Quality]"


def _write_findings(project_root: Path) -> None:
    """Minimal findings digest (one Tier-1 FAIL, C1) at the SSoT path.

    Follows ``phase_quality.SUMMARY_PATH`` — relocated under the gitignored
    FINDING_DIR in iterate-2026-06-09 — so it stays in sync with the consumer.
    """
    from lib.phase_quality import SUMMARY_PATH
    path = project_root / SUMMARY_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "## iterate — run-123\n- open FAILs:\n  - **C1** no phase_completed for x\n",
        encoding="utf-8",
    )


def _ctx(result: subprocess.CompletedProcess) -> str:
    return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]


def _phase_quality_env(monkeypatch, tmp_path) -> None:
    (tmp_path / "shipwright_run_config.json").write_text("{}", encoding="utf-8")
    _write_findings(tmp_path)
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_PHASE_QUALITY_MODE", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/fake/root")
    monkeypatch.setenv("SHIPWRIGHT_PROJECT_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)


def test_phase_quality_block_emitted_then_deduped(monkeypatch, tmp_path):
    """First invocation of an event emits the block; the next one skips it."""
    _phase_quality_env(monkeypatch, tmp_path)
    first = _run(json.dumps({"session_id": "dedup-sess", "source": "startup"}))
    assert _PQ_MARKER in _ctx(first)
    second = _run(json.dumps({"session_id": "dedup-sess", "source": "startup"}))
    ctx2 = _ctx(second)
    assert _PQ_MARKER not in ctx2
    # AC-4: env context is NOT gated by the dedup — still emitted.
    assert "SHIPWRIGHT_PROJECT_ROOT=" in ctx2


def test_phase_quality_block_suppressed_in_audit_only(monkeypatch, tmp_path):
    """audit_only opt-out still suppresses the block (and claims nothing)."""
    _phase_quality_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SHIPWRIGHT_PHASE_QUALITY_MODE", "audit_only")
    ctx = _ctx(_run(json.dumps({"session_id": "ao-sess"})))
    assert _PQ_MARKER not in ctx
    assert not (tmp_path / ".shipwright" / ".cache").exists()


def test_phase_quality_block_re_emits_for_new_session(monkeypatch, tmp_path):
    """A different session id is a different event → independent claim."""
    _phase_quality_env(monkeypatch, tmp_path)
    assert _PQ_MARKER in _ctx(_run(json.dumps({"session_id": "sess-A"})))
    assert _PQ_MARKER in _ctx(_run(json.dumps({"session_id": "sess-B"})))


def test_phase_quality_block_re_emits_after_ttl(monkeypatch, tmp_path):
    """A later SessionStart (TTL-expired claim) re-claims and re-emits."""
    _phase_quality_env(monkeypatch, tmp_path)
    assert _PQ_MARKER in _ctx(_run(json.dumps({"session_id": "ttl-sess"})))
    claim = tmp_path / ".shipwright" / ".cache" / "sessionstart-ttl-sess.claim"
    assert claim.exists()
    old = time.time() - 120
    os.utime(claim, (old, old))
    assert _PQ_MARKER in _ctx(_run(json.dumps({"session_id": "ttl-sess"})))


@pytest.mark.covers("FR-01.11/AC140")
@pytest.mark.parametrize("root,name", [
    ("/cache/shipwright/shipwright-design/0.2.1", "shipwright-design"),
    ("/repo/plugins/shipwright-compliance", "shipwright-compliance"),
])
def test_plugin_root_line_names_its_plugin(monkeypatch, root, name):
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_PLUGIN_ROOT", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", root)

    result = _run(json.dumps({"session_id": "s-1"}))
    context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    assert f"SHIPWRIGHT_PLUGIN_ROOT={root} (install folder of {name})" in context.splitlines()


@pytest.mark.covers("FR-01.11/AC140")
def test_plugin_root_line_without_a_plugin_folder_stays_unlabelled(monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
    monkeypatch.delenv("SHIPWRIGHT_PLUGIN_ROOT", raising=False)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", "/bundle/root")

    result = _run(json.dumps({"session_id": "s-1"}))
    context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    assert "SHIPWRIGHT_PLUGIN_ROOT=/bundle/root" in context.splitlines()
