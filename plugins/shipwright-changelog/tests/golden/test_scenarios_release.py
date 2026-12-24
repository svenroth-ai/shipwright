"""S1, S1t, S2g, S2a, S2u (and S2s, S2m, S2h of AC16): the whole release, driven by the replay (today's prose), asserted by the oracle.

Each test runs its scenario, checks the ACs it names through ``oracle`` and compares the normalized trace with
the committed ``*.trace.json``. A difference is a change of behaviour: regenerate on purpose (see ``scenario_core``).
"""

from __future__ import annotations

import pytest

from .scenario_core import verify
from .scenarios_release import SCENARIOS

LAYOUTS = pytest.mark.parametrize("layout", ["legacy", "drops"])


@LAYOUTS
@pytest.mark.covers("FR-01.09/AC01", "FR-01.09/AC04")
def test_s1_first_release_with_no_tag_and_an_untracked_events_file(layout, make_project):
    verify(SCENARIOS["S1"], layout, make_project)


@pytest.mark.covers("FR-01.09/AC01")
def test_s1d_a_project_with_no_tracked_decision_directories_cannot_commit_the_release_d21(make_project):
    verify(SCENARIOS["S1d"], "legacy", make_project)


@pytest.mark.covers("FR-01.09/AC01")
def test_s1t_a_tracked_bullet_drop_stops_the_release_before_the_tag(make_project):
    verify(SCENARIOS["S1t"], "legacy", make_project)


@LAYOUTS
@pytest.mark.covers("FR-01.09/AC02", "FR-01.09/AC04", "FR-01.09/AC06")
def test_s2g_feature_and_fix_since_1x_guided(layout, make_project):
    verify(SCENARIOS["S2g"], layout, make_project)


@LAYOUTS
@pytest.mark.covers("FR-01.09/AC02", "FR-01.09/AC04", "FR-01.09/AC06")
def test_s2a_feature_and_fix_since_1x_autonomous(layout, make_project):
    verify(SCENARIOS["S2a"], layout, make_project)


@LAYOUTS
@pytest.mark.covers("FR-01.09/AC02", "FR-01.09/AC04", "FR-01.09/AC06")
def test_s2u_feature_and_fix_since_1x_unattended(layout, make_project):
    verify(SCENARIOS["S2u"], layout, make_project)


@pytest.mark.covers("FR-01.09/AC16")
def test_s2s_a_host_that_allows_only_a_squash_gets_a_squash_pinned_to_the_checked_head(make_project):
    verify(SCENARIOS["S2s"], "legacy", make_project)


@pytest.mark.covers("FR-01.09/AC16")
def test_s2m_a_squash_onto_a_base_that_moved_merges_nothing(make_project):
    verify(SCENARIOS["S2m"], "legacy", make_project)


@pytest.mark.covers("FR-01.09/AC16")
def test_s2h_a_commit_pushed_to_the_request_after_the_check_merges_nothing(make_project):
    verify(SCENARIOS["S2h"], "legacy", make_project)


@pytest.mark.covers("FR-01.09/AC17")
def test_s20_an_approved_far_smaller_evidence_document_is_released(make_project):
    verify(SCENARIOS["S20"], "legacy", make_project)


@pytest.mark.covers("FR-01.09/AC18")
def test_s21_the_releases_own_lock_files_do_not_stop_it(make_project):
    verify(SCENARIOS["S21"], "legacy", make_project)
