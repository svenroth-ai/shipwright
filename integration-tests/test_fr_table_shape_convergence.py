"""Both producers emit ONE table shape — and the live catalog stays advisory.

Campaign "Requirements Catalog", sub-iterate S5. Two things are pinned here, and
the second is the one that matters most to the campaign.

**Convergence.** "Byte-compatible headers" is otherwise checkable only by eye: a
column renamed in the adopt writer and not in the greenfield template looks
correct in both files independently, and the reader resolves by NAME, so a
renamed column is not a cosmetic difference — it is a column that stopped
existing. The header is one constant and every producer is compared to it.

**The hard blocker (SPEC §6.2).** A requirement's provenance becomes ``explicit``
the moment a header-named ``Layers`` cell is non-empty WITHOUT the literal
``(inferred)`` marker, and ``explicit`` routes a coverage gap from advisory to
hard → ``sys.exit(1)``, unbypassably. Most of the live requirements have
zero test links, so unmarked cells would hard-abort against guaranteed gaps.
The census test below is the guard, and the counter-probe beside it proves the
guard is load-bearing rather than vacuously true.

@FR-01.02
@FR-01.10
@FR-01.13
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts" / "lib"))

from fr_table_shape import FR_TABLE_HEADER, columns_of_canonical_header, render_layers  # noqa: E402

LIVE_SPEC = REPO_ROOT / ".shipwright" / "planning" / "01-adopted" / "spec.md"
GREENFIELD_REF = (
    REPO_ROOT / "plugins" / "shipwright-project" / "skills" / "project"
    / "references" / "spec-generation.md"
)

#: Run the compliance parser in its OWN process. `shared/scripts` and the
#: compliance plugin BOTH ship a top-level `lib` package, so importing the
#: collectors after `shared/scripts/lib` is on the path resolves the wrong one
#: (ADR-045). The corpus harness isolates by subprocess for the same reason.
_CENSUS = """
import json, sys, pathlib
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / "plugins" / "shipwright-compliance" / "scripts"))
from lib.collectors._requirement_parse import parse_requirements
reqs = parse_requirements(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"),
                          spec_path="spec.md")
