#!/usr/bin/env python3
"""Write one ADR to a per-run decision-drop file (iterate F3).

Since the unconditional-worktree refactor, iterate F3 no longer appends
directly to ``decision_log.md``. Two parallel iterates each running in their
own worktree would both compute ``max(existing ADR) + 1`` and claim the same
number — a silent collision discovered only at merge time.

Instead each iterate *drops* its ADR keyed by ``run_id`` (no number). The
sequential ``ADR-NNN`` is assigned at exactly one serialized point — the
``/shipwright-changelog`` release step — by ``aggregate_decisions.py``. This
mirrors the ``CHANGELOG-unreleased.d/`` drop pattern that already solved the
same race for changelog bullets.

The drop is JSON so ``aggregate_decisions.py`` can render it through the exact
same ``write_decision_log.format_entry()`` the direct-append path uses — zero
format drift between the two paths.

Filename: ``<run_id_sanitized>_<NNN>.json`` — ``NNN`` is the smallest unused
counter, claimed with ``O_EXCL`` so two ADRs from the same run never clobber.

CLI:
    uv run shared/scripts/tools/write_decision_drop.py \\
        --project-root . --run-id iterate-20260515-my-change \\
        --section "Iterate — change: my change" \\
        --title "Short title" \\
        --context "..." --decision "..." --consequences "..." \\
        --supersedes ADR-NNN[,ADR-NNN]|none --kind decision|finished-work \\
        [--rationale "..."] [--rejected "..."] \\
        [--architecture-impact component|data-flow|convention|none]
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
from datetime import date
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.adr_answers import KINDS, check_answers  # noqa: E402
from lib.adr_index import refresh_best_effort  # noqa: E402
from lib.adr_retention import RETENTION_RULE  # noqa: E402
from lib.adr_supersede import check_against_project  # noqa: E402
from lib.decision_drop_dedup import find_existing_drop, record_answers  # noqa: E402
from lib.decision_drops_index import refresh_best_effort as refresh_drops_index  # noqa: E402
from lib.iterate_entry import sanitize_run_id_for_filename  # noqa: E402
from tools.write_decision_log import (  # noqa: E402
    ADR_SPEC_FOLDER,
    FieldLengthError,
    enforce_field_length_limits,
)

DROP_DIRNAME = "decision-drops"  # under .shipwright/agent_docs/
_ARCHITECTURE_IMPACTS = ("component", "data-flow", "convention", "none")
_MAX_COUNTER = 1000


class DecisionDropError(RuntimeError):
    """Raised when a decision-drop cannot be written."""


def drop_dir(project_root: Path) -> Path:
    """Resolve ``.shipwright/agent_docs/decision-drops/`` under ``project_root``.

    Since iterate-2026-08-08-track-decision-drops the directory is TRACKED
    (only its local ``INDEX.md`` render + temp files stay gitignored), so the
    drop is written into the calling iterate's own worktree: F6 stages it,
    ships in that iterate's own PR — the per-tree model already used for
    ``shipwright_events.jsonl``/``reviews.json``. No longer redirected to the
    MAIN repo (that redirect existed only to survive `git worktree remove`
    destroying a *gitignored* file; git history is now what survives it).
    Kept in lock step with ``aggregate_decisions.drop_dir`` and
    ``decision_drops_index.drop_dir`` (drift = silently lost ADRs); pinned by
    ``test_decision_drop_ssot.py``'s ``_WORKTREE_LOCAL`` registry.
    """
    return Path(project_root) / ".shipwright" / "agent_docs" / DROP_DIRNAME


def _atomic_exclusive_write(target: Path, content: str) -> None:
    """Create ``target`` exclusively (O_EXCL) and write ``content``.

    Two callers racing for the same counter produce a deterministic result:
    exactly one wins, the loser gets ``FileExistsError`` and retries the next
    counter. Mirrors ``write_changelog_drop._atomic_exclusive_write``.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    # 0o600 (owner-only): a local, non-secret decision drop owned by the author.
    fd = os.open(target, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=True) as fh:
            fh.write(content.encode("utf-8"))
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(target)
        raise


