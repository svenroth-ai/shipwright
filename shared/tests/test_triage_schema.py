"""JSONL schema-validation tests for the triage inbox.

AC-8: required fields, enum values, camelCase keys on the wire format.
Tests verify that produced JSONL conforms to the documented schema and
that the in-memory dict returned by `read_all_items` matches the wire
format.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

_SHARED_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from triage import (  # noqa: E402
    KINDS,
    SCHEMA_VERSION,
    SEVERITIES,
    STATUSES,
    TRIAGE_FILE,
    append_triage_item,
    read_all_items,
)


REQUIRED_APPEND_KEYS = {
    "event",
    "id",
    "ts",
    "originalTs",
    "source",
    "severity",
    "kind",
    "title",
    "detail",
    "status",
    "suggestedPriority",
    "suggestedDomain",
}

OPTIONAL_APPEND_KEYS = {
    "evidencePath",
    "runId",
    "commit",
    "dedupKey",
    "launchPayload",  # iterate-2026-05-20-triage-launch-surface
    # iterate-2026-05-21-triage-producer-contract (B0) — RTM cross-link fields
    "frId",
    "suiteId",
    "eventId",
}

REQUIRED_STATUS_KEYS = {"event", "id", "ts", "newStatus", "by"}
OPTIONAL_STATUS_KEYS = {"reason", "promotedTaskId", "fixRef"}


ID_PATTERN = re.compile(r"^trg-[0-9a-f]{8}$")
ISO_Z_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Bare project root with no .shipwright dir — exercises bootstrap."""
    return tmp_path


def _read_raw_lines(project_root: Path) -> list[dict]:
    path = project_root / ".shipwright" / TRIAGE_FILE
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# --- header / file bootstrap ---------------------------------------------

def test_first_append_bootstraps_file_with_header(project: Path) -> None:
    """HIGH-3: append auto-creates triage.jsonl with header on missing file."""
    item_id = append_triage_item(
        project,
        source="phaseQuality",
        severity="high",
        kind="bug",
        title="t",
        detail="d",
    )

    lines = _read_raw_lines(project)
    assert len(lines) == 2  # header + append event
    header, append_event = lines

    assert header == {
        "v": SCHEMA_VERSION,
        "schema": "triage",
        "created": header["created"],  # presence-only; format checked below
    }
    assert ISO_Z_PATTERN.match(header["created"])

    assert append_event["event"] == "append"
    assert append_event["id"] == item_id


def test_camelcase_wire_format(project: Path) -> None:
    """The on-disk JSONL keys are camelCase (matches webui ExternalTask)."""
    append_triage_item(
        project,
        source="compliance",
        severity="medium",
        kind="compliance",
        title="t",
        detail="d",
        evidence_path="path/to/evidence.txt",
        run_id="iterate-foo",
        commit="abc123",
    )

    [_header, evt] = _read_raw_lines(project)

    # snake_case must NOT appear in wire format
    snake_keys = {k for k in evt if "_" in k}
    assert snake_keys == set(), f"unexpected snake_case keys: {snake_keys}"

    # Required camelCase keys present
    assert "evidencePath" in evt
    assert "runId" in evt
    assert "suggestedPriority" in evt
    assert "suggestedDomain" in evt


def test_id_format(project: Path) -> None:
    item_id = append_triage_item(
        project,
        source="phaseQuality",
        severity="high",
        kind="bug",
        title="t",
        detail="d",
    )
    assert ID_PATTERN.match(item_id), f"id {item_id!r} doesn't match trg-<8hex>"


def test_ts_format_iso8601_with_z(project: Path) -> None:
    append_triage_item(
        project,
        source="phaseQuality",
        severity="high",
        kind="bug",
        title="t",
        detail="d",
    )
    [_header, evt] = _read_raw_lines(project)
    assert ISO_Z_PATTERN.match(evt["ts"]), f"ts={evt['ts']!r} not ISO-8601 with Z"
    assert ISO_Z_PATTERN.match(evt["originalTs"])


# --- required keys on append event ---------------------------------------

def test_append_event_has_required_keys(project: Path) -> None:
    append_triage_item(
        project,
        source="phaseQuality",
        severity="high",
        kind="bug",
        title="t",
        detail="d",
    )
    [_, evt] = _read_raw_lines(project)
    missing = REQUIRED_APPEND_KEYS - set(evt)
    assert not missing, f"missing required append keys: {missing}"
    extra = set(evt) - REQUIRED_APPEND_KEYS - OPTIONAL_APPEND_KEYS
    assert not extra, f"unexpected append keys: {extra}"


