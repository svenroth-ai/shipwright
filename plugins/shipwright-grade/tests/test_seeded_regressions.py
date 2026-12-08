"""Four seeded regressions of FR-01.18, each caught by an L2 oracle (programme P8, unit dfp-grade Tz).

A regression is seeded into the SHIPPED library inside the replay's own process: a generated launcher
patches one function and then hands over to the golden launcher, so the scenario runs the real command
with one fault in it. Each case asserts which oracle check fired (its message, or its judge and line),
so a crash or an unrelated refusal cannot count as "caught". A scenario that still passes would mean
its oracle has a hole.
"""

from __future__ import annotations

import pytest
from golden import GOLDEN_DIR, PLUGIN_ROOT, driver_replay, oracle
from golden.scenarios import SCENARIOS, play

_LAUNCHER = """\
import sys
sys.path[:0] = [{tests!r}, {lib!r}]
{seed}
from golden import launcher
raise SystemExit(launcher.main(sys.argv[1:]))
"""

# AC08: the second consent is no longer needed for a private repository.
ONE_CONSENT_IS_ENOUGH = """\
import network_policy
real = network_policy.resolve_network_policy
network_policy.resolve_network_policy = lambda **kw: real(**{**kw, "allow_private": True})
"""

# AC01: grading leaves a file behind in the graded repository.
WRITES_INTO_THE_TARGET = """\
import repo_context
real = repo_context.RepoContext.__init__
def writing(self, target, *args, **kwargs):
    real(self, target, *args, **kwargs)
    (target.local_path / "grade-notes.txt").write_text("graded", encoding="utf-8")
repo_context.RepoContext.__init__ = writing
"""

# AC06: the missing change-reconciliation control no longer caps a cold grade.
NO_CAP_FOR_A_MISSING_CONTROL = """\
import dataclasses
import grade_inputs_projector as projector
real = projector.project_inputs
def uncapped(*args, **kwargs):
    inputs, extras = real(*args, **kwargs)
    return dataclasses.replace(inputs, expected_dimensions=()), extras
projector.project_inputs = uncapped
"""

# AC09: the text reports stop saying that product intent does not apply.
INTENT_NOT_SAID = """\
import intent_note
assert callable(intent_note.intent_note)  # a renamed function must not turn the seed into a no-op
intent_note.intent_note = lambda path: None
"""


def _judge_seeded(sid: str, seed: str, tmp_path, monkeypatch) -> None:
    launcher = tmp_path / "seeded_launcher.py"
    launcher.write_text(_LAUNCHER.format(
        tests=str(GOLDEN_DIR.parent), lib=str(PLUGIN_ROOT / "scripts" / "lib"), seed=seed), encoding="utf-8")
    monkeypatch.setattr(driver_replay, "_LAUNCHER", launcher)
    results = play(SCENARIOS[sid], tmp_path / "world").results
    oracle.judge(sid, SCENARIOS[sid].acs, results)


@pytest.mark.covers("FR-01.18")
@pytest.mark.parametrize("sid", ["S1", "S5"])
def test_the_seeding_launcher_alone_changes_nothing(sid, tmp_path, monkeypatch):
    _judge_seeded(sid, "", tmp_path, monkeypatch)


@pytest.mark.covers("FR-01.18/AC08")
def test_a_private_repository_enriched_after_one_consent_is_caught(tmp_path, monkeypatch):
    with pytest.raises(AssertionError, match=r"^one-consent: \["):
        _judge_seeded("S5", ONE_CONSENT_IS_ENOUGH, tmp_path, monkeypatch)


@pytest.mark.covers("FR-01.18/AC01")
def test_a_grade_that_writes_into_the_graded_repository_is_caught(tmp_path, monkeypatch):
    with pytest.raises(AssertionError, match="a graded repository changed"):
        _judge_seeded("S1", WRITES_INTO_THE_TARGET, tmp_path, monkeypatch)


@pytest.mark.covers("FR-01.18/AC06")
def test_a_cold_grade_that_is_no_longer_capped_is_caught(tmp_path, monkeypatch):
    with pytest.raises(AssertionError) as caught:
        _judge_seeded("S1", NO_CAP_FOR_A_MISSING_CONTROL, tmp_path, monkeypatch)
    # this judge's asserts carry no message: name the judge and the line that fired
    failed = caught.traceback[-1]
    assert failed.name == "ac06_missing_control_caps_the_headline"
    assert '("B", 89.0)' in str(failed.statement)


@pytest.mark.covers("FR-01.18/AC09")
def test_a_report_that_stops_saying_intent_does_not_apply_is_caught(tmp_path, monkeypatch):
    with pytest.raises(AssertionError, match=r"^terminal") as caught:
        _judge_seeded("S1", INTENT_NOT_SAID, tmp_path, monkeypatch)
    assert caught.traceback[-1].name == "ac09_intent_is_said_and_never_scored"
