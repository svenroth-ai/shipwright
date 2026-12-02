"""Q9: a changelog drop can be marked breaking; the writer and the aggregator share one definition of the marker."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.09")

from lib import changelog_drop_marker as marker
from tools import aggregate_changelog as agg
from tools.write_changelog_drop import write_changelog_drop


def _section(root: Path) -> str:
    return agg.aggregate(root, "2.0.0", release_date="2026-12-02", dry_run=True)["section_written"]


def test_marked_drop_is_named_with_the_marker_and_shares_the_counter(tmp_path):
    plain = write_changelog_drop(tmp_path, "run-a", "Changed", "one")
    marked = write_changelog_drop(tmp_path, "run-a", "Changed", "two", breaking=True)
    after = write_changelog_drop(tmp_path, "run-a", "Changed", "three")
    assert [p.name for p in (plain, marked, after)] == ["run-a_001.md", "run-a_002.breaking.md", "run-a_003.md"]
    assert [marker.is_breaking(p.name) for p in (plain, marked, after)] == [False, True, False]


def test_a_rerun_is_idempotent_and_a_flipped_marker_is_refused_not_duplicated(tmp_path):
    from tools.write_changelog_drop import ChangelogDropError
    marked = write_changelog_drop(tmp_path, "run-b", "Added", "same", breaking=True)
    assert write_changelog_drop(tmp_path, "run-b", "Added", "same", breaking=True) == marked
    with pytest.raises(ChangelogDropError, match="other marker"):
        write_changelog_drop(tmp_path, "run-b", "Added", "same")  # same bytes, no marker: would print the bullet twice
    assert [p.name for p in marked.parent.iterdir()] == ["run-b_001.breaking.md"]


def test_the_marked_bullet_lands_under_breaking_changes_only_and_the_plain_one_does_not(tmp_path):
    write_changelog_drop(tmp_path, "run-c", "Fixed", "**BREAKING** the old option is removed")  # same text, no marker
    write_changelog_drop(tmp_path, "run-c", "Changed", "the config key is renamed", breaking=True)
    write_changelog_drop(tmp_path, "run-c", "Added", "a new flag")
    assert _section(tmp_path) == (
        "## [2.0.0] - 2026-12-02\n\n### Breaking Changes\n\n- the config key is renamed\n\n### Added\n\n- a new flag\n\n"
        "### Fixed\n\n- **BREAKING** the old option is removed\n")


def test_unmarked_text_alone_never_makes_a_breaking_heading(tmp_path):
    write_changelog_drop(tmp_path, "run-d", "Changed", "**BREAKING** the old option is removed")
    assert "Breaking Changes" not in _section(tmp_path)


def test_old_drops_without_the_field_render_exactly_as_before(tmp_path):
    write_changelog_drop(tmp_path, "run-e", "Added", "first")
    (tmp_path / "CHANGELOG-unreleased.d" / "Fixed").mkdir()
    (tmp_path / "CHANGELOG-unreleased.d" / "Fixed" / "old-style_007.md").write_text("a defect\n", encoding="utf-8")
    assert _section(tmp_path) == "## [2.0.0] - 2026-12-02\n\n### Added\n\n- first\n\n### Fixed\n\n- a defect\n"


def test_a_real_run_consumes_the_marked_drop(tmp_path):
    marked = write_changelog_drop(tmp_path, "run-f", "Removed", "the v1 endpoints", breaking=True)
    result = agg.aggregate(tmp_path, "2.0.0", release_date="2026-12-02")
    assert not marked.exists() and "Breaking Changes" in (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
    assert result["processed_files"] == [str(marked.relative_to(tmp_path))]


def test_count_breaking_counts_only_marked_drops(tmp_path):
    assert marker.count_breaking(tmp_path) == 0
    write_changelog_drop(tmp_path, "run-g", "Added", "plain")
    write_changelog_drop(tmp_path, "run-g", "Added", "marked", breaking=True)
    write_changelog_drop(tmp_path, "run-g", "Fixed", "marked too", breaking=True)
    assert marker.count_breaking(tmp_path) == 2


def test_a_mix_of_marked_and_plain_drops_renders_in_counter_order_within_each_section(tmp_path):
    for n, breaking in enumerate((False, True, False, True), start=1):
        write_changelog_drop(tmp_path, "run-h", "Changed", f"item {n}", breaking=breaking)
    assert _section(tmp_path) == (
        "## [2.0.0] - 2026-12-02\n\n### Breaking Changes\n\n- item 2\n- item 4\n\n### Changed\n\n- item 1\n- item 3\n")


def test_count_breaking_follows_the_aggregators_own_selection_rules(tmp_path):
    root = tmp_path / "CHANGELOG-unreleased.d"
    for rel, text in (("Added/ok_001.breaking.md", "kept\n"), ("Added/empty_001.breaking.md", "  \n"),
                      ("Added/_skipped_001.breaking.md", "x\n"), ("Elsewhere/x_001.breaking.md", "unknown category\n"),
                      ("Fixed/big_001.breaking.md", "x" * (marker.MAX_DROP_FILE_BYTES + 1))):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    assert marker.count_breaking(tmp_path) == 1
    assert _section(tmp_path).count("Breaking Changes") == 1  # what setup counts is what the aggregator renders


def test_the_marker_module_names_the_same_categories_as_the_writer_and_the_aggregator():
    from tools.write_changelog_drop import ALLOWED_CATEGORIES
    assert set(marker.CATEGORIES) == set(ALLOWED_CATEGORIES) and marker.CATEGORIES == agg._CATEGORY_ORDER
    assert marker.MAX_DROP_FILE_BYTES == agg.MAX_DROP_FILE_BYTES


def test_the_finalize_bundle_passes_breaking_to_the_writer_and_wants_a_real_boolean(monkeypatch):
    from tools import finalize_bundle_lib as fb
    root = Path("x")
    plain = fb.f4_argv(root, "r", {"category": "Changed", "bullet": "b"})
    assert "--breaking" not in plain and "--breaking" not in fb.f4_argv(root, "r", {"category": "Changed", "bullet": "b", "breaking": False})
    assert fb.f4_argv(root, "r", {"category": "Changed", "bullet": "b", "breaking": True})[-1] == "--breaking"
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent))
    from test_finalize_bundle import _payload  # the sibling test's valid payload
    ok = _payload()
    ok["changelog"][0]["breaking"] = True
    assert fb.validate(ok) == ok["run_id"]
    for bad in ("false", 1, None):
        ok["changelog"][0]["breaking"] = bad
        with pytest.raises(fb.BundleValidationError, match="breaking must be true or false"):
            fb.validate(ok)


def test_a_drop_that_is_not_utf8_is_skipped_by_the_aggregator_and_not_counted(tmp_path):
    write_changelog_drop(tmp_path, "run-i", "Added", "fine")
    bad = tmp_path / "CHANGELOG-unreleased.d" / "Fixed" / "bad_001.breaking.md"
    bad.parent.mkdir()
    bad.write_bytes(b"\xff\xfe\x00bad")
    assert marker.count_breaking(tmp_path) == 0
    assert _section(tmp_path) == "## [2.0.0] - 2026-12-02\n\n### Added\n\n- fine\n"


def test_a_hand_named_drop_with_another_letter_case_is_not_a_marker_on_any_os(tmp_path):
    odd = tmp_path / "CHANGELOG-unreleased.d" / "Added" / "x_001.Breaking.md"
    odd.parent.mkdir(parents=True)
    odd.write_text("hand named\n", encoding="utf-8")
    assert marker.count_breaking(tmp_path) == 0 and "Breaking Changes" not in _section(tmp_path)
