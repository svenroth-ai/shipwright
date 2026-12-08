"""Tests for estimate_context_pressure.py."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.estimate_context_pressure import estimate_pressure_context_cost

_MODULE = Path(__file__).resolve().parent.parent / "tools" / "estimate_context_pressure.py"


def _write_context_cost_summary(project_root: Path, session_id: str, summary: dict) -> None:
    path = project_root / ".shipwright" / "compliance" / "context-cost" / f"{session_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary), encoding="utf-8")


class TestEstimatePressureContextCost:
    """The on-demand figure: the CURRENT session's measured exchange count,
    at the same thresholds as before."""

    @pytest.mark.covers("FR-01.20/AC05")
    def test_reads_current_session_only_by_env_var(self, tmp_path, monkeypatch):
        # Same session id the writer (track_context_cost.py) would use when
        # its own payload is absent -- SHIPWRIGHT_SESSION_ID, no fallback to
        # a stdin payload this reader never has.
        monkeypatch.setenv("SHIPWRIGHT_SESSION_ID", "sess-current")
        _write_context_cost_summary(
            tmp_path, "sess-current",
            {"calls": 50, "cost_usd": 1.5, "unpriced_calls": 0, "cost_complete": True, "by_phase": {}},
        )
        _write_context_cost_summary(
            tmp_path, "sess-other-session",
            {"calls": 999, "cost_usd": 50.0, "unpriced_calls": 0, "cost_complete": True, "by_phase": {}},
        )

        result = estimate_pressure_context_cost(tmp_path, threshold=120, mode="builder")

        assert result["tool_calls"] == 50  # only the current session's file
        assert result["source"] == "context-cost"
        assert result["cost_usd"] == 1.5
        assert result["recommend_checkpoint"] is False

    def test_above_threshold_recommends_checkpoint(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHIPWRIGHT_SESSION_ID", "sess-current")
        _write_context_cost_summary(
            tmp_path, "sess-current",
            {"calls": 200, "cost_usd": 8.0, "unpriced_calls": 0, "cost_complete": True, "by_phase": {}},
        )

        result = estimate_pressure_context_cost(tmp_path, threshold=120, mode="builder")

        assert result["recommend_checkpoint"] is True

    def test_no_data_yet_is_zero_not_a_crash(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHIPWRIGHT_SESSION_ID", "sess-never-stopped")

        result = estimate_pressure_context_cost(tmp_path, threshold=120, mode="builder")

        assert result["tool_calls"] == 0
        assert result["recommend_checkpoint"] is False
        assert result["no_data"] is True

    def test_incomplete_cost_is_surfaced_not_hidden(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHIPWRIGHT_SESSION_ID", "sess-current")
        _write_context_cost_summary(
            tmp_path, "sess-current",
            {"calls": 10, "cost_usd": 0.2, "unpriced_calls": 1, "cost_complete": False, "by_phase": {}},
        )

        result = estimate_pressure_context_cost(tmp_path, threshold=120, mode="builder")

        assert result["cost_complete"] is False

    def test_no_session_id_at_all_is_no_data_not_a_stray_unknown_file(
        self, tmp_path, monkeypatch
    ):
        # External-review finding: a fixed "unknown" fallback for a missing
        # SHIPWRIGHT_SESSION_ID would pool every such call into one shared
        # file. Even with a stray "unknown.json" left on disk by an
        # unrelated caller, a genuinely absent session id must read back as
        # no-data, never that file's contents.
        monkeypatch.delenv("SHIPWRIGHT_SESSION_ID", raising=False)
        _write_context_cost_summary(
            tmp_path, "unknown",
            {"calls": 999, "cost_usd": 50.0, "unpriced_calls": 0, "cost_complete": True, "by_phase": {}},
        )

        result = estimate_pressure_context_cost(tmp_path, threshold=120, mode="builder")

        assert result["tool_calls"] == 0
        assert result["no_data"] is True


class TestCLI:
    """The one entry point a person or agent invokes: no tool-call count is
    read, and a left-over counter file never pauses anything."""

    def _cli(self, cwd, *args, **env):
        proc = subprocess.run(
            [sys.executable, str(_MODULE), *args],
            capture_output=True, text=True, cwd=cwd,
            env={**os.environ, **env}, check=True,
        )
        return json.loads(proc.stdout)

    @pytest.mark.covers("FR-01.20/AC05")
    def test_default_reads_the_measured_count_at_the_builder_threshold(self, tmp_path):
        _write_context_cost_summary(
            tmp_path, "sess-cli",
            {"calls": 9, "cost_usd": 0.5, "unpriced_calls": 0, "cost_complete": True, "by_phase": {}},
        )
        out = self._cli(tmp_path, SHIPWRIGHT_PROJECT_ROOT=str(tmp_path), SHIPWRIGHT_SESSION_ID="sess-cli")
        assert out["source"] == "context-cost"
        assert out["tool_calls"] == 9
        assert out["threshold"] == 120

    @pytest.mark.covers("FR-01.20/AC05")
    def test_old_counter_call_never_recommends_a_pause(self, tmp_path):
        counter = tmp_path / ".shipwright" / "toolcall_count"
        counter.parent.mkdir(parents=True, exist_ok=True)
        counter.write_text("1153", encoding="utf-8")
        out = self._cli(tmp_path, "--counter-file", str(counter), "--threshold", "120")
        assert out["recommend_checkpoint"] is False
        assert out["source"] == "retired"

    @pytest.mark.covers("FR-01.20/AC05")
    def test_the_old_source_value_still_runs_and_recommends_nothing(self, tmp_path):
        out = self._cli(tmp_path, "--source", "toolcall")
        assert out["recommend_checkpoint"] is False
        assert out["source"] == "retired"
