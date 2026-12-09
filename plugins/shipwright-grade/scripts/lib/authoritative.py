"""authoritative — grade a target from its OWN ``.shipwright/`` records (G4).

When routing detects a healthy ``.shipwright/`` event log + RTM (plan §4 C-R4),
the honest grade is the one Shipwright itself would compute — not a heuristic
projection from git history. :func:`try_authoritative_grade` reuses the compliance
adapter (``collect_all`` → ``build_grade_inputs``) and the **same** ``compute_grade``
engine the dashboard uses, so an authoritative grader-grade equals the dashboard
grade by construction.

Fail-safe by design: **any** failure — the adapter is unavailable, ``collect_all``
raises on a corrupt/partial log, or the collected data carries no gradeable
records (an empty/stale ``.shipwright/`` that merely looked structurally valid) —
returns ``None`` so the caller falls back to the labelled heuristic path. It never
raises and never grades authoritatively off degenerate data.
"""

from __future__ import annotations

import dataclasses
import inspect
from itertools import islice
from pathlib import Path
from typing import Any

from dependency_signal import committed_dependencies
from engine_bridge import Engine, EngineUnavailableError
from git_exec import run_git
from report_model import ReportModel, build_report_model, machine_caveats
from repo_context import RepoContext
from reuse_bridge import load_collect_dependencies, load_compliance_ingest
from routing import RoutingDecision, real_dir
from synthetic_projection import MAX_LOG_BYTES
try:
    import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[4] / "shared" / "scripts" / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402
except ImportError:  # stale or absent shared tree: keep this module usable
    _sp = None

_MODE_AUTHORITATIVE = "authoritative"

# Authoritative ingestion routes the TARGET's event log into the cross-plugin
# compliance ``collect_all`` reader, which was written for a TRUSTED, self-owned
# ``.shipwright/`` and reads the event log unbounded. A hostile CLONE could ship a
# giant ``shipwright_events.jsonl`` to amplify it into multi-GB of Python objects
# (OOM). We refuse the authoritative path above this size and fall back to the
# heuristic projection (whose reads are byte-bounded). A real Shipwright log is a
# few hundred KB per year of history, so 10 MB is a generous ceiling.
_MAX_AUTHORITATIVE_EVENTLOG_BYTES = 10_000_000
# The per-run layout adds a folder a hostile clone can fill: bound the TOTAL bytes and the file COUNT
# of the readable event folders too (quarantine holds raw damaged bytes and is never read).
_MAX_AUTHORITATIVE_EVENT_FILES = 5_000
_EVENT_FOLDERS = (".shipwright/events/drops", ".shipwright/events/archive")

# Per-dimension authoritative provenance sources (replace the heuristic
# "deferred to G2" placeholders in report_model._DIM_META). ``disabled`` is empty:
# in authoritative mode the target's own records are read directly, so a dimension
# is n/a only because the records genuinely carry no such signal — not "dark".
_AUTHORITATIVE_SOURCES: dict[str, str] = {
    "requirement_traceability": "Shipwright RTM + event log (authoritative)",
    "test_health": "Shipwright test-run events (authoritative)",
    "change_traceability": "Shipwright event-log provenance (authoritative)",
    "change_reconciliation": "Shipwright per-FR behaviour reconciliation (authoritative)",
    "security": "Shipwright CI security summary (authoritative)",
    "maintainability": "Shipwright bloat ratchet baseline (authoritative)",
    "dependency_hygiene": "Shipwright SBOM (authoritative)",
}


def _has_gradeable_records(data: Any) -> bool:
    """True when the collected data carries something real to grade.

    A structurally-valid-but-empty/stale ``.shipwright/`` (no work events and no
    declared requirements) is NOT authoritatively gradeable — grading it off the
    engine's all-n/a defaults would misrepresent an empty log as a real posture.
    """
    events = getattr(data, "work_events", None) or []
    requirements = getattr(data, "requirements", None) or []
    return bool(events) or bool(requirements)


def _authoritative_provenance() -> dict[str, dict]:
    return {key: {"source": src, "disabled": ()}
            for key, src in _AUTHORITATIVE_SOURCES.items()}


