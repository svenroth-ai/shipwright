"""The generated-only carve-out and shared-hook sensitivity (split from ``test_review_record_tier.py``)."""

import pytest

import json

from test_review_record_tier import (  # noqa: E402
    tier,
    PATH,
)


# ---------------------------------------------------------------------------
# classify_generated_only — the "nothing to review" carve-out
# (iterate-2026-09-10-pr-review-generated-only)
# ---------------------------------------------------------------------------

def test_all_generated_paths_classify_true_with_a_naming_reason():
    # `.shipwright/compliance/*` and `.shipwright/agent_docs/iterates/*` are
    # deliberately absent here (iterate-2026-09-12-generated-prefixes-
    # provenance-anchor): both lost skip-safety entirely, so these are the
    # remaining shapes that still carry it (canonical basenames + the
    # anchored changelog-drop shape).
    changed = [
        "shipwright_events.jsonl",
        ".shipwright/triage.jsonl",
        "CHANGELOG-unreleased.d/Fixed/iterate-2026-01-01-x_001.md",
    ]
    all_generated, reason = tier.classify_generated_only(changed)
    assert all_generated is True
    assert reason == "no reviewable content - all 3 paths are generated artifacts"


def test_one_sensitive_path_among_generated_ones_blocks_the_carve_out():
    changed = [
        "shipwright_events.jsonl",
        "CHANGELOG-unreleased.d/Fixed/iterate-2026-01-01-x_001.md",
        ".github/workflows/ci.yml",
    ]
    all_generated, reason = tier.classify_generated_only(changed)
    assert all_generated is False
    assert reason == ""


def test_one_reviewable_source_path_blocks_the_carve_out():
    changed = ["shipwright_events.jsonl", "plugins/shipwright-security/scripts/tools/pr_review.py"]
    all_generated, reason = tier.classify_generated_only(changed)
    assert all_generated is False


def test_empty_or_truncated_changed_paths_never_classify_true():
    assert tier.classify_generated_only([])[0] is False
    assert tier.classify_generated_only(
        ["shipwright_events.jsonl", "sensitive_path_list_truncated"]
    )[0] is False


def test_cli_emits_all_generated_outputs(tmp_path, capsys):
    changed = tmp_path / "changed.txt"
    changed.write_text(
        "shipwright_events.jsonl\n"
        "CHANGELOG-unreleased.d/Fixed/iterate-2026-01-01-x_001.md\n",
        encoding="utf-8",
    )
    exit_code = tier.main([
        "--changed-paths-file", str(changed),
        "--labels-json", "[]",
        "--review-record-file", str(tmp_path / "reviews.json"),
    ])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "all_generated=true" in out
    assert "no reviewable content - all 2 paths are generated artifacts" in out


def test_cli_treats_a_malformed_review_record_file_as_missing(tmp_path, capsys):
    changed = tmp_path / "changed.txt"
    changed.write_text(f"{PATH}\n", encoding="utf-8")
    record_file = tmp_path / "reviews.json"
    record_file.write_text("{not valid json", encoding="utf-8")
    exit_code = tier.main([
        "--changed-paths-file", str(changed),
        "--labels-json", json.dumps(["skip-pr-review"]),
        "--review-record-file", str(record_file),
        "--trusted-head-approval",
    ])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "needs_review=true" in out
    assert "review evidence unavailable" in out


@pytest.mark.covers("FR-01.11")
def test_the_shared_hooks_are_a_sensitive_path_like_the_plugin_hooks():
    for path in ("shared/scripts/hooks/check_file_size.py", "shared/scripts/hooks/suggest_iterate.py",
                 "plugins/shipwright-run/scripts/hooks/master_stop_check.py"):
        assert tier.SENSITIVE_PATH_RE.match(path), path
    assert tier.SENSITIVE_PATH_RE.match("shared/scripts/hooksnot/x.py") is None


@pytest.mark.covers("FR-01.11")
def test_a_change_only_to_a_shared_hook_is_decided_as_needing_review():
    needs, _ = tier.decide(["shared/scripts/hooks/check_file_size.py"], ["skip-pr-review"], None, True)
    assert needs is True
