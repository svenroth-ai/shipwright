#!/usr/bin/env python3
"""Aggregate per-run ADR decision-drops into ``decision_log.md``.

The serialized counterpart of ``write_decision_drop.py``. Iterate F3 writes one
JSON drop per ADR under ``.shipwright/agent_docs/decision-drops/`` keyed by
``run_id`` — never a number. This script, invoked from ``/shipwright-changelog``
Step 4, is the ONE serialized point that assigns the sequential ``ADR-NNN``:

1. Acquire the ``decision_log.md`` lock for the whole read-render-write-cleanup.
2. Compute the next ADR number from the current ``decision_log.md``.
3. Snapshot the drop files, render each through
   ``write_decision_log.format_entry`` (zero format drift vs the direct path),
   numbering them sequentially.
4. Append the rendered entries, write ``decision_log.md`` once.
5. Delete only the drop files that were snapshotted (drops written mid-run
   survive into the next release).

Because numbering happens here — single-threaded, lock-held — two parallel
iterates can never claim the same ADR number (``/shipwright-changelog`` runs against ONE checkout).

Before the ADRs, the waiting notes of the doc inbox (``decision-drops/bullets/*.md``) are routed by
``lib.doc_inbox.route``: only answered ones change a doc (the caller stages those docs too), the rest
stay. Routing never fails the release. No bullet is appended to a doc here.

Decision-drops are TRACKED (iterate-2026-08-08-track-decision-drops): the
deletions this script makes on disk are not committed by this script — the
CALLER (``/shipwright-changelog`` Step 6) must stage them (``git add -A`` on
the decision-drops dir) in the same commit as the ``decision_log.md`` update,
or the next release re-folds the same drops under new ADR numbers. A
pre-tracking drop (dated before the flip) is quarantined instead of
aggregated (doubt-reviewer HIGH #3) — see ``lib/decision_drop_legacy.py``.

CLI:
    uv run shared/scripts/tools/aggregate_decisions.py \\
        --project-root . [--dry-run] [--lock-timeout 10.0]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import architecture_doc, doc_inbox  # noqa: E402
from lib.adr_answers import is_finished_work, with_kind_status  # noqa: E402
from lib.adr_supersede import add_entry, drop_targets, log_lock_path, mark_superseded, read_log, write_log  # noqa: E402
from lib.adr_index import (  # noqa: E402,F401  (re-exports)
    ADR_INDEX_FILENAME,
    ADR_SPEC_FOLDER,
    rebuild_adr_index,
)
from lib.decision_drop_legacy import (  # noqa: E402
    format_quarantine_warning,
    partition_by_freshness,
    quarantine_legacy_drops,
)
from lib.derived_indexes import refresh_derived_indexes  # noqa: E402
from lib.file_lock import LockTimeout, file_lock  # noqa: E402
from tools.write_decision_log import (  # noqa: E402
    DECISION_LOG_HEADER,
    format_entry,
    get_next_adr_number,
)

DROP_DIRNAME = "decision-drops"  # under .shipwright/agent_docs/
_REQUIRED_DROP_FIELDS = ("run_id", "section", "decision")

# ``rebuild_adr_index`` lives in ``lib/adr_index.py``; re-exported on purpose (consumer repos import it here).
__all__ = [
    "ADR_INDEX_FILENAME", "ADR_SPEC_FOLDER", "DecisionAggregatorError",
    "aggregate", "drop_dir", "rebuild_adr_index",
]


class DecisionAggregatorError(RuntimeError):
    """Raised on an unrecoverable aggregation failure."""


def drop_dir(project_root: Path) -> Path:
    """Resolve ``.shipwright/agent_docs/decision-drops/`` under ``project_root``.

    Symmetric with ``write_decision_drop.drop_dir`` — producer and consumer MUST agree.
    """
    return Path(project_root) / ".shipwright" / "agent_docs" / DROP_DIRNAME


def _snapshot_drops(dd: Path) -> list[Path]:
    """Deterministically-ordered list of drop files to process.

    Lexicographic sort over ``<run_id>_<NNN>.json`` keeps a run's ADRs in
    counter order and gives a stable batch order across runs. Files starting
    with ``_`` and ``.gitkeep`` are skipped (scaffolding / sentinels).
    """
    if not dd.is_dir():
        return []
    out: list[Path] = []
    for f in sorted(dd.iterdir()):
        if f.suffix != ".json" or f.is_symlink() or not f.is_file():
            continue
        if f.name.startswith("_") or f.name == ".gitkeep":
            continue
        out.append(f)
    return out


def _load_drop(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise DecisionAggregatorError(f"{path.name}: not a JSON object")
    for field in _REQUIRED_DROP_FIELDS:
        if not str(data.get(field, "")).strip():
            raise DecisionAggregatorError(
                f"{path.name}: missing required field {field!r}"
            )
    return data


def aggregate(
    project_root: Path | str,
    *,
    dry_run: bool = False,
    lock_timeout_seconds: float = 10.0,
) -> dict:
    """Fold every decision-drop, then route the doc inbox (after, so a fallback note is routed in the same release)."""
    result = _fold_drops(project_root, dry_run=dry_run, lock_timeout_seconds=lock_timeout_seconds)
    result["routing"] = doc_inbox.route(Path(project_root).resolve(), dry_run=dry_run)
    result["errors"].extend(result["routing"]["warnings"])
    return result


def _fold_drops(project_root: Path | str, *, dry_run: bool, lock_timeout_seconds: float) -> dict:
    """Fold every decision-drop into ``decision_log.md``. Returns a summary."""
    project_root = Path(project_root).resolve()
    # ``dd`` and ``log_path`` are both TRACKED and ``project_root``-relative
    # (iterate-2026-08-08-track-decision-drops).
    log_path = project_root / ".shipwright" / "agent_docs" / "decision_log.md"
    dd = drop_dir(project_root)

    result: dict = {
        "aggregated": 0,
        "adr_numbers": [],
        "processed": [],
        "errors": [],
        "legacy_quarantined": [],
        "kept_drops": [],  # {drop, reason}: supersedes/kind could not be applied
        "dry_run": dry_run,
    }

    def _refresh_index() -> None:
        """Refresh every derived index on EVERY non-dry-run pass, drops or not —
        an ADR written straight into its source (not via a fold) must still
        reach its index. A missing source is a no-op inside each ``rebuild_*``; an empty source with no index yet
        is skipped (``lib.derived_indexes``, D113(3))."""
        if dry_run:
            return
        result["errors"].extend(refresh_derived_indexes(project_root))

    if not dd.is_dir():
        _refresh_index()
        return result

    with file_lock(log_lock_path(log_path), timeout_seconds=lock_timeout_seconds):
        # Snapshot under the lock so the whole read-render-write-cleanup
        # transaction is atomic against a concurrent aggregation.
        drops = _snapshot_drops(dd)
        drops, legacy = partition_by_freshness(drops)
        if legacy:
            if dry_run:
                result["legacy_quarantined"] = [p.name for p in legacy]
            else:
                moved, move_errors = quarantine_legacy_drops(project_root, legacy)
                result["legacy_quarantined"] = moved
                result["errors"].extend(move_errors)
        if not drops:
            _refresh_index()
            return result
        content = read_log(log_path, DECISION_LOG_HEADER)
        next_num = get_next_adr_number(content)

        valid: list[tuple[Path, dict]] = []
        for drop_path in drops:
            try:
                valid.append((drop_path, _load_drop(drop_path)))
            except (json.JSONDecodeError, DecisionAggregatorError, OSError) as exc:
                result["errors"].append(f"{drop_path.name}: {exc}")

        folded: list[tuple[Path, dict]] = []
        for drop_path, data in valid:
            number = next_num + len(folded)
            commit = (data.get("commit") or "").strip() or "(assigned post-merge)"
            try:  # against the log including the drops folded before this one
                finished, targets = is_finished_work(data), drop_targets(content, data)
            except ValueError as exc:
                result["kept_drops"].append({"drop": drop_path.name, "reason": str(exc)})
                result["errors"].append(f"{drop_path.name}: NOT aggregated; drop kept until its supersedes/kind answers are corrected: {exc}")
                continue
            entry = format_entry(
                number, data["section"], commit, data.get("context", ""), data["decision"],
                data.get("consequences", ""), data.get("rejected", ""), data.get("title", ""),
                data.get("rationale", ""), entry_date=data.get("date"), run_id=data.get("run_id", ""),
                spec_ref=data.get("spec_ref", ""), supersedes=targets,
            )
            content = mark_superseded(add_entry(content, with_kind_status(entry, finished)), targets, f"ADR-{number:03d}")
            folded.append((drop_path, data))
            result["adr_numbers"].append(number)
            result["processed"].append(drop_path.name)

        try:
            if folded and not dry_run:
                write_log(log_path, content)
                agent_docs = project_root / ".shipwright" / "agent_docs"
                for offset, (drop_path, data) in enumerate(folded):
                    impact = data.get("architecture_impact", "none")
                    # Skip when the run's F2 note is waiting, routed or in the doc; only an undocumented drop gets a fallback note in the inbox.
                    documented = architecture_doc.run_id_documented_for_impact(
                        agent_docs, impact, (data.get("run_id") or "").strip())
                    if impact and impact != "none" and not documented:
                        summary = data.get("title") or data.get("decision", "")[:60]
                        doc_inbox.add_note(
                            project_root, impact, f"ADR-{next_num + offset:03d}", summary, data.get("date"),
                        )
                    try:
                        drop_path.unlink()
                    except OSError as exc:
                        result["errors"].append(
                            f"{drop_path.name}: could not delete after aggregation: {exc}"
                        )
        finally:
            # `finally`: decision_log.md is already written by the time any of
            # this loop could raise, so a mid-loop exception must not skip the
            # refresh and leave the index stale under an already-changed source.
            _refresh_index()
        result["aggregated"] = len(folded)

    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Aggregate ADR decision-drops into decision_log.md.",
    )
    parser.add_argument("--project-root", default=".")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would be aggregated without modifying disk.",
    )
    parser.add_argument("--lock-timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    try:
        summary = aggregate(
            Path(args.project_root),
            dry_run=args.dry_run,
            lock_timeout_seconds=args.lock_timeout,
        )
    except LockTimeout as exc:
        print(f"ERROR: could not lock decision_log.md: {exc}", file=sys.stderr)
        return 1

    prefix = "[dry-run] " if args.dry_run else ""
    routing = summary.get("routing") or {}
    keys = ("applied", "pending", "commit_paths", "warnings", "dry_run")
    if any(routing.get(k) for k in keys[:4]):  # one machine line the release reads
        print(f"ROUTING: {json.dumps({k: routing[k] for k in keys})}")
    if summary["aggregated"]:
        nums = ", ".join(f"ADR-{n:03d}" for n in summary["adr_numbers"])
        print(f"{prefix}aggregated {summary['aggregated']} decision-drop(s): {nums}")
    else:
        print(f"{prefix}no decision-drops to aggregate")
    if summary["legacy_quarantined"]:
        print(
            format_quarantine_warning(
                summary["legacy_quarantined"], dry_run=args.dry_run
            ),
            file=sys.stderr,
        )
    if summary["kept_drops"]:  # one machine line the release reads (lib/release_aggregate)
        print(f"KEPT-DROPS: {json.dumps(summary['kept_drops'])}")
    for err in summary["errors"]:
        print(f"WARNING: {err}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