# --- enum validation -----------------------------------------------------

@pytest.mark.parametrize("severity", list(SEVERITIES))
def test_all_severities_accepted(project: Path, severity: str) -> None:
    append_triage_item(
        project,
        source="phaseQuality",
        severity=severity,
        kind="bug",
        title="t",
        detail="d",
    )


def test_invalid_severity_rejected(project: Path) -> None:
    with pytest.raises(ValueError, match="severity"):
        append_triage_item(
            project,
            source="phaseQuality",
            severity="catastrophic",
            kind="bug",
            title="t",
            detail="d",
        )


@pytest.mark.parametrize("kind", list(KINDS))
def test_all_kinds_accepted(project: Path, kind: str) -> None:
    append_triage_item(
        project,
        source="phaseQuality",
        severity="medium",
        kind=kind,
        title="t",
        detail="d",
    )


def test_invalid_kind_rejected(project: Path) -> None:
    with pytest.raises(ValueError, match="kind"):
        append_triage_item(
            project,
            source="phaseQuality",
            severity="medium",
            kind="not-a-real-kind",
            title="t",
            detail="d",
        )


@pytest.mark.parametrize("status", list(STATUSES))
def test_all_statuses_accepted_by_mark_status(project: Path, status: str) -> None:
    from triage import mark_status

    item_id = append_triage_item(
        project,
        source="phaseQuality",
        severity="medium",
        kind="bug",
        title="t",
        detail="d",
    )
    if status == "triage":
        # Initial status — already there; calling mark_status to triage is a
        # no-op event we don't forbid (idempotency).
        mark_status(project, item_id, new_status=status, by="test")
    else:
        mark_status(project, item_id, new_status=status, by="test")
    resolved = {item["id"]: item for item in read_all_items(project)}
    assert resolved[item_id]["status"] == status


def test_invalid_status_rejected_by_mark_status(project: Path) -> None:
    from triage import mark_status

    item_id = append_triage_item(
        project,
        source="phaseQuality",
        severity="medium",
        kind="bug",
        title="t",
        detail="d",
    )
    with pytest.raises(ValueError, match="status"):
        mark_status(project, item_id, new_status="closed", by="test")


# ---------------------------------------------------------------------------
# Iterate B0 (2026-05-21) — Triage Producer Contract
# Validate that wire events conform to the formal JSON schema at
# shared/schemas/triage_item.schema.json. The schema is the SSoT for the
# producer contract; the in-code SETS above are the redundant pin used by
# `test_append_event_has_required_keys` so a future shape change has to
# touch both.
# ---------------------------------------------------------------------------


SCHEMA_PATH = Path(__file__).resolve().parents[2] / "shared" / "schemas" / "triage_item.schema.json"


@pytest.fixture(scope="module")
def triage_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _validate_against_schema(event: dict, schema: dict) -> list[str]:
    """Return jsonschema error messages (empty list = valid)."""
    import jsonschema

    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    return [e.message for e in validator.iter_errors(event)]


def test_header_event_matches_schema(project: Path, triage_schema: dict) -> None:
    append_triage_item(
        project, source="phaseQuality", severity="high", kind="bug",
        title="t", detail="d",
    )
    header, _ = _read_raw_lines(project)
    errors = _validate_against_schema(header, triage_schema)
    assert not errors, f"header failed schema: {errors}"


def test_minimal_append_event_matches_schema(project: Path, triage_schema: dict) -> None:
    """A producer that supplies only the required kwargs still produces a
    schema-conforming wire event."""
    append_triage_item(
        project, source="phaseQuality", severity="high", kind="bug",
        title="t", detail="d",
    )
    _, evt = _read_raw_lines(project)
    errors = _validate_against_schema(evt, triage_schema)
    assert not errors, f"minimal append event failed schema: {errors}"


