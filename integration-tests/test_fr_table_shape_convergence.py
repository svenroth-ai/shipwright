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

from _fr_table_census import LIVE_SPEC, REPO_ROOT, _census

sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts" / "lib"))

from fr_table_shape import FR_TABLE_HEADER, columns_of_canonical_header, render_layers  # noqa: E402

GREENFIELD_REF = (
    REPO_ROOT / "plugins" / "shipwright-project" / "skills" / "project"
    / "references" / "spec-generation.md"
)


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
    # 2026-09-20. 21 -> 22: FR-01.22 appended 2026-11-21; 22 -> 23: FR-01.23 2026-11-28; 23 -> 24: FR-01.24 2026-11-29; 24 -> 26: FR-01.25 and FR-01.26 2026-12-05 (U7 split). The count moves; the invariant below does NOT — each new row
    # carries the (inferred) marker precisely so `explicit` stays empty and the
    # layer-coverage gate stays advisory.
    assert len(rows) == 26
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
    assert len(rows) == 26  # FR-01.20 2026-08-07; FR-01.21 2026-09-20; FR-01.22 2026-11-21; FR-01.23 2026-11-28; FR-01.24 2026-11-29; FR-01.25 and FR-01.26 2026-12-05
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
