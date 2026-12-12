"""The live FR catalog's per-requirement records: Basis, Area and inferred Layers.

Split out of ``test_fr_table_shape_convergence.py`` (bloat hygiene); the tests
are unchanged. Each pins a per-FR fact about ``.shipwright/planning/01-adopted/spec.md``
so a hand edit to ONE row cannot hide in an aggregate count. A new FR row means
updating the fixtures below.

@FR-01.02
@FR-01.10
@FR-01.13
"""

from __future__ import annotations

import sys

import pytest

from _fr_table_census import LIVE_SPEC, REPO_ROOT, _census

sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts" / "lib"))

from fr_table_shape import columns_of_canonical_header  # noqa: E402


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
#: FR-01.25 and FR-01.26 (minted 2026-12-05, intent-pyramid U7 split of FR-01.01) keep FR-01.01's Basis.
_EXPECTED_BASIS["FR-01.25"] = "code"
_EXPECTED_BASIS["FR-01.26"] = "code"
#: FR-01.27 (K1 split) keeps the existing code basis of FR-01.11.
_EXPECTED_BASIS["FR-01.27"] = "code"
_EXPECTED_BASIS["FR-01.28"] = "code"
_EXPECTED_BASIS["FR-01.29"] = "code"
_EXPECTED_BASIS["FR-01.30"] = "code"
_EXPECTED_BASIS["FR-01.31"] = "code"
_EXPECTED_BASIS["FR-01.32"] = "code"
_EXPECTED_BASIS["FR-01.33"] = "code"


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
                "FR-01.21": ["unit", "e2e"], "FR-01.22": ["unit"], "FR-01.23": ["unit"], "FR-01.24": ["unit"],
                "FR-01.25": ["unit"], "FR-01.26": ["unit"], "FR-01.27": ["unit"], "FR-01.28": ["unit"],
                "FR-01.29": ["unit"], "FR-01.30": ["unit"], "FR-01.31": ["unit"], "FR-01.32": ["unit"],
                "FR-01.33": ["unit"]}
    assert {r["id"]: r["layers"] for r in _census(LIVE_SPEC)} == expected