def test_full_append_event_matches_schema(project: Path, triage_schema: dict) -> None:
    """A producer that populates every documented optional field — including
    the B0 RTM-link fields (frId/suiteId/eventId) — survives schema validation."""
    append_triage_item(
        project,
        source="test-evidence",
        severity="high",
        kind="bug",
        title="UserAuth.test.tsx red",
        detail="3 failing tests in client/src/auth",
        evidence_path=".shipwright/runs/iterate-x/test-results.json",
        run_id="iterate-2026-05-21-foo",
        commit="abc1234",
        dedup_key="test-fail:e2e",
        launch_payload="/shipwright-iterate --type bug \"fix e2e test failures\"",
        fr_id="FR-01.05",
        suite_id="client/src/auth.test.tsx",
        event_id="evt-abc12345",
    )
    _, evt = _read_raw_lines(project)
    errors = _validate_against_schema(evt, triage_schema)
    assert not errors, f"full append event failed schema: {errors}"
    # Spot-check the new B0 fields landed on the wire under camelCase
    assert evt["frId"] == "FR-01.05"
    assert evt["suiteId"] == "client/src/auth.test.tsx"
    assert evt["eventId"] == "evt-abc12345"


def test_status_event_matches_schema(project: Path, triage_schema: dict) -> None:
    from triage import mark_status

    item_id = append_triage_item(
        project, source="phaseQuality", severity="high", kind="bug",
        title="t", detail="d",
    )
    mark_status(
        project, item_id, new_status="dismissed", by="cli", reason="notRelevant",
    )
    _, _append, status_evt = _read_raw_lines(project)
    errors = _validate_against_schema(status_evt, triage_schema)
    assert not errors, f"status event failed schema: {errors}"


def test_schema_rejects_invalid_severity(triage_schema: dict) -> None:
    """Negative test — drift-guard: schema enforces severity enum."""
    bad = {
        "event": "append",
        "id": "trg-deadbeef",
        "ts": "2026-05-21T10:00:00Z",
        "originalTs": "2026-05-21T10:00:00Z",
        "source": "test",
        "severity": "URGENT",  # not in enum
        "kind": "bug",
        "title": "t",
        "detail": "d",
        "evidencePath": None,
        "runId": None,
        "commit": None,
        "dedupKey": None,
        "launchPayload": None,
        "frId": None,
        "suiteId": None,
        "eventId": None,
        "status": "triage",
        "suggestedPriority": "high",
        "suggestedDomain": "engineering",
    }
    errors = _validate_against_schema(bad, triage_schema)
    assert errors, "schema should reject severity=URGENT"


def test_schema_rejects_invalid_id_format(triage_schema: dict) -> None:
    """Negative test — id must match `trg-<8 hex>`."""
    bad = {
        "event": "append",
        "id": "trg-XYZ",  # uppercase / too short
        "ts": "2026-05-21T10:00:00Z",
        "originalTs": "2026-05-21T10:00:00Z",
        "source": "test",
        "severity": "high",
        "kind": "bug",
        "title": "t",
        "detail": "d",
        "evidencePath": None, "runId": None, "commit": None, "dedupKey": None,
        "launchPayload": None, "frId": None, "suiteId": None, "eventId": None,
        "status": "triage",
        "suggestedPriority": "P1",
        "suggestedDomain": "engineering",
    }
    errors = _validate_against_schema(bad, triage_schema)
    assert errors, "schema should reject malformed id"


# Review finding H1 — producer-side type guards on the new B0 fields.

@pytest.mark.parametrize("field", ["fr_id", "suite_id", "event_id"])
def test_append_rejects_non_string_b0_field(project: Path, field: str) -> None:
    """A producer passing a non-string value for the new B0 cross-link
    fields must hit a ValueError at write time (instead of silently
    writing an integer that fails the JSON schema at validation time)."""
    bad_kwargs = {
        "source": "test", "severity": "high", "kind": "bug",
        "title": "t", "detail": "d",
        field: 42,  # int, not str
    }
    with pytest.raises(ValueError, match=field):
        append_triage_item(project, **bad_kwargs)


@pytest.mark.parametrize("field", ["fr_id", "suite_id", "event_id"])
def test_idempotent_append_rejects_non_string_b0_field(project: Path, field: str) -> None:
    from triage import append_triage_item_idempotent

    bad_kwargs = {
        "source": "test", "severity": "high", "kind": "bug",
        "title": "t", "detail": "d",
        "dedup_key": "test:1",
        field: 42,
    }
    with pytest.raises(ValueError, match=field):
        append_triage_item_idempotent(project, **bad_kwargs)


# Review finding M2 — status-event enum coverage.