def write_decision_drop(
    project_root: Path,
    *,
    run_id: str,
    section: str,
    title: str,
    context: str,
    decision: str,
    consequences: str,
    rationale: str = "",
    rejected: str = "",
    commit: str = "",
    architecture_impact: str = "none",
    spec_ref: str = "",
    supersedes: list[str] | str | None = None,
    kind: str | None = None,
) -> Path:
    """Write one ADR decision-drop. Returns the absolute path written.

    ``supersedes`` (replaced ADR ids, or ``none``) and ``kind`` (``decision`` or
    ``finished-work``) have no default answer: without both, nothing is written.

    Iterate A.3 hardens this path: each of context / decision / consequences /
    rationale / rejected must be within ``ADR_FIELD_MAX_CHARS``. Long-form
    prose belongs in ``spec_ref`` →
    ``.shipwright/planning/adr/<run_id_sanitized>-<slug>.md`` (named by
    run_id, never a hand-guessed number).
    """
    if not run_id.strip():
        raise DecisionDropError("run_id is empty")
    if not decision.strip():
        raise DecisionDropError("decision is empty")
    if architecture_impact not in _ARCHITECTURE_IMPACTS:
        raise DecisionDropError(
            f"unknown architecture_impact {architecture_impact!r}. "
            f"Allowed: {list(_ARCHITECTURE_IMPACTS)}"
        )

    try:
        enforce_field_length_limits(
            context=context, decision=decision, consequences=consequences,
            rationale=rationale, rejected=rejected,
        )
    except FieldLengthError as exc:
        raise DecisionDropError(str(exc)) from exc

    project_root = Path(project_root).resolve()
    try:  # checked against the log as it is now; the release checks again
        targets = check_answers(supersedes, kind, title)
        replaced = check_against_project(project_root, targets) if targets else []
    except (OSError, ValueError) as exc:
        raise DecisionDropError(str(exc)) from exc
    payload = {
        "run_id": run_id,
        "date": date.today().isoformat(),
        "section": section,
        "title": title,
        "context": context,
        "decision": decision,
        "consequences": consequences,
        "rationale": rationale,
        "rejected": rejected,
        "commit": commit,
        "architecture_impact": architecture_impact,
        "spec_ref": spec_ref,
    }
    payload["kind"] = kind
    if replaced:
        payload["supersedes"] = replaced
    else:  # its own key: a release tool without this question refuses an empty list
        payload["supersedes_none"] = True
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    dd = drop_dir(project_root)
    safe = sanitize_run_id_for_filename(run_id)
    # Idempotency: a re-run with identical (run_id, content) returns the existing
    # drop instead of claiming a new counter (whole-bundle retry safety).
    existing = find_existing_drop(dd, safe, payload)
    if existing is not None:
        record_answers(existing, payload)
        return existing
    for counter in range(1, _MAX_COUNTER):
        candidate = dd / f"{safe}_{counter:03d}.json"
        try:
            _atomic_exclusive_write(candidate, text)
            return candidate
        except FileExistsError:
            continue
    raise DecisionDropError(
        f"too many decision-drops for run_id={run_id} (counter overflow)"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write one ADR decision-drop for iterate F3.", epilog=RETENTION_RULE)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--section", required=True, help="Section reference")
    parser.add_argument("--title", required=True, help="Short ADR title")
    parser.add_argument("--context", required=True)
    parser.add_argument("--decision", required=True)
    parser.add_argument("--consequences", required=True)
    parser.add_argument("--rationale", default="")
    parser.add_argument("--rejected", default="", help="Rejected alternatives")
    parser.add_argument(
        "--commit",
        default="",
        help="Commit hash if known (usually unknown at F3 — left blank)",
    )
    parser.add_argument(
        "--architecture-impact",
        default="none",
        choices=list(_ARCHITECTURE_IMPACTS),
    )
    parser.add_argument(
        "--spec-ref",
        default="",
        help=(
            "Optional path (relative to project root) to long-form ADR spec — "
            f"convention: {ADR_SPEC_FOLDER}/<run_id_sanitized>-<slug>.md "
            "(flat, one file per ADR, named by run_id). Rendered as a "
            "`**Details:** [...]` link in the aggregated decision_log.md."
        ),
    )
    parser.add_argument("--supersedes", action="append",
                        help="required: ADR-NNN[,ADR-NNN] this decision replaces, or none")
    parser.add_argument("--kind", help=f"required: {' or '.join(KINDS)} (finished work stays out of the in-force index)")
    args = parser.parse_args(argv)

    try:
        path = write_decision_drop(
            Path(args.project_root),
            run_id=args.run_id,
            section=args.section,
            title=args.title,
            context=args.context,
            decision=args.decision,
            consequences=args.consequences,
            rationale=args.rationale,
            rejected=args.rejected,
            commit=args.commit,
            architecture_impact=args.architecture_impact,
            spec_ref=args.spec_ref,
            supersedes=args.supersedes,
            kind=args.kind,
        )
    except DecisionDropError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    display = path.relative_to(Path(args.project_root).resolve())
    print(str(display))
    print(
        f"decision-drop written for run_id={args.run_id} — ADR-NNN assigned "
        "at /shipwright-changelog release time.",
        file=sys.stderr,
    )

    # Refresh INDEX.md at F3 so the index row ships in the SAME COMMIT as the ADR
    # spec file; F6 must `git add` the drop explicitly (this checkout, no redirect).
    warning = refresh_best_effort(Path(args.project_root))
    if warning:
        print(f"WARNING: decision-drop written, but {warning}", file=sys.stderr)

    # The decision-drops directory just gained a file — refresh its own LOCAL,
    # gitignored index too (lib/decision_drops_index.py), same split as above.
    drops_warning = refresh_drops_index(Path(args.project_root))
    if drops_warning:
        print(f"WARNING: decision-drop written, but {drops_warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
