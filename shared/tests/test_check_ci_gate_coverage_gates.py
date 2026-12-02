"""Tests for the CI gate-coverage guard (``check_ci_gate_coverage.py``): gate integrity.

Split out of ``test_check_ci_gate_coverage.py`` (bloat hygiene); the tests are
unchanged. These pin AC4 (the security findings-gate and the prompt-risks gate
stay fail-closed), AC5 (the launch-gate registry) and the diff-coverage hard flip.
"""

from __future__ import annotations

import pytest

from lib.ci_gate_allowlist import LOOSE_GATE_ALLOWLIST
from tools.check_ci_gate_coverage import (
    Step,
    check_security_findings_gate,
    launch_gates,
)


def _step(*, workflow="ci.yml", job="checks", name="", run="", uses="", coe=False):
    return Step(workflow=workflow, job=job, name=name, run=run, uses=uses,
                continue_on_error=coe)


# --------------------------------------------------------------------------- #
# AC4 — security findings-gate integrity
# --------------------------------------------------------------------------- #
class TestSecurityFindingsGate:
    def test_silent_default_gate_is_flagged(self):
        steps = [_step(workflow="security.yml", name="Check for critical findings",
                       run="critical=$(jq '.' findings.json 2>/dev/null || echo 0)")]
        assert len(check_security_findings_gate(steps)) == 1

    def test_fail_closed_gate_is_ok(self):
        run = (
            "if [ ! -f findings.json ]; then echo missing; exit 1; fi\n"
            "critical=$(jq '.' findings.json)"
        )
        steps = [_step(workflow="security.yml", name="Check for critical findings", run=run)]
        assert check_security_findings_gate(steps) == []

    def test_absent_gate_step_is_flagged(self):
        assert len(check_security_findings_gate([])) == 1

    def test_warning_only_missing_branch_is_flagged(self):
        # Regression M1: a missing-file branch that only WARNS (no exit) while
        # the count silently defaults to 0 must still be flagged.
        run = (
            "if [ ! -f findings.json ]; then echo '::warning::missing'; fi\n"
            "critical=$(jq '.' findings.json 2>/dev/null || echo 0)\n"
            "if [ \"$critical\" -gt 0 ]; then exit 1; fi"
        )
        steps = [_step(workflow="security.yml", name="Check for critical findings", run=run)]
        assert len(check_security_findings_gate(steps)) == 1

    def test_test_dash_f_form_is_ok(self):
        run = (
            "if ! test -f findings.json; then echo missing; exit 1; fi\n"
            "critical=$(jq '.' findings.json)"
        )
        steps = [_step(workflow="security.yml", name="Check for critical findings", run=run)]
        assert check_security_findings_gate(steps) == []


@pytest.mark.covers("FR-01.07/AC20")
class TestPromptRisksGate:
    """The guard holds the gate to a fail-closed standard for prompt_risks.json too."""

    _FINDINGS_OK = "if [ ! -f findings.json ]; then echo missing; exit 1; fi\n"

    def _problems(self, run: str) -> list[str]:
        steps = [_step(workflow="security.yml", name="Check for critical findings", run=run)]
        return check_security_findings_gate(steps)

    def test_warning_only_absent_branch_is_flagged(self):
        run = self._FINDINGS_OK + (
            "if [ ! -f prompt_risks.json ]; then\n"
            "  echo '::warning::absent; treating as 0'\n"
            "else\n"
            "  jq '.' prompt_risks.json\n"
            "fi\n"
        )
        problems = self._problems(run)
        assert len(problems) == 1 and "prompt_risks.json" in problems[0]

    def test_empty_file_guard_coupled_to_exit_is_ok(self):
        run = self._FINDINGS_OK + (
            "if [ ! -s prompt_risks.json ]; then echo empty; exit 1; fi\n"
            "jq '.' prompt_risks.json\n"
        )
        assert self._problems(run) == []

    def test_guard_present_but_silent_count_fallback_is_flagged(self):
        run = self._FINDINGS_OK + (
            "if [ ! -s prompt_risks.json ]; then echo empty; exit 1; fi\n"
            "prompt_critical=$(jq '.findings | length' prompt_risks.json 2>/dev/null || echo 0)\n"
        )
        problems = self._problems(run)
        assert len(problems) == 1 and "silent fallback" in problems[0]

    def test_gate_that_never_reads_the_report_is_not_asked_for_a_guard(self):
        assert self._problems(self._FINDINGS_OK + "jq '.' findings.json\n") == []

    def test_live_security_workflow_passes(self):
        from pathlib import Path

        from tools.check_ci_gate_coverage import parse_workflows

        root = Path(__file__).resolve().parents[2]
        assert check_security_findings_gate(parse_workflows(root)) == []


# --------------------------------------------------------------------------- #
# AC5 — launch-gate registry
# --------------------------------------------------------------------------- #
class TestLaunchGates:
    def test_codeql_analyze_tracked_as_launch_gate(self):
        gates = launch_gates(LOOSE_GATE_ALLOWLIST)
        assert any(
            e.workflow == "codeql.yml" and "analy" in e.step.lower()
            for e in gates
        ), "CodeQL analyze must be tracked as a public-launch gate"

    def test_every_launch_gate_has_a_reason(self):
        for e in launch_gates(LOOSE_GATE_ALLOWLIST):
            assert e.reason.strip(), f"launch gate {e.step!r} has no reason"


# --------------------------------------------------------------------------- #
# Diff-coverage roadmap Phase 4 — HARD FLIP: the diff-coverage step dropped
# continue-on-error and its ci_gate_allowlist entry, so it now HARD-blocks an
# under-tested PR. The step must NOT be allowlisted any more (a stale entry would
# fail the guard's own stale-entry check), and the guard's reverse-drift check
# now enforces it stays gating.
# --------------------------------------------------------------------------- #
class TestDiffCoverageHardGate:
    def test_diff_cover_step_is_NOT_allowlisted(self):
        # Regression guard for the hard flip: re-adding a warn-only allowlist
        # entry here (without also re-adding continue-on-error to a now-hardened
        # step) would be a stale entry — and re-introducing warn-only silently is
        # exactly what the flip forbids.
        entries = [
            e for e in LOOSE_GATE_ALLOWLIST
            if e.workflow == "ci.yml" and "diff coverage" in e.step.lower()
        ]
        assert entries == [], (
            "the diff-coverage step is a HARD gate now — it must carry NO "
            f"ci_gate_allowlist entry, found: {[e.step for e in entries]}")