@pytest.mark.parametrize("new_status", ["triage", "promoted", "dismissed", "snoozed"])
def test_status_event_all_enum_values_validate(
    project: Path, triage_schema: dict, new_status: str,
) -> None:
    """The schema must accept every newStatus value `mark_status` accepts,
    including `triage` (idempotent re-flip). Pre-fix the schema enum was
    missing `triage` — test_all_statuses_accepted_by_mark_status bypassed
    schema validation so this didn't surface."""
    from triage import mark_status

    item_id = append_triage_item(
        project, source="test", severity="high", kind="bug",
        title="t", detail="d",
    )
    mark_status(project, item_id, new_status=new_status, by="test")
    raw = _read_raw_lines(project)
    # last line is the status event
    status_evt = raw[-1]
    assert status_evt["event"] == "status"
    errors = _validate_against_schema(status_evt, triage_schema)
    assert not errors, f"newStatus={new_status!r} failed schema: {errors}"


def test_status_event_schema_rejects_invalid_new_status(triage_schema: dict) -> None:
    """Negative: status events with `newStatus` outside the enum fail."""
    bad = {
        "event": "status",
        "id": "trg-deadbeef",
        "ts": "2026-05-21T10:00:00Z",
        "newStatus": "closed",  # not in enum
        "by": "cli",
        "reason": None,
        "promotedTaskId": None,
    }
    errors = _validate_against_schema(bad, triage_schema)
    assert errors, "schema should reject newStatus=closed"


def test_status_event_schema_rejects_missing_by(triage_schema: dict) -> None:
    """Negative: `by` is required (audit-trail provenance)."""
    bad = {
        "event": "status",
        "id": "trg-deadbeef",
        "ts": "2026-05-21T10:00:00Z",
        "newStatus": "dismissed",
        # by missing
        "reason": None,
        "promotedTaskId": None,
    }
    errors = _validate_against_schema(bad, triage_schema)
    assert errors, "schema should reject missing `by` on status event"


# ---------------------------------------------------------------------------
# `revisitAt` — park semantics on the wire
# (iterate-2026-08-01-triage-defer-lifecycle; AC-17 + AC-19a)
#
# The status event is `additionalProperties: false`, so the field had to be
# declared; and a revisit date IS park semantics, so a conditional keeps it off
# every other status. Without these cases the property could be deleted, or the
# `if`/`then` dropped, with the whole suite green — which is how a malformed
# `triage`/`dismissed` event could quietly acquire park semantics.
# ---------------------------------------------------------------------------

def _status_event(**over) -> dict:
    base = {
        "event": "status",
        "id": "trg-deadbeef",
        "ts": "2026-08-01T10:00:00Z",
        "newStatus": "snoozed",
        "by": "cli",
        "reason": "not now",
    }
    base.update(over)
    return base


def test_a_park_may_carry_a_revisit_date(triage_schema: dict) -> None:
    assert not _validate_against_schema(
        _status_event(revisitAt="2026-09-01"), triage_schema,
    )


def test_a_park_may_still_be_written_without_one(triage_schema: dict) -> None:
    """The Command Center writes exactly this, and every park predating the
    change has none. Rejecting it here would make the store refuse its own
    history."""
    assert not _validate_against_schema(_status_event(), triage_schema)


@pytest.mark.parametrize("status", ["triage", "dismissed", "promoted"])
def test_no_other_status_may_carry_a_revisit_date(
    triage_schema: dict, status: str,
) -> None:
    assert _validate_against_schema(
        _status_event(newStatus=status, revisitAt="2026-09-01"), triage_schema,
    ), f"schema should reject revisitAt on newStatus={status}"


@pytest.mark.parametrize(
    "bad", ["2026-9-1", "2026-02-30", "01-09-2026", "2026-09-01T00:00:00Z", "soon", ""],
)
def test_a_revisit_date_must_look_like_a_date(
    triage_schema: dict, bad: str,
) -> None:
    assert _validate_against_schema(
        _status_event(revisitAt=bad), triage_schema,
    ), f"schema should reject revisitAt={bad!r}"


@pytest.mark.parametrize("status", ["triage", "dismissed", "promoted"])
def test_the_revisit_rule_does_not_constrain_the_reason(
    triage_schema: dict, status: str,
) -> None:
    """`unpark` writes a `triage` event carrying WHY it was reversed. The
    conditional above must scope to `revisitAt` alone — an `if`/`then` written
    one level too wide would forbid that and make un-parking unrecordable."""
    assert not _validate_against_schema(
        _status_event(newStatus=status, reason="parked by mistake"),
        triage_schema,
    )
