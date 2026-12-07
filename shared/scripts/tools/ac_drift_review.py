#!/usr/bin/env python3
"""The drift reviewer: independent readings by two isolated Sonnet calls each, agreement rule, then a low-severity triage card (intent pyramid U3b).

    uv run shared/scripts/tools/ac_drift_review.py --project-root <path> [--changed-since BASE_REF [--event-json F] [--max-frs N]] [--fr FR-01.01 ...] [--emit-triage] [--evidence FILE] [--json]

A reading is two isolated model calls (``lib/ac_drift_review.py``). A card is written only when a second, independent reading also says
``drift`` and names the same theme (``lib/ac_drift_agree.py``); a theme one reading names alone is dropped. Which requirements:
``--changed-since BASE_REF`` reviews the requirements the change since that ref touches (spec criteria added, reworded or removed,
the iterate record of ``--event-json``, FR ids in the diff outside ``.shipwright/``; ``lib/ac_drift_touched.py``), at most ``--max-frs``
(default 12; the rest is named on stderr); ``--fr`` adds named ones; with neither, the requirements the code layer (D1, ``ac_drift``)
routes. The instructions are the body of ``plugins/shipwright-compliance/agents/ac-drift-reviewer.md``.

``--dry-run`` prints the exact text of call 1 for each requirement and makes no model call. ``--catalog-file`` reads the criteria from
one markdown file in the U3a fixture shape instead of the project's specs; ``--intent-json F --intent-key K`` reads the capabilities
from a fixture entry instead of ``intent.md``. ``--emit-triage`` writes one card (source ``drift``, severity ``low``, one per requirement,
deduplicated) for each agreed ``drift``; without it nothing is written except ``--evidence``.

Exit codes: 0 every selected requirement was checked and every card was written (a finding is not a failure), 1 at least one requirement
was not checked (model unavailable, invalid answer) or a card could not be written (the reason is in the output), 2 bad arguments or no
readable criteria. Information only: nothing here edits a spec.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

_TOOLS = Path(__file__).resolve().parent
_SHARED = _TOOLS.parent  # shared/scripts
_REPO = _TOOLS.parents[2]
_AGENT = ("agents", "ac-drift-reviewer.md")
for _p in (str(_SHARED), str(_TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _compliance(base: Path) -> Path:
    from intent_drift_sweep import compliance_plugin  # noqa: PLC0415 - the sibling tool owns the plugin layouts
    return compliance_plugin(base)


def _routes(catalog: dict) -> dict[str, list[str]]:
    """``{routed FR: flagged criterion ids}`` and, for every other FR, nothing (D1 in code, ``ac_drift``)."""
    from lib import ac_drift  # noqa: PLC0415
    results = ac_drift.analyse_frs(catalog["acs"], catalog["titles"], catalog["fr_text"], ac_drift.load_config())
    return {r["fr"]: list(r["flagged"]) for r in results if r["routed"]}


def _touched(root: Path, args, catalog: dict) -> dict:
    """The requirements the change since ``--changed-since`` touches (``lib.ac_drift_touched``): spec text, the iterate record, FR ids in the diff."""
    from lib import ac_drift_review_inputs as inputs, ac_drift_touched as touched  # noqa: PLC0415
    if args.catalog_file:
        raise ValueError("--changed-since reads the project's own specs, not a --catalog-file")
    event = json.loads(Path(args.event_json).read_text(encoding="utf-8")) if args.event_json else {}
    if not isinstance(event, dict):
        raise ValueError("--event-json must hold a JSON object")
    try:
        old = inputs.project_catalog(root, args.changed_since)
    except ValueError:
        old = None   # the base has no readable spec: every requirement is new
    found = touched.select(touched.from_specs(old, catalog), touched.from_event(event), touched.from_diff(inputs.change_diff(root, args.changed_since)),
                           catalog, args.max_frs or touched.MAX_FRS)
    return found


def _emit(root: Path, card: dict) -> str:
    """Append the card; ``new:<id>``, ``duplicate`` or ``skipped: <why>``. Never raises."""
    try:
        from lib.drift_anchor import is_shipwright_project  # noqa: PLC0415
        if not is_shipwright_project(root):
            return "skipped: not a Shipwright project"
        import triage  # noqa: PLC0415
        new_id = triage.append_triage_item_idempotent(root, match_commit=False, window_seconds=None,
                                                      to_outbox=triage.should_route_to_outbox(root), **card)
        return f"new:{new_id}" if new_id else "duplicate"
    except Exception as exc:  # noqa: BLE001 - a card that cannot be written must not hide the review
        return f"skipped: {type(exc).__name__}: {str(exc)[:100]}"


def _recording(run, trace: list):
    def wrapped(user: str):
        entry = {"user": user}
        trace.append(entry)
        reply = run(user)
        entry["reply"] = reply["text"] if isinstance(reply, dict) else reply
        return reply
    return wrapped


def main(argv: list[str] | None = None) -> int:
    """Run the tool; an in-process caller (a test) gets ``sys.path`` and the modules the plugin imports back as they were."""
    path_before, modules_before = list(sys.path), set(sys.modules)
    try:
        return _main(argv)
    finally:
        sys.path[:] = path_before
        plugin = str(_compliance(_REPO))
        for name in set(sys.modules) - modules_before:
            mod = sys.modules.get(name)
            where = [str(getattr(mod, "__file__", "") or "")] + [str(p) for p in getattr(mod, "__path__", [])]
            if name.split(".")[0] in ("scripts", "lib") and any(w.startswith(plugin) for w in where):  # only what the plugin brought in; shared/scripts/lib stays
                del sys.modules[name]


def _main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--fr", action="append", default=[])
    ap.add_argument("--catalog-file")
    ap.add_argument("--intent-json")
    ap.add_argument("--intent-key")
    ap.add_argument("--emit-triage", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--evidence")
    ap.add_argument("--changed-since", metavar="BASE_REF")
    ap.add_argument("--event-json")
    ap.add_argument("--max-frs", type=int, default=0)
    ap.add_argument("--deadline-seconds", type=float, default=None)   # default 480 with --changed-since (the iterate call), none for a manual or calibration run
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.project_root).resolve()
    if not root.is_dir() or bool(args.intent_json) != bool(args.intent_key) or args.max_frs < 0 or (args.changed_since or "x").startswith("-"):
        print("ac_drift_review: need an existing --project-root, --intent-json together with --intent-key, --max-frs of 0 or more, and a --changed-since ref that does not start with a dash", file=sys.stderr)
        return 2
    plugin = _compliance(_REPO)
    if not (args.catalog_file and args.intent_json) and str(plugin) not in sys.path:  # only the project readers need the plugin's modules
        sys.path.insert(0, str(plugin))
    from lib import ac_drift_agree as agree, ac_drift_review as review, ac_drift_review_inputs as inputs, ac_drift_review_model as model  # noqa: PLC0415
    try:
        catalog = inputs.fixture_catalog(Path(args.catalog_file)) if args.catalog_file else inputs.project_catalog(root)
        intent, note = (inputs.fixture_intent(Path(args.intent_json), args.intent_key), "") if args.intent_json else inputs.project_intent(root)
    except (ValueError, OSError, KeyError) as exc:
        print(f"ac_drift_review: cannot read the inputs: {type(exc).__name__}: {str(exc)[:150]}", file=sys.stderr)
        return 0 if args.changed_since and not args.catalog_file and not args.intent_json else 2   # after a change, a project without readable criteria has nothing to review: not applicable, never a failure
    if args.changed_since and note and not args.intent_json:   # unmeasured setting: without capabilities and non-goals the comparison is the one that over-flags short descriptions
        print(f"ac_drift_review: not applicable after a change: {note}", file=sys.stderr)
        return 0
    routes = _routes(catalog)
    touched: dict = {"frs": [], "over_limit": []}
    if args.changed_since:
        try:
            touched = _touched(root, args, catalog)
        except (ValueError, OSError, RuntimeError, KeyError) as exc:
            print(f"ac_drift_review: cannot work out what the change touches: {type(exc).__name__}: {str(exc)[:150]}", file=sys.stderr)
            return 2
    why = {e["fr"]: e for e in touched["frs"]}
    wanted = list(dict.fromkeys([*args.fr, *why])) or ([] if args.changed_since else sorted(routes))
    unknown = [fr for fr in wanted if fr not in catalog["titles"]]
    if unknown:
        print("ac_drift_review: unknown requirement(s): " + ", ".join(unknown), file=sys.stderr)
        return 2
    if not wanted:   # nothing to review: no model, no agent file needed
        if args.evidence:
            Path(args.evidence).write_text(json.dumps({"intent_note": note, "touched": touched, "results": []}, indent=2) + "\n", encoding="utf-8")
        return 0
    if args.dry_run:
        for fr in wanted:
            print(review.call1_input({i: t for i, t in catalog["acs"].items() if i.rsplit(".AC", 1)[0] == fr}))
        return 0
    try:
        instructions = model.system_prompt(plugin.joinpath(*_AGENT))
    except review.ModelCallError as exc:
        print(f"ac_drift_review: cannot read the agent instructions: {str(exc)[:150]}", file=sys.stderr)
        return 2
    out, exit_code, stopped = [], 0, ""
    budget = args.deadline_seconds if args.deadline_seconds is not None else (480.0 if args.changed_since else float("inf"))
    deadline = time.monotonic() + budget
    call_timeout = lambda: max(1.0, min(model.TIMEOUT_SECONDS, deadline - time.monotonic()))   # noqa: E731 - a call never outlives the deadline by more than a second
    for fr in wanted:
        if not stopped and time.monotonic() > deadline:
            stopped = f"the deadline of {budget:.0f} s passed"
        if stopped:   # no model call any more: the rest is named, never silently dropped
            out.append({"fr": fr, "status": "not_checked", "verdict": None, "reason": f"stopped: {stopped}", "card": "none", "touched_by": why.get(fr, {}).get("sources", [])})
            exit_code = 1
            continue
        trace: list = []
        res = agree.review_fr_agreed(fr, catalog, intent, _recording(lambda user: model.make_runner(instructions, timeout=call_timeout())(user), trace), routes.get(fr, []))
        card = review.card_fields(res, catalog["titles"].get(fr, ""), catalog["fr_text"].get(fr, ""), intent["caps"])
        res["routed_by_code"] = fr in routes
        res["touched_by"] = why.get(fr, {}).get("sources", [])
        res["card"] = _emit(root, card) if (card and args.emit_triage) else ("would be written" if card else "none")
        res["trace"] = trace
        exit_code = exit_code or int(res["status"] != "checked" or res["card"].startswith("skipped"))   # a card that could not be written is a failure too
        out.append(res)
        if res["status"] != "checked" and any("error" in c and "valid" not in c for c in res.get("calls", [])):
            stopped = "a model call failed in transport (not installed, timed out, API error)"   # circuit breaker: a dead model would cost 600 s per call for every remaining requirement
    if touched["over_limit"]:
        print("ac_drift_review: not reviewed (over the limit of " + str(len(touched["frs"])) + "): " + ", ".join(touched["over_limit"]), file=sys.stderr)
    report = {"intent_note": note, "touched": touched, "results": out}
    if args.evidence:
        Path(args.evidence).write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    for r in out:
        print(json.dumps({k: v for k, v in r.items() if k not in ("trace", "calls", "passes")}, ensure_ascii=True) if args.json else
              f"{r['fr']}: {r['status']} {r['verdict'] or r.get('reason', '')}" + (f" [{r['kind']}] {r['theme']}" if r["verdict"] == "drift" else "") + f" (card: {r['card']})")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
