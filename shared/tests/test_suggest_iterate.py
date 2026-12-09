"""Tests for suggest_iterate.py phase router hook.

Tests the pipeline-status routing: no phase skill is named, the iterate hint stays.
Does NOT test the classify_intent confidence rules (that's tested separately in shipwright-iterate).
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "hooks" / "suggest_iterate.py"

# Import the module directly for unit testing helper functions
sys.path.insert(0, str(HOOK_SCRIPT.parent))
import suggest_iterate
from suggest_iterate import _phase_tasks_progress, handle_in_progress_pipeline


class TestPhaseTasksProgress:
    """``_phase_tasks_progress`` is ``handle_in_progress_pipeline``'s primary
    signal (campaign p4-04-retire-write-once-steps, sub-iterate s3)."""

    def test_malformed_status_does_not_crash(self):
        """A non-string status is neither finished nor absent, so the phase
        reads as CURRENT (not confidently complete) rather than vanishing —
        mirrors shared/scripts/lib/handoff_phase_status.status_of()'s guard
        against an unhashable `x in frozenset` check."""
        run_config = {"phase_tasks": [{"phase": "build", "status": ["done"]}]}
        current, completed = _phase_tasks_progress(run_config)
        assert current == "build"
        assert completed == set()

    def test_backlog_only_phase_counts_as_current(self):
        """A phase whose only phase_tasks[] entry is still queued
        (backlog/awaiting_launch) counts as CURRENT, not merely 'no
        confident signal' — external plan review flagged an earlier version
        that required an ACTIVE status, which would fall back to the
        write-once fields this campaign retires for a run mid-transition
        (successor task planned but not yet claimed) that is otherwise
        perfectly healthy."""
        run_config = {
            "pipeline": ["project", "build"],
            "phase_tasks": [
                {"phase": "project", "status": "done"},
                {"phase": "build", "status": "backlog"},
            ],
        }
        current, completed = _phase_tasks_progress(run_config)
        assert current == "build"
        assert completed == {"project"}

    def test_reaches_classify_for_iterate_when_phase_tasks_says_test_done(self, monkeypatch, tmp_path):
        """Hardens the subprocess-level fallthrough test below (its
        assertion is soft — ``classify_intent``'s own confidence scoring can
        legitimately return None — mirroring the pre-existing sibling test's
        pattern for the same reason). This direct call proves
        ``handle_in_progress_pipeline`` actually REACHES
        ``classify_for_iterate`` when ``phase_tasks[]`` says test is done,
        even though ``completed_steps`` (stale/write-once) is empty — not
        merely that stdout happened to be non-empty (code-review finding,
        campaign p4-04-retire-write-once-steps sub-iterate s3)."""
        calls = []
        monkeypatch.setattr(
            suggest_iterate, "classify_for_iterate",
            lambda prompt, project_root: calls.append((prompt, project_root)) or {"reached": True},
        )
        run_config = {
            "status": "in_progress",
            "current_step": "project",
            "completed_steps": [],
            "phase_tasks": [
                {"phase": "project", "status": "done"},
                {"phase": "design", "status": "done"},
                {"phase": "plan", "status": "done"},
                {"phase": "build", "status": "done"},
                {"phase": "test", "status": "done"},
                {"phase": "changelog", "status": "in_progress"},
            ],
        }
        result = handle_in_progress_pipeline(
            "add a filter for completed tasks in the sidebar", tmp_path, run_config,
        )
        assert calls, "classify_for_iterate was never called"
        assert result == {"reached": True}

    def test_reaches_classify_for_iterate_via_legacy_cutover_when_no_phase_tasks(
        self, monkeypatch, tmp_path,
    ):
        """The one-time legacy cutover (GLM MEDIUM, s5) makes this REACH
        classify_for_iterate for a pre-s5 standalone config with no
        phase_tasks[] at all — without it the post-test fallback is
        permanently dead for that config (nothing left ever seeds
        phase_tasks[] for a run with no more phases)."""
        calls = []
        monkeypatch.setattr(
            suggest_iterate, "classify_for_iterate",
            lambda prompt, project_root: calls.append((prompt, project_root)) or {"reached": True},
        )
        run_config = {
            "status": "in_progress",
            "current_step": "changelog",
            "completed_steps": ["project", "design", "plan", "build", "test"],
        }
        result = handle_in_progress_pipeline(
            "add a filter for completed tasks in the sidebar", tmp_path, run_config,
        )
        assert calls, "classify_for_iterate was never called"
        assert result == {"reached": True}


# --- Integration tests via subprocess ---


class TestHookIntegration:
    """Test the full hook script via subprocess."""

    def _run_hook(self, prompt: str, cwd: str, config: dict | None = None) -> subprocess.CompletedProcess:
        """Run suggest_iterate.py as subprocess with given stdin."""
        if config is not None:
            config_path = Path(cwd) / "shipwright_run_config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")

        stdin_data = json.dumps({"prompt": prompt, "cwd": cwd})
        return subprocess.run(
            [sys.executable, str(HOOK_SCRIPT)],
            input=stdin_data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    @pytest.mark.covers("FR-01.11/AC10")
    def test_no_config_exits_silently(self, tmp_path):
        """AC10: in a directory that is not a Shipwright project, the offer
        stays silent and changes nothing."""
        result = self._run_hook("run tests please", str(tmp_path))
        assert result.returncode == 0
        assert result.stdout.strip() == ""

    def test_slash_command_skipped(self, tmp_path):
        result = self._run_hook("/shipwright-test", str(tmp_path), config={"status": "complete"})
        assert result.returncode == 0
        assert result.stdout.strip() == ""

    def test_short_message_skipped(self, tmp_path):
        result = self._run_hook("hi", str(tmp_path), config={"status": "complete"})
        assert result.returncode == 0
        assert result.stdout.strip() == ""

    def _context(self, result) -> str:
        assert result.returncode == 0
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    @pytest.mark.covers("FR-01.11/AC10")
    def test_completed_pipeline_offers_iterate_for_a_change(self, tmp_path):
        """A change request that also carries a former phase keyword gets the
        iterate hint, never the phase command."""
        context = self._context(self._run_hook(
            "fix the bug where the deploy button crashes on click",
            str(tmp_path), config={"status": "complete"},
        ))
        assert "/shipwright-iterate --type bug" in context
        assert "/shipwright-deploy" not in context

    @pytest.mark.covers("FR-01.11/AC10")
    @pytest.mark.parametrize("prompt", [
        "run the tests again",
        "deploy to production now",
        "the word audit in this request",
        "generate the changelog and release notes",
        "tests nochmal laufen lassen",
    ])
    @pytest.mark.parametrize("config", [
        {"status": "complete"},
        {"status": "in_progress", "current_step": "build"},
        {"status": "in_progress", "completed_steps": ["build", "test"]},
    ])
    def test_phase_words_suggest_no_phase_skill(self, tmp_path, prompt, config):
        result = self._run_hook(prompt, str(tmp_path), config=config)
        assert result.returncode == 0
        assert result.stdout.strip() == ""

    @pytest.mark.covers("FR-01.11/AC10")
    @pytest.mark.parametrize("config", [
        {"status": "in_progress", "current_step": "changelog",
         "completed_steps": ["project", "design", "plan", "build", "test"]},
        # completed_steps is write-once and stale; phase_tasks[] is the signal.
        {"status": "in_progress", "current_step": "project", "completed_steps": [],
         "phase_tasks": [{"phase": "build", "status": "done"},
                         {"phase": "test", "status": "done"},
                         {"phase": "changelog", "status": "in_progress"}]},
    ])
    def test_in_progress_post_test_offers_iterate(self, tmp_path, config):
        context = self._context(self._run_hook(
            "please fix the broken login page", str(tmp_path), config=config,
        ))
        assert "/shipwright-iterate" in context

    @pytest.mark.covers("FR-01.11/AC10")
    def test_in_progress_pre_test_stays_silent(self, tmp_path):
        result = self._run_hook(
            "please fix the broken login page", str(tmp_path),
            config={"status": "in_progress",
                    "completed_steps": ["project", "design", "plan"]},
        )
        assert result.returncode == 0
        assert result.stdout.strip() == ""

    def test_classify_for_iterate_import_path_resolves(self):
        """Regression: classify_for_iterate must find classify_intent.py at repo root.

        Previously used .parent.parent.parent which resolves to shared/, not the
        repo root, silently breaking every iterate fallback via ImportError.
        """
        from suggest_iterate import classify_for_iterate  # noqa: F401
        repo_root = HOOK_SCRIPT.parent.parent.parent.parent
        assert (repo_root / "plugins" / "shipwright-iterate" / "scripts" / "lib" / "classify_intent.py").exists()

    # UserPromptSubmit's hookSpecificOutput MUST carry hookEventName or Claude
    # Code rejects the output (iterate-2026-05-29-fix-suggest-iterate-hookeventname).
    @pytest.mark.covers("FR-01.11/AC10")
    def test_emitted_output_sets_hookeventname(self, tmp_path):
        result = self._run_hook(
            "please fix the broken login page", str(tmp_path), config={"status": "complete"},
        )
        assert result.returncode == 0 and result.stdout.strip()
        hso = json.loads(result.stdout)["hookSpecificOutput"]
        assert hso.get("hookEventName") == "UserPromptSubmit", (
            f"must set hookEventName=UserPromptSubmit; got {hso.get('hookEventName')!r}"
        )
