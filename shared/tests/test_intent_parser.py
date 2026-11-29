"""lib/intent_parser.py and lib/scenario_paths.py (campaign intent-pyramid U1b): the hardening rules and the paths table."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "lib"))
import fr_table_reader  # noqa: E402
import intent_parser  # noqa: E402
import scenario_paths  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.16")  # the format of the human-owned intent file; no AC is claimed

SAMPLE = (ROOT / "shared" / "tests" / "fixtures" / "intent" / "sample_intent.md").read_text(encoding="utf-8")


def test_sample_parses_to_the_schema_shape() -> None:
    doc = intent_parser.parse_intent(SAMPLE)
    assert doc["product"] == "Recipe Box" and doc["intent_version"] == 1
    assert [e["id"] for e in doc["capabilities"]] == ["CAP-01", "CAP-02"]
    assert doc["capabilities"][1]["name"] == "Pantry search"
    assert doc["scenarios"][1]["status"] == "assumption"


def test_crlf_and_bom_parse_like_lf() -> None:
    assert intent_parser.parse_intent("\ufeff" + SAMPLE.replace("\n", "\r\n")) == intent_parser.parse_intent(SAMPLE)


@pytest.mark.parametrize("text", [
    "## Intent\n\n- INT-01: x. [confirmed]\n",                                        # no front matter
    SAMPLE.replace("product: Recipe Box\n", ""),                                     # product missing
    SAMPLE.replace("intent_version: 1", "intent_version: 2"),                          # unsupported version
    SAMPLE.replace("product: Recipe Box\n", "product: Recipe Box\nowner: me\n"),     # unknown key
    SAMPLE.replace("product: Recipe Box\n", "product: Recipe Box\nproduct: Again\n"),  # repeated key
])
def test_bad_front_matter_is_an_error(text: str) -> None:
    with pytest.raises(ValueError):
        intent_parser.parse_intent(text)


@pytest.mark.parametrize("old,new", [
    ("## Non-goals", "## Goals"),                                                    # unknown section
    ("## Key scenarios\n", "## Key scenarios\n\n## Key scenarios\n"),                # duplicate section
    ("## Non-goals", "## Key scenarios"),                                            # duplicate via rename
])
def test_unknown_or_duplicate_section_is_an_error(old: str, new: str) -> None:
    with pytest.raises(ValueError):
        intent_parser.parse_intent(SAMPLE.replace(old, new, 1))


def test_out_of_order_section_is_an_error() -> None:
    swapped = SAMPLE.replace("## Capabilities", "## TMP").replace("## Non-goals", "## Capabilities").replace("## TMP", "## Non-goals")
    with pytest.raises(ValueError):
        intent_parser.parse_intent(swapped)


@pytest.mark.parametrize("line", [
    "- SCN-03: status missing",
    "- SCN-03 [confirmed]: status in front",
    "SCN-03: no dash [confirmed]",
    "stray prose",
    "### sub heading",
])
def test_every_non_blank_line_must_parse(line: str) -> None:
    with pytest.raises(ValueError):
        intent_parser.parse_intent(SAMPLE.rstrip("\n") + "\n" + line + "\n")


def test_text_before_the_first_section_is_an_error() -> None:
    with pytest.raises(ValueError):
        intent_parser.parse_intent(SAMPLE.replace("## Intent", "prose before any section\n\n## Intent", 1))


def test_duplicate_id_is_an_error_and_zero_padding_is_part_of_the_id() -> None:
    with pytest.raises(ValueError):
        intent_parser.parse_intent(SAMPLE.rstrip("\n") + "\n- SCN-01: Again. [confirmed]\n")
    padded = intent_parser.parse_intent(SAMPLE.rstrip("\n") + "\n- SCN-1: A different id. [confirmed]\n")
    assert [e["id"] for e in padded["scenarios"]] == ["SCN-01", "SCN-02", "SCN-1"]


def test_wrong_kind_for_the_section_and_name_outside_capabilities() -> None:
    with pytest.raises(ValueError):
        intent_parser.parse_intent(SAMPLE.rstrip("\n") + "\n- CAP-09 Extra: In the wrong section. [confirmed]\n")
    with pytest.raises(ValueError):
        intent_parser.parse_intent(SAMPLE.replace("- NG-01:", "- NG-01 Named:"))


def test_no_upper_limit_on_counts_or_length() -> None:
    many = SAMPLE.rstrip("\n") + "".join(f"\n- SCN-{n}: {'word ' * 300}end. [assumption]" for n in range(10, 70))
    assert len(intent_parser.parse_intent(many)["scenarios"]) == 2 + 60


def test_read_intent_missing_file_is_none_and_present_file_parses(tmp_path: Path) -> None:
    assert intent_parser.read_intent(tmp_path) is None
    target = tmp_path / intent_parser.INTENT_RELPATH
    target.parent.mkdir(parents=True)
    target.write_text(SAMPLE, encoding="utf-8")
    assert intent_parser.read_intent(tmp_path)["product"] == "Recipe Box"


PATHS_SPEC = """# Spec

## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-01 | FR-01.02, FR-01.05 |
| SCN-02 | FR-01.05;FR-02.01 FR-02.01 |
| SCN-03 |  |

## Other

| SCN-09 | FR-09.09 |
"""


def test_scenario_paths_rows_and_merge() -> None:
    rows = scenario_paths.parse_scenario_paths(PATHS_SPEC)
    assert [(r.scn, r.frs) for r in rows] == [
        ("SCN-01", ("FR-01.02", "FR-01.05")), ("SCN-02", ("FR-01.05", "FR-02.01", "FR-02.01")), ("SCN-03", ())]
    other = scenario_paths.parse_scenario_paths(PATHS_SPEC.replace("FR-01.02", "FR-03.01"))
    merged = scenario_paths.collect(rows + other)
    assert merged["SCN-01"] == ["FR-01.02", "FR-01.05", "FR-03.01"] and merged["SCN-02"] == ["FR-01.05", "FR-02.01"]


def test_scenario_paths_absent_section_is_empty() -> None:
    assert scenario_paths.parse_scenario_paths("# Spec\n\n| SCN-01 | FR-01.01 |\n") == []


FR_TABLE = """| ID | Area | Capability | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|---|
| FR-01.01 | Core | CAP-01 | A | Must | Does a. | code | unit |
"""
LEGACY_TABLE = """| ID | Area | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|
| FR-01.01 | Core | A | Must | Does a. | code | unit |
"""


def test_reader_exposes_the_capability_cell_by_header_name() -> None:
    row = fr_table_reader.read_fr_rows(FR_TABLE)[0]
    assert (row.capability_cell, row.capability_from_named_col) == ("CAP-01", True)
    assert row.text == "Does a." and row.basis_cell == "code"
    legacy = fr_table_reader.read_fr_rows(LEGACY_TABLE)[0]
    assert (legacy.capability_cell, legacy.capability_from_named_col) == ("", False)


def test_quoted_front_matter_values_are_unquoted_and_an_empty_block_has_its_own_message() -> None:
    quoted = SAMPLE.replace("intent_version: 1", 'intent_version: "1"').replace("product: Recipe Box", "product: 'Recipe Box'")
    assert intent_parser.parse_intent(quoted)["product"] == "Recipe Box"
    with pytest.raises(ValueError, match="missing or empty front matter"):
        intent_parser.parse_intent("---\n---\n\n## Intent\n")


def test_scenario_paths_edge_cases() -> None:
    spec = """## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-01 | FR-01.02 (login), FR-01.05 |

Some prose between two tables.

| SCN | FRs it passes |
|---|---|
| SCN-02 | FR-02.01 |

```
## Scenario paths
| SCN-99 | FR-99.99 |
```
"""
    rows = scenario_paths.parse_scenario_paths(spec)
    assert [(r.scn, r.frs) for r in rows] == [("SCN-01", ("FR-01.02", "FR-01.05")), ("SCN-02", ("FR-02.01",))]


def test_scenario_paths_tables_split_by_a_blank_line_or_without_a_header_lose_no_row() -> None:
    spec = """## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-01 | FR-01.01 |

| SCN | FRs it passes |
|---|---|
| SCN-02 | FR-01.02 |

Remark without a table header below.

| SCN-03 | FR-01.03 |
"""
    assert [(r.scn, r.frs) for r in scenario_paths.parse_scenario_paths(spec)] == [
        ("SCN-01", ("FR-01.01",)), ("SCN-02", ("FR-01.02",)), ("SCN-03", ("FR-01.03",))]


def test_a_backticked_scn_cell_is_normalised_like_the_fr_and_cap_cells() -> None:
    spec = "## Scenario paths\n\n| SCN | FRs |\n|---|---|\n| `SCN-01` (main) | FR-01.01 |\n"
    assert [(r.scn, r.frs) for r in scenario_paths.parse_scenario_paths(spec)] == [("SCN-01", ("FR-01.01",))]


def test_a_heading_of_any_level_ends_the_paths_section() -> None:
    spec = "## Scenario paths\n\n| SCN | FRs |\n|---|---|\n| SCN-01 | FR-01.01 |\n\n### Requirements\n\n| ID | Name |\n|---|---|\n| FR-01.02 | Save |\n"
    assert [(r.scn, r.frs) for r in scenario_paths.parse_scenario_paths(spec)] == [("SCN-01", ("FR-01.01",))]


def test_a_differently_worded_header_row_is_not_data_and_a_closing_fence_may_carry_spaces() -> None:
    spec = "## Scenario paths\n\n| Key scenario | FRs |\n|---|---|\n| SCN-01 | FR-01.01 |\n"
    assert [(r.scn, r.frs) for r in scenario_paths.parse_scenario_paths(spec)] == [("SCN-01", ("FR-01.01",))]
    assert intent_parser.parse_intent(SAMPLE.replace("\n---\n", "\n---  \n", 1))["product"] == "Recipe Box"
