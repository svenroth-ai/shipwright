"""Append an iterate entry to ``.shipwright/agent_docs/iterates/<run_id>.json``.

Replaces the manual ``iterate_history`` array-append (historic F5c); file-per-iterate
removes the merge-conflict hotspot of parallel iterates.

Behavior:

* A legacy ``iterate_history`` array is migrated once under the same lock; invalid or
  duplicate rows go to ``.shipwright/agent_docs/iterates/_quarantine/`` and the count to
  ``_iterate_migration_quarantined_count`` on the run config.
* Migration + append + retention run inside one ``file_lock`` on the run-config lock file.
* Retention drops the oldest unpinned entries beyond ``ITERATE_RETENTION``
  (~200, not exactly -- see the constant), sweeping each victim's entry file
  AND its ``.test-results.json`` evidence sibling. Full history:
  ``shipwright_events.jsonl``

Canonical keys the caller may NOT set: ``run_id``, ``date`` (a full instant
here, unlike ``phase_history``'s day-precision one) and ``event_at`` — Canon
C3's event anchor, stamped from the same ``latest_event_dt`` that stamps the
canon marker it is compared against (see ``lib/phase_history.py``).

CLI:

    uv run shared/scripts/tools/append_iterate_entry.py \\
        --project-root . --run-id iterate-2026-04-23-feat-x \\
        --entry-json '{"type":"feature","complexity":"medium", ...}'

A fix round renews its own unmerged entry with ``--replace --blocks-from-results``.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import shipwright_paths as _sp; from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.events_log import latest_event_dt  # noqa: E402
from lib.file_lock import LockTimeout, file_lock  # noqa: E402
from lib.iterate_results_blocks import merge_results_blocks  # noqa: E402
from lib.iterate_entry import (  # noqa: E402
    MIGRATION_QUARANTINE_REPORT_KEY,
    MIGRATION_QUARANTINED_COUNT_KEY,
    MIGRATION_STATE_KEY,
    MIGRATION_TS_KEY,
    RUN_CONFIG_NAME,
    entry_file_for,
    normalize_legacy_entry,
    now_utc_iso,
    quarantine_dir,
    read_iterate_entries,
    sort_key,
    validate_iterate_entry,
)
from lib.exemption_record import entry_exemptions_error  # noqa: E402
from lib import iterate_evidence_replace as _replace  # noqa: E402
from lib.iterate_test_results import (  # noqa: E402
    EvidenceError,
    evidence_file_for,
    install_current_evidence,
)

ITERATE_RETENTION = 200  # ~200 unpinned entries, not exactly: pins add on top; cross-worktree merges can overshoot by one per branch and self-heal next append -- see F5c.md's retention section + test_retention_merge_overshoot.py. Raised from 50 on 2026-09-12 for headroom against current iterate-branch concurrency; see that date's ADR amending iterate-2026-08-15-retention-cap-parallel-merge-retention-approximate.md.


class IterateAppendError(RuntimeError):
    """Raised when an entry cannot be appended (validation, I/O, lock)."""


# ---------------------------------------------------------------------------
# Low-level atomic helpers
# ---------------------------------------------------------------------------


def _atomic_write_json(target: Path, data: Any) -> None:
    """Durable atomic JSON write (tmp + fsync + os.replace) via ``durable_atomic_write``."""
    durable_atomic_write(target, json.dumps(data, indent=2) + "\n")


def _load_config(project_root: Path) -> dict[str, Any]:
    path = _sp.path("run_config", project_root)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise IterateAppendError(
            f"malformed {RUN_CONFIG_NAME}: {exc}"
        ) from exc
    return data if isinstance(data, dict) else {}


def _save_config(
    project_root: Path,
    data: dict[str, Any],
    *,
    bump_updated_at: bool = False,
) -> None:
    """Write ``data`` to ``shipwright_run_config.json`` atomically.

    ``bump_updated_at`` is False by default because migration must write
    deterministic config mutations (no timestamps) so two branches running
    the same migration in parallel produce bitwise-identical diffs — git
    then auto-merges them instead of flagging a content conflict.
    """
    if bump_updated_at:
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
    _atomic_write_json(_sp.path("run_config", project_root), data)


def _write_entry_file(
    project_root: Path, entry: dict[str, Any], *, overwrite: bool = True
) -> Path:
    """Write one iterate entry atomically; ``overwrite=False`` lets migration recovery skip done files."""
    path = entry_file_for(project_root, entry["run_id"])
    if path.exists() and not overwrite:
        return path
    _atomic_write_json(path, entry)
    return path


def _write_quarantine_report(
    project_root: Path, quarantined: list[dict[str, Any]]
) -> Path:
    q_dir = quarantine_dir(project_root)
    q_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    report_path = q_dir / f"invalid-legacy-{stamp}.json"
    _atomic_write_json(
        report_path,
        {
            "migration_run_ts": now_utc_iso(),
            "quarantined_count": len(quarantined),
            "quarantined_entries": quarantined,
        },
    )
    return report_path


# ---------------------------------------------------------------------------
# Migration state machine
# ---------------------------------------------------------------------------


def _migrate_legacy_array_to_dir(
    project_root: Path, config: dict[str, Any]
) -> dict[str, Any]:
    """Move legacy ``iterate_history`` rows into per-file entries.

    Multi-phase with a persistent state flag so a crash mid-migration
    can be resumed by ``_recover_migration``. Invalid rows and duplicate
    ``run_id``s land in a dated quarantine report rather than failing the
    whole migration.

    Crash-recovery contract:
      - Phase 1 flips ``state`` to ``in_progress`` via an atomic write.
      - Phase 2 writes entry files with ``overwrite=False`` so a re-run
        skips files that landed before the crash.
      - ``iterate_history`` is NOT cleared until Phase 4, so a recovery
        pass sees the original legacy rows and can resume cleanly.
      - Phase 4 atomically flips ``state`` to ``complete`` AND clears
        the legacy array. A crash between writes makes the next call
        re-enter Phase 1 with no data loss.
    """
    legacy = config.get("iterate_history", [])

    # Phase 1: flip to in_progress before any dir write. No timestamp so
    # parallel migrations across branches produce identical config diffs.
    config[MIGRATION_STATE_KEY] = "in_progress"
    _save_config(project_root, config)

    # Phase 2: normalize + validate + dedup + write per file.
    #
    # Duplicate-run_id handling: the first time we see a run_id, we store
    # it in ``seen``. On the SECOND occurrence we quarantine both rows
    # AND mark the run_id as poisoned in ``poisoned`` so any THIRD+
    # occurrence also quarantines. This closes the "3-copy silent keep"
    # gap: if we only removed from ``seen``, the third row would re-enter
    # ``seen`` and silently land as the authoritative version on disk.
    quarantined: list[dict[str, Any]] = []
    seen: dict[str, dict[str, Any]] = {}
    poisoned: set[str] = set()
    for raw in legacy:
        if not isinstance(raw, dict):
            quarantined.append({"entry": raw, "reason": "legacy row was not a dict"})
            continue
        normalized = normalize_legacy_entry(raw)
        ok, err = validate_iterate_entry(normalized, strict=False)
        if not ok:
            quarantined.append({"entry": raw, "reason": err or "invalid"})
            continue
        run_id = normalized["run_id"]
        if run_id in poisoned:
            # An earlier duplicate already poisoned this run_id; every
            # subsequent payload for the same key goes to quarantine.
            quarantined.append({"entry": raw, "reason": f"duplicate run_id: {run_id}"})
            continue
        if run_id in seen:
            # First collision: quarantine BOTH payloads and poison the key
            # so future copies (3rd, 4th, ...) also end up quarantined.
            quarantined.append({"entry": raw, "reason": f"duplicate run_id: {run_id}"})
            quarantined.append(
                {"entry": seen[run_id], "reason": f"duplicate run_id: {run_id}"}
            )
            del seen[run_id]
            poisoned.add(run_id)
            continue
        seen[run_id] = normalized

    for entry in seen.values():
        _write_entry_file(project_root, entry, overwrite=False)

    # Phase 3: quarantine report (only if anything got quarantined).
    quarantine_report_path: Path | None = None
    if quarantined:
        quarantine_report_path = _write_quarantine_report(project_root, quarantined)

    # Phase 4: commit completion. ``iterate_history`` left as an empty
    # array (not removed) for backward-compat with any legacy external
    # reader that does ``config.get("iterate_history", [])``.
    #
    # Deliberately NO timestamps here — two branches running migration on
    # the same pre-refactor project in parallel must emit identical
    # config diffs. Timestamps would make the diffs byte-different and
    # surface as a merge conflict on run_config.json.
    config["iterate_history"] = []
    config[MIGRATION_STATE_KEY] = "complete"
    config[MIGRATION_QUARANTINED_COUNT_KEY] = len(quarantined)
    config.pop(MIGRATION_TS_KEY, None)  # remove any leftover in_progress ts
    if quarantine_report_path is not None:
        config[MIGRATION_QUARANTINE_REPORT_KEY] = str(
            quarantine_report_path.relative_to(project_root)
        )
    _save_config(project_root, config)
    return config


def _recover_migration(
    project_root: Path, config: dict[str, Any]
) -> dict[str, Any]:
    """Idempotent crash recovery: re-run the migration (both writers are repeat-safe)."""
    return _migrate_legacy_array_to_dir(project_root, config)


def _apply_retention(project_root: Path, *, keep_last: int, pinned_run_ids: set[str] | None = None) -> int:
    """Delete the oldest entries beyond ``keep_last`` (sorted by normalized
    UTC date, run_id tiebreaker) -- each victim's entry file AND its
    immutable ``.test-results.json`` evidence sibling, so a swept run leaves
    nothing behind for the other file class to accumulate unboundedly
    (trg-b28a039c follow-up).

    Pinned run IDs are skipped; returns the count of entry files actually
    deleted (the evidence sibling, when present, is swept alongside each one
    but does not add to the count).
    """
    entries = read_iterate_entries(project_root)
    pins = pinned_run_ids or set()
    unpinned = [entry for entry in sorted(entries, key=sort_key)
                if entry.get("run_id") not in pins]
    victims = unpinned[:max(0, len(unpinned) - keep_last)]
    deleted = 0
    for entry in victims:
        run_id = entry.get("run_id")
        if not isinstance(run_id, str):
            continue
        victim_path = entry_file_for(project_root, run_id)
        try:
            victim_path.unlink()
            deleted += 1
        except FileNotFoundError:
            continue
        except OSError:
            continue
        try:
            evidence_file_for(project_root, run_id).unlink()
        except (EvidenceError, FileNotFoundError, OSError):
            # No evidence was ever installed for this run (e.g. a migrated
            # legacy row), or it is already gone from a raced-in sweep on
            # another branch -- either way, not the entry file's problem.
            pass
    return deleted


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def append_iterate_entry(
    project_root: Path,
    entry: dict[str, Any],
    *,
    lock_timeout_seconds: float = 10.0,
    retention: int = ITERATE_RETENTION,
    replace: bool = False,
) -> dict[str, Any]:
    """Append ``entry`` + its current-run evidence; ``replace`` renews this run's own unmerged one."""
    _, err = validate_iterate_entry(entry, strict=True)
    if err := err or entry_exemptions_error(entry):
        raise IterateAppendError(f"invalid entry: {err}")

    project_root = project_root.resolve()
    lock_path = _sp.lock_for("run_config", project_root)

    migrated = False
    quarantined_count = 0

    with file_lock(lock_path, timeout_seconds=lock_timeout_seconds):
        config = _load_config(project_root)
        raw_pins = config.get("iterate_retention_pins", [])  # validated BEFORE any evidence swap
        if not isinstance(raw_pins, list) or not all(isinstance(pin, str) and pin for pin in raw_pins):
            raise IterateAppendError("iterate_retention_pins must be an array of non-empty strings")
        if len(set(raw_pins)) != len(raw_pins):
            raise IterateAppendError("iterate_retention_pins must not contain duplicates")
        old = None
        try:
            if replace:
                old = _replace.snapshot(evidence_file_for(project_root, entry["run_id"]))
            evidence_path, evidence_created = install_current_evidence(project_root, entry["run_id"], replace=replace)
        except EvidenceError as exc:
            raise IterateAppendError(str(exc)) from exc
        try:
            if bad := _replace.blocks_mismatch(entry, evidence_path, replace):
                raise IterateAppendError(bad)
            state = config.get(MIGRATION_STATE_KEY)
            if state == "in_progress":
                config = _recover_migration(project_root, config)
                state = config.get(MIGRATION_STATE_KEY)
                migrated = True
            elif state != "complete":  # never migrated, or a pre-refactor installation
                config = _migrate_legacy_array_to_dir(project_root, config)
                migrated = True
            quarantined_count = int(config.get(MIGRATION_QUARANTINED_COUNT_KEY, 0))
            try:
                entry_path = _write_entry_file(project_root, entry, overwrite=True)
            except OSError as exc:
                raise IterateAppendError(f"cannot write the iterate entry: {exc}") from exc
            retention_deleted = _apply_retention(project_root, keep_last=retention, pinned_run_ids=set(raw_pins))
        except BaseException:
            _replace.undo(old, evidence_path, entry["run_id"], EvidenceError)  # entry and evidence never differ in round
            raise

    return {
        "entry_path": str(entry_path.relative_to(project_root)),
        "migrated": migrated,
        "quarantined_count": quarantined_count,
        "retention_deleted": retention_deleted,
        "test_results_path": str(evidence_path.relative_to(project_root)),
        "test_results_created": evidence_created,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("--project-root", default=".")
    p.add_argument(
        "--run-id",
        required=True,
        help="Canonical run_id (iterate-YYYY-MM-DD-short-slug)",
    )
    p.add_argument(
        "--entry-json",
        required=True,
        help=(
            "JSON object with type, complexity, branch, tests_passed, "
            "optional spec, optional adr"
        ),
    )
    p.add_argument("--blocks-from-results", action="store_true",
                   help="take test_completeness and surface_verification from iterate_latest")
    p.add_argument("--replace", action="store_true",
                   help="replace THIS run's earlier entry and unmerged evidence after a fix round")
    p.add_argument(
        "--retention",
        type=int,
        default=ITERATE_RETENTION,
        help=f"Keep at most N entries post-migration (default {ITERATE_RETENTION})",
    )
    p.add_argument("--lock-timeout", type=float, default=10.0)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        extra = json.loads(args.entry_json)
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid --entry-json: {exc}", file=sys.stderr)
        return 1
    if not isinstance(extra, dict):
        print("ERROR: --entry-json must be a JSON object", file=sys.stderr)
        return 1
    if args.replace and not args.blocks_from_results:
        print("ERROR: --replace requires --blocks-from-results (the entry's test blocks must come "
              "from the evidence being installed)", file=sys.stderr)
        return 1
    collided = {"run_id", "date", "event_at"} & set(extra)
    if collided:
        print(f"ERROR: --entry-json must not set {', '.join(sorted(collided))} "
              "(canonical fields)", file=sys.stderr)
        return 1

    project_root = Path(args.project_root)
    if args.blocks_from_results and (err := merge_results_blocks(project_root, args.run_id, extra)):
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    # Read BEFORE the append: an absent key (no log) is a stated unknown, never null.
    event_dt = latest_event_dt(project_root)
    entry: dict[str, Any] = {
        "run_id": args.run_id,
        "date": now_utc_iso(),
        **({"event_at": event_dt.isoformat()} if event_dt is not None else {}),
        **extra,
    }

    try:
        result = append_iterate_entry(
            project_root,
            entry,
            lock_timeout_seconds=args.lock_timeout,
            retention=args.retention,
            replace=args.replace,
        )
    except LockTimeout as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except IterateAppendError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"entry": entry, **result}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