def _eventlog_over_cap(root: Path) -> bool:
    """True when the target's event log exceeds the authoritative size ceiling."""
    total = 0  # folder bytes only: each legacy log keeps its own per-file ceiling
    for cand in (root / ("shipwright_events.jsonl" if _sp is None else _sp.rel("events")), root / ".shipwright" / "events.jsonl"):
        try:
            if cand.is_file() and cand.stat().st_size > _MAX_AUTHORITATIVE_EVENTLOG_BYTES:
                return True
        except OSError:  # pragma: no cover - defensive
            continue
    seen = 0
    try:
        for d in _EVENT_FOLDERS:  # lazy: a hostile clone with millions of files costs at most cap+1 entries
            if not real_dir(root, d):
                continue
            for p in islice((root / d).glob("*.jsonl"), _MAX_AUTHORITATIVE_EVENT_FILES + 1 - seen):
                seen += 1  # EVERY entry spends budget: folders/symlinks named *.jsonl must not dodge the cap
                if p.is_file() and not p.is_symlink():
                    total += p.stat().st_size
        return seen > _MAX_AUTHORITATIVE_EVENT_FILES or total > _MAX_AUTHORITATIVE_EVENTLOG_BYTES
    except OSError:  # pragma: no cover - defensive
        return True


def _hardened_git(args: list[str], cwd: Path, *, timeout: int = 30) -> tuple[int, str]:
    """The compliance reader's one ``git log``, run by the grader's hardened runner.

    Same flags as every other git call of the grader and the same output cap as the
    history of a grade made from the outside, so a hostile history cannot buffer more.
    """
    return run_git(args, cwd, timeout=timeout, max_bytes=MAX_LOG_BYTES)


def try_authoritative_grade(
    context: RepoContext, engine: Engine, routing: RoutingDecision,
    *, sent: tuple[str, ...] = (),
) -> ReportModel | None:
    """Grade ``context`` from its own ``.shipwright/`` records, or ``None``.

    Returns ``None`` (→ heuristic fallback) on any adapter/collection failure,
    an oversize event log (untrusted-clone OOM guard), or records that carry
    nothing gradeable. ``sent`` is what already left the machine (the clone, the
    visibility question): the report states it although it grades from records.
    """
    # Bound the cross-plugin exposure BEFORE handing the log to the unbounded
    # compliance reader — a hostile clone could otherwise OOM the process.
    if _eventlog_over_cap(context.root):
        return None
    try:
        collect_all, build_grade_inputs = load_compliance_ingest()
    except Exception:  # noqa: BLE001 — the adapter is unavailable: fall back as before
        return None
    params = inspect.signature(collect_all).parameters
    if "git_runner" not in params and not any(p.kind is p.VAR_KEYWORD for p in params.values()):
        # An older compliance plugin would start git itself, unhardened. Never run it that way and
        # never turn the grade into an estimate without a word.
        raise EngineUnavailableError(
            "the installed shipwright-compliance plugin is older than this grader and cannot take its "
            "hardened git runner: update the plugins together")
    try:
        data = collect_all(context.root, git_runner=_hardened_git)
        if not _has_gradeable_records(data):
            return None
        if context.installed_root != context.root:  # the copy has no installed packages
            data.dependencies = committed_dependencies(
                context.root, context.installed_root, load_collect_dependencies())
        inputs = build_grade_inputs(data)
        report = engine.compute_grade(inputs)
        authoritative_routing = dataclasses.replace(
            routing,
            effective_mode=_MODE_AUTHORITATIVE,
            reason="graded from the target's own .shipwright/ records (authoritative)",
        )
        return build_report_model(
            grade_report=report,
            routing=authoritative_routing,
            target_display=context.root.name or "repository",
            head_sha=context.head_sha,
            events_truncated=context.events_truncated,
            features_truncated=context.features_truncated,
            # The engine's dimension details ARE the authoritative signal — no
            # heuristic detail overrides; only the provenance source strings change.
            provenance_overrides=_authoritative_provenance(),
            static_test_inventory="",
            network_enabled=False,
            network_note="authoritative — graded from the target's own .shipwright/ records",
            network_enrichments=sent,
            caveats=machine_caveats(context.target, bool(data.dependencies)),
        )
    except Exception:  # noqa: BLE001 — fail safe to the heuristic path on ANY error
        return None
