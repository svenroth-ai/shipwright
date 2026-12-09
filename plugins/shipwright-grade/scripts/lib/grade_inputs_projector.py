"""grade_inputs_projector — map a RepoContext onto GradeInputs, then grade.

This is the cold-repo → ``GradeInputs`` projection. It reuses
``compute_grade`` **UNCHANGED** (loaded via ``engine_bridge``): the grader's
whole value is that a cold-repo grade equals the dashboard grade by
construction.

Dimensions (heuristic, best-available):
- **requirement traceability** / **change traceability** — from git history (G1).
- **maintainability** — static oversize-file ratio (local; G2 additive engine field).
- **dependency hygiene** — lockfile → SBOM license resolution (local; G2).
- **test health** — layered CI-JUnit / Scorecard-check / static-inventory tiers (G2).
- **security** — GitHub code-scanning SARIF (G2), network-only.

The G2 signals come from :mod:`signal_bundle`; the network-only dims (test-health
tiers 1-2, security) light only when ``--allow-network`` resolves an enrichable
target (see :mod:`network_policy`). **change reconciliation** stays n/a (the
Shipwright-only dimension) and is the ONE ``expected_dimensions`` entry, so the
honesty gate caps a cold grade at B ("minor gaps"), never A ("full control") — a
cold repo can't demonstrate that changed requirements are re-verified, so A is
authoritative-only. Every OTHER n/a dim stays a "control Shipwright would light up".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from authoritative import try_authoritative_grade
from engine_bridge import Engine, load_engine
from gh_bridge import GhRunner, run_gh
from network_policy import NetworkPolicy, recording_gh
from provenance_signal import provenance_event_count
from report_model import ReportModel, build_report_model, machine_caveats
from repo_context import RepoContext
from routing import decide_routing
from signal_bundle import SignalBundle, compute_signals

# Bound the coverage scan so a hostile/huge repo can't blow the budget.
_MAX_TEST_FILES_SCANNED = 200
_COVERAGE_READ_BYTES = 50_000


@dataclass(frozen=True)
class ProjectionExtras:
    static_test_inventory: str
    detail_overrides: dict[str, str]


@dataclass(frozen=True)
class GradeComputation:
    """A grade result plus the pre-engine intermediates the empirical harness
    (G5) records for offline record/replay.

    ``grade_inputs`` / ``report_extras`` are ``None`` for an **authoritative**
    grade (built from the target's own records, not a projected ``GradeInputs``);
    the empirical set is external OSS, so it is always heuristic and both are
    populated. ``report_extras`` holds exactly the ``build_report_model``
    side-inputs, so a cached ``GradeInputs`` re-grades to the identical model
    offline.
    """

    report: ReportModel
    grade_inputs: Any | None
    report_extras: dict[str, Any] | None


def _frameworks(context: RepoContext) -> list[str]:
    seen: list[str] = []
    for layer in ("unit", "integration", "e2e", "db"):
        info = context.test_frameworks.get(layer)
        if isinstance(info, dict):
            name = info.get("framework")
            if name and name not in seen:
                seen.append(str(name))
    return seen


def _static_inventory_line(context: RepoContext) -> str:
    frameworks = _frameworks(context)
    count = context.test_file_count
    if count == 0 and not frameworks:
        return ""
    fw = ", ".join(frameworks) if frameworks else "unknown framework"
    plural = "s" if count != 1 else ""
    line = f"{count} test file{plural} across {len(frameworks) or 1} framework"
    line += f" ({fw}) — present, not executed"
    if context.has_ci:
        line += "; CI workflow present"
    return line


def _feature_covered(feature: dict[str, Any], test_texts: list[str]) -> bool:
    """A feature is 'covered' iff a test references its **route-specific** signal.

    Uses the route (and its distinctive static segments), NOT the source module
    path: many features share one source file, so a module-path match would mark
    every route in that file covered off a single import — systematically
    over-counting coverage (the honesty-inflating failure mode). A feature with
    no distinctive route token is treated as not covered (conservative).
    """
    route = str(feature.get("route", "")).strip("/")
    needles: list[str] = []
    if route:
        needles.append(route)
        for seg in route.split("/"):
            if seg and seg[0] not in "{[:<*" and len(seg) >= 4:
                needles.append(seg)  # a static, discriminating path segment
    needles = [n for n in dict.fromkeys(needles) if len(n) >= 4]
    if not needles:
        return False
    return any(any(n in text for n in needles) for text in test_texts)


# Web-framework package names the reused route detectors know. A route detected
# inside a package with one of these names is the framework's OWN source, not an
# application's requirement — keyed on the PATH, not the detected `framework`
# LABEL, because the detector mislabels a framework's own shortcut decorators
# (flask's `@app.get(...)` matches the FastAPI regex → labelled "fastapi"), so a
# label-only check would let a phantom route in `src/flask/app.py` survive.
_FRAMEWORK_PACKAGE_NAMES = frozenset({
    "flask", "fastapi", "django", "starlette", "sanic", "tornado", "aiohttp",
    "express", "koa", "hapi", "fastify",
})


def _is_self_referential(feature: dict[str, Any]) -> bool:
    """True when a route was detected inside a web framework's OWN package source.

    A repo that *is* the framework (e.g. flask's `src/flask/*.py`) carries
    ``@app.route('/')`` / ``@app.get('/')`` in its docstrings and examples — the
    route regex matches those, inflating the requirement surface with phantom
    routes that are not the repo's application requirements (G6 root cause 4). The
    tell is structural: the route's ``source_file`` lives under a package named
    after a known framework — either the route's own detected ``framework`` label
    or any known-framework package on the path (robust to detector mislabels). An
    application that *uses* a framework keeps its routes in its own modules
    (``app/api.py``), so its requirement surface is never suppressed.
    """
    source = str(feature.get("source_file", "")).replace("\\", "/").lower()
    segments = source.split("/")
    framework = str(feature.get("framework", "")).strip().lower()
    if framework and framework in segments:
        return True
    return bool(_FRAMEWORK_PACKAGE_NAMES.intersection(segments))


def _requirement_features(context: RepoContext) -> list[dict[str, Any]]:
    """The genuine application requirement surface (self-referential routes dropped)."""
    return [f for f in context.features if not _is_self_referential(f)]


def _count_covered(context: RepoContext, features: list[dict[str, Any]]) -> int:
    if not features:
        return 0
    scanned = context.test_files[:_MAX_TEST_FILES_SCANNED]
    test_texts = [context.read_text(f, max_bytes=_COVERAGE_READ_BYTES) for f in scanned]
    return sum(1 for f in features if _feature_covered(f, test_texts))


def _local_only_policy() -> NetworkPolicy:
    return NetworkPolicy(
        enabled=False, requested=False, owner=None, repo=None,
        visibility="local-only", note="local-only (default)")


def project_inputs(
    context: RepoContext, engine: Engine, bundle: SignalBundle,
    *, network_enabled: bool = False,
) -> tuple[Any, ProjectionExtras]:
    """Map ``context`` + the G2 ``bundle`` onto a ``GradeInputs`` value + extras."""
    events = context.events
    events_total = len(events)
    fr_tagged = sum(1 for e in events if e.is_traced)
    # git-log #N provenance anti-correlates with quality (a squash-merge repo leaves
    # reference-free subjects — G6 rc3); network PR-association replaces it faithfully.
    with_provenance = sum(1 for e in events if e.has_provenance)
    cp = bundle.change_provenance
    if cp.measurable and cp.ratio is not None and events_total:
        with_provenance = provenance_event_count(cp.ratio, events_total)

    requirement_features = _requirement_features(context)
    frs_total = len(requirement_features)
    frs_covered = _count_covered(context, requirement_features)

    head = context.head_sha[:12] if context.head_sha else "unknown"
    mode = "network-enriched" if network_enabled else "local-only"
    verified_from = f"shipwright-grade heuristic @ {head} ({mode})"

    inputs = engine.GradeInputs(
        frs_total=frs_total,
        frs_covered=frs_covered,
        events_total=events_total,
        events_fr_tagged=fr_tagged,
        events_with_provenance=with_provenance,
        # Graded ONLY off trustworthy provenance (network PR-association); the local
        # git-log count above is kept raw + ungraded → n/a here (see GradeInputs).
        change_traceability_measurable=cp.measurable,
        # The always-dark Shipwright-only pillar → honesty gate caps a cold grade at
        # B; A is authoritative-only (module docstring + CALIBRATION.md). Heuristic-
        # only: the authoritative path sets its own expected_dimensions from real data.
        expected_dimensions=("change_reconciliation",),
        verified_from=verified_from,
        **bundle.grade_input_kwargs(),
    )

    inventory = _static_inventory_line(context)
    overrides: dict[str, str] = {}
    # The inventory line already reads "… — present, not executed"; use it as-is
    # for the n/a test-health detail (a scored tier overrides it below).
    overrides["test_health"] = inventory or "no test suite detected"
    # The bundle's honest per-dimension details win (a scored test-health tier
    # labels itself; security/deps/size carry their real signal state).
    overrides.update(bundle.detail_overrides())
    return inputs, ProjectionExtras(static_test_inventory=inventory,
                                    detail_overrides=overrides)


def grade_context(
    context: RepoContext,
    *,
    policy: NetworkPolicy | None = None,
    gh: GhRunner | None = None,
) -> ReportModel:
    """Full pipeline: signals → project → grade (engine unchanged) → view-model.

    ``policy`` defaults to **local-only** (no network); ``grade.py`` passes a
    resolved policy when ``--allow-network`` is set. Thin wrapper over
    :func:`grade_context_captured` — the public return is the ``.report`` field,
    byte-identical to the pre-G5 behaviour (see ``test_projector_capture``).
    """
    return grade_context_captured(context, policy=policy, gh=gh).report


def grade_context_captured(
    context: RepoContext,
    *,
    policy: NetworkPolicy | None = None,
    gh: GhRunner | None = None,
) -> GradeComputation:
    """Grade ``context`` and also expose the pre-engine ``GradeInputs`` + the
    ``build_report_model`` side-inputs, so the empirical harness (G5) can record
    a repo's projection once and re-grade it **offline** on replay.

    An authoritative grade returns ``grade_inputs=None`` / ``report_extras=None``
    (it is not a projected ``GradeInputs``); the recorder rejects that case
    explicitly rather than caching a divergent shape.
    """
    engine = load_engine()
    policy = policy or _local_only_policy()
    gh = recording_gh(gh or run_gh, policy)

    # Authoritative-vs-heuristic routing (plan §4 C-R4). A healthy, current
    # `.shipwright/` event log + RTM is graded from the target's OWN records; any
    # corrupt / partial / stale / degenerate case falls back to the heuristic
    # projection below, labelled. ``head_sha`` enables the staleness check.
    routing = decide_routing(context.root, head_sha=context.head_sha)
    if routing.detected_mode == "authoritative":
        authoritative = try_authoritative_grade(context, engine, routing, sent=tuple(policy.enrichments))
        if authoritative is not None:
            return GradeComputation(
                report=authoritative, grade_inputs=None, report_extras=None)

    bundle = compute_signals(context, policy, gh)
    inputs, extras = project_inputs(
        context, engine, bundle, network_enabled=policy.enabled)
    report = engine.compute_grade(inputs)
    report_extras: dict[str, Any] = {
        "target_display": context.root.name or "repository",
        "head_sha": context.head_sha or "",
        "events_truncated": context.events_truncated,
        "features_truncated": context.features_truncated,
        "detail_overrides": extras.detail_overrides,
        "static_test_inventory": extras.static_test_inventory,
        "provenance_overrides": bundle.provenance(),
        "network_enabled": policy.enabled,
        "network_note": policy.note,
        "network_enrichments": list(policy.enrichments),
        "caveats": list(machine_caveats(
            content=context.target.content, shallow=context.target.is_shallow,
            has_dependencies=bool(bundle.dependency.measurable
                                  or bundle.dependency.excluded_not_installed))),
        "routing": {
            "effective_mode": routing.effective_mode,
            "state": routing.state,
            "reason": routing.reason,
        },
    }
    model = build_report_model(
        grade_report=report,
        routing=routing,
        target_display=report_extras["target_display"],
        head_sha=report_extras["head_sha"],
        events_truncated=report_extras["events_truncated"],
        features_truncated=report_extras["features_truncated"],
        detail_overrides=report_extras["detail_overrides"],
        static_test_inventory=report_extras["static_test_inventory"],
        provenance_overrides=report_extras["provenance_overrides"],
        network_enabled=report_extras["network_enabled"],
        network_note=report_extras["network_note"],
        network_enrichments=tuple(report_extras["network_enrichments"]),
        caveats=tuple(report_extras["caveats"]),
    )
    return GradeComputation(
        report=model, grade_inputs=inputs, report_extras=report_extras)