print(json.dumps([
    {"id": r.id, "source": r.required_layers_source,
     "layers": list(r.required_layers)} for r in reqs
]))
"""


def _census(spec_path: Path) -> list[dict]:
    import json
    out = subprocess.run(
        [sys.executable, "-c", _CENSUS, str(REPO_ROOT), str(spec_path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


# ---------------------------------------------------------------------------
# Convergence — one header, every producer
# ---------------------------------------------------------------------------


def _canonical_header_lines(text: str) -> list[str]:
    """Header lines equal to a canonical header, with or without the optional Capability column."""
    return [ln for ln in text.splitlines() if columns_of_canonical_header(ln) is not None]


@pytest.mark.covers("FR-01.10")
def test_the_live_catalog_carries_the_canonical_header() -> None:
    assert _canonical_header_lines(LIVE_SPEC.read_text(encoding="utf-8"))


@pytest.mark.covers("FR-01.10")
def test_the_greenfield_template_and_example_both_carry_it() -> None:
    """The EXAMPLE is the more copyable of the two and was the one missing a
    mandated column (SPEC §2.1) — so it is asserted, not assumed."""
    text = GREENFIELD_REF.read_text(encoding="utf-8")
    assert len(_canonical_header_lines(text)) >= 2, (
        "both the FR-table template and the worked example must carry the "
        "canonical header"
    )


# Held in a named constant rather than inline in the argv list below. Adjacent
# string literals inside a list read as a missing comma -- the difference
# between one program and several arguments is a single character -- so the
# program is assembled where it is unambiguous and the argv list stays four
# plain elements.
_RENDER_ADOPT_FR_TABLE = (
    "import sys, pathlib\n"
    "root = pathlib.Path(sys.argv[1])\n"
    "sys.path.insert(0, str(root / 'plugins' / 'shipwright-adopt' / 'scripts'))\n"
    "from lib.spec_table import render_fr_table\n"
    "print(render_fr_table([], split_name='01-adopted'))\n"
)


def test_the_adopt_generator_emits_it() -> None:
    """Rendered through the real producer, not asserted against its source."""
    out = subprocess.run(
        [sys.executable, "-c", _RENDER_ADOPT_FR_TABLE, str(REPO_ROOT)],
        capture_output=True, text=True, check=True,
    )
    assert out.stdout.splitlines()[0] == FR_TABLE_HEADER


def test_no_producer_still_emits_the_retired_source_column() -> None:
    """`Source` held a file path — implementation detail (D3). Its absence is
    what makes `Basis` the single provenance answer rather than a second one."""
    for path in (LIVE_SPEC, GREENFIELD_REF):
        assert "| Priority | Description | Source |" not in path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# The hard blocker
# ---------------------------------------------------------------------------


@pytest.mark.covers("FR-01.10")
def test_every_live_requirement_stays_on_legacy_provenance() -> None:
    """ZERO ``explicit``. If this fails, the next gate run hard-aborts."""
    rows = _census(LIVE_SPEC)
    # 19 -> 20: FR-01.20 appended 2026-08-07. 20 -> 21: FR-01.21 appended
    # 2026-09-20. 21 -> 22: FR-01.22 appended 2026-11-21; 22 -> 23: FR-01.23 2026-11-28; 23 -> 24: FR-01.24 2026-11-29. The count moves; the invariant below does NOT — each new row
    # carries the (inferred) marker precisely so `explicit` stays empty and the
    # layer-coverage gate stays advisory.
    assert len(rows) == 24
    explicit = [r["id"] for r in rows if r["source"] == "explicit"]
    assert explicit == [], (
        f"{len(explicit)} requirement(s) flipped to `explicit` provenance: "
        f"{explicit}. Most have zero test links, so this hard-aborts "
        f"the layer-coverage gate (SPEC §6.2). Every Layers cell must carry the "
        f"literal (inferred) marker."
    )
    assert {r["source"] for r in rows} <= {"inferred_legacy", "defaulted_legacy"}


@pytest.mark.covers("FR-01.10")
def test_every_live_layers_cell_carries_the_marker() -> None:
    """The AC, asserted on the artifact rather than on the intent."""
    rows = [
        line for line in LIVE_SPEC.read_text(encoding="utf-8").splitlines()
        if line.startswith("| FR-")
    ]
    assert len(rows) == 24  # FR-01.20 2026-08-07; FR-01.21 2026-09-20; FR-01.22 2026-11-21; FR-01.23 2026-11-28; FR-01.24 2026-11-29
    for line in rows:
        layers_cell = line.rstrip("|").rsplit("|", 1)[-1].strip()
        assert "(inferred)" in layers_cell, f"unmarked Layers cell: {line[:60]}…"


def test_an_unmarked_cell_really_would_flip_to_explicit(tmp_path: Path) -> None:
    """The counter-probe: proves the marker is what holds the gate open.

    Without this, the census test above passes just as happily against a build
    where provenance can no longer reach ``explicit`` at all — a guard that
    cannot fail is not a guard.
    """
    spec = tmp_path / "spec.md"
    spec.write_text(
        LIVE_SPEC.read_text(encoding="utf-8").replace(" (inferred)", ""),
        encoding="utf-8",
    )
    rows = _census(spec)
    assert [r["id"] for r in rows if r["source"] == "explicit"], (
        "stripping the marker did NOT produce explicit provenance — the census "
        "test is vacuous and the hard blocker is unguarded"
    )


#: What ``_infer_layers`` derived for each requirement BEFORE the shape change,
#: measured on the pre-migration table. The migrated ``Layers`` cells write these
#: values down; they do not introduce new ones. Pinned per ID rather than as a
#: distribution: a 12/3 count is also satisfied by a migration that swaps
#: FR-01.01 and FR-01.04, which would violate the AC while looking correct.
_PRE_MIGRATION_LAYERS = {
    "FR-01.01": ["unit"], "FR-01.02": ["unit"], "FR-01.03": ["unit"],
    "FR-01.04": ["e2e"],  "FR-01.05": ["unit"], "FR-01.06": ["unit"],
    "FR-01.07": ["unit"], "FR-01.08": ["unit"], "FR-01.09": ["unit"],
    "FR-01.10": ["unit"], "FR-01.11": ["unit"], "FR-01.12": ["e2e"],
    "FR-01.13": ["unit"], "FR-01.14": ["unit"], "FR-01.15": ["e2e"],
}


#: The `Basis` each live requirement was migrated to, per FR (decision D-S5-1).
#: Per-FR rather than aggregate: "13x enrichment.json all map to code" cannot
#: catch a later hand edit that changes ONE row's provenance, and the migration
#: script that made the decision was a throwaway and is not in the tree. This
#: fixture is the durable record of it. Raised by external review on this head.
#: FR-01.16 (minted 2026-07-23, REQ-3 Ph1) is `interview`, not code — the
#: operator authored the requirement, so its basis is a human decision.
_EXPECTED_BASIS = {f"FR-01.{n:02d}": "code" for n in range(1, 16)}
_EXPECTED_BASIS["FR-01.16"] = "interview"
#: FR-01.17 (minted 2026-07-24, REQ-3 Ph2) — the host-side re-check. Its
#: behaviour was read out of the workflows, but the decision that it IS a
#: requirement, and what it covers, is the operator's.
_EXPECTED_BASIS["FR-01.17"] = "interview"
#: FR-01.18 (minted 2026-07-26, REQ-3 Ph2) — the repository grader. Same shape
#: as .17: its behaviour was read out of the code, but the decision that it IS
#: a requirement, how it is cut, and what it refuses to claim are the
#: operator's.
_EXPECTED_BASIS["FR-01.18"] = "interview"
#: FR-01.19 (minted 2026-07-28, iterate-2026-07-28-main-self-heal) — recovery of
#: a broken shared branch. Same shape again: the mechanism was read out of the
#: workflows and the run history, but that this IS a requirement, and where it
#: refuses to repair rather than guess, is the operator's decision.
_EXPECTED_BASIS["FR-01.19"] = "interview"
#: FR-01.20 (minted 2026-08-07, iterate-2026-08-07-context-cost-meter) — the
#: context-cost meter. Basis is `code`, not `interview`, like FR-01.01-.15: the
#: requirement's own row was written from the built behaviour (the transcript
#: dedup rule, the phase attribution, the readiness check), not from a decision
#: about what should exist that the code then had to satisfy.
_EXPECTED_BASIS["FR-01.20"] = "code"
#: FR-01.21 (minted 2026-09-20, iterate-2026-09-20-codex-plugin-bundle-root-
#: contract) — Codex plugin distribution. Basis is `other: campaign spec`: the
#: requirement was scoped by the parent campaign's own spec
#: (`codex-plugin-execution-reliability`), not read out of already-built code
#: or a standalone operator interview.
_EXPECTED_BASIS["FR-01.21"] = "other: campaign spec"
#: FR-01.22 (minted 2026-11-21, iterate-2026-11-21-e1a-reminder-store) — operator
#: reminders. Basis is `other: campaign brief`: scoped by the reminders-core brief.
_EXPECTED_BASIS["FR-01.22"] = "other: campaign brief"
#: FR-01.23 (minted 2026-11-28, intent-pyramid U1c) — installation and setup check,
#: read off the install, setup-check and update scripts: Basis is `code`.
_EXPECTED_BASIS["FR-01.23"] = "code"
#: FR-01.24 (minted 2026-11-29, intent-pyramid U1c split) — marketplace update, read off
#: the update and cache-sync scripts: Basis is `code`.
_EXPECTED_BASIS["FR-01.24"] = "code"


@pytest.mark.covers("FR-01.10")
def test_every_live_requirement_carries_its_decided_basis() -> None:
    rows: dict[str, str] = {}
    basis_idx = 6  # | ID | Area | Name | Priority | Description | Basis | Layers |
    for line in LIVE_SPEC.read_text(encoding="utf-8").splitlines():
        cols = columns_of_canonical_header(line)
        if cols is not None:
            basis_idx = cols.index("Basis") + 1  # +1: the split leaves a leading empty cell; tolerates Capability
        elif line.startswith("| FR-"):
            rows[line.split("|")[1].strip()] = line.split("|")[basis_idx].strip()
    assert rows == _EXPECTED_BASIS


def test_no_persisted_area_cell_disagrees_with_its_own_id() -> None:
    """`Area` is RENDERED from the group digit (D7), so a stored cell can drift.

    The ID stays authoritative for every parser, which is why drift is not a
    correctness bug — but the wrong label is still what a human reads, and
    "the ID wins" does not help someone looking at a table that says otherwise.
    Raised by external review on this head.
    """
    from fr_table_shape import area_for

    mismatched = [
        (cells[1].strip(), cells[2].strip(), expected)
        for line in LIVE_SPEC.read_text(encoding="utf-8").splitlines()
        if line.startswith("| FR-")
        for cells in [line.split("|")]
        for expected in [area_for(cells[1].strip(), "01-adopted")]
        if cells[2].strip() != expected
    ]
    assert mismatched == [], f"Area cells disagreeing with their own id: {mismatched}"


@pytest.mark.covers("FR-01.10")
def test_the_migration_did_not_change_any_required_layers() -> None:
    """The marked cells record the inference that already ran; they add no claim.

    Per requirement, not in aggregate — the AC is that every row kept its value,
    and a distribution check cannot see a swap between two rows.
    """
    # FR-01.16 was minted 2026-07-23 (post-S5), not part of the migration; its
    # inferred layers are pinned alongside the migrated fifteen.
    expected = {**_PRE_MIGRATION_LAYERS, "FR-01.16": ["unit"],
                "FR-01.17": ["unit"], "FR-01.18": ["unit"],
                "FR-01.19": ["unit"], "FR-01.20": ["unit"],
                "FR-01.21": ["unit", "e2e"], "FR-01.22": ["unit"], "FR-01.23": ["unit"], "FR-01.24": ["unit"]}
    assert {r["id"]: r["layers"] for r in _census(LIVE_SPEC)} == expected


@pytest.mark.parametrize("layers,inferred,expected_source", [
    (("unit",), True, "inferred_legacy"),
    (("unit", "e2e"), True, "inferred_legacy"),
    (("unit",), False, "explicit"),
])
def test_render_layers_round_trips_to_the_provenance_it_promises(
    tmp_path: Path, layers: tuple, inferred: bool, expected_source: str,
) -> None:
    """Producer → file → consumer, for both sides of the marker (ADR-024)."""
    spec = tmp_path / "spec.md"
    spec.write_text(
        f"{FR_TABLE_HEADER}\n|---|---|---|---|---|---|---|\n"
        f"| FR-01.01 | Adopted | Login | Must | Users sign in | code | "
        f"{render_layers(layers, inferred=inferred)} |\n",
        encoding="utf-8",
    )
    (row,) = _census(spec)
    assert row["source"] == expected_source
    assert tuple(row["layers"]) == layers
