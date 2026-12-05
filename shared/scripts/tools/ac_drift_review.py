#!/usr/bin/env python3
"""The drift reviewer: two isolated Sonnet calls per requirement, then a triage card for a finding (intent pyramid U3b).

    uv run shared/scripts/tools/ac_drift_review.py --project-root <path> [--fr FR-01.01 ...] [--emit-triage] [--evidence FILE] [--json]

Without ``--fr`` it reviews the requirements the code layer (D1, ``ac_drift``) routes. With ``--fr`` it reviews exactly those (a
calibration or a spot check: a requirement D1 did not route is reviewed too, with no flagged criteria). The model calls, the
validation of every answer and the fallback are in ``lib/ac_drift_review.py``; the instructions are the body of
``plugins/shipwright-compliance/agents/ac-drift-reviewer.md``.

``--dry-run`` prints the exact text of call 1 for each requirement and makes no model call. ``--catalog-file`` reads the criteria from
one markdown file in the U3a fixture shape instead of the project's specs; ``--intent-json F --intent-key K`` reads the capabilities
from a fixture entry instead of ``intent.md``. ``--emit-triage`` writes one card (source ``drift``, one per requirement, deduplicated)
for each ``drift`` answer; without it nothing is written except ``--evidence``.

Exit codes: 0 every selected requirement was checked (a finding is not a failure), 1 at least one was not checked (the reason is in
the output: model unavailable, invalid answer), 2 bad arguments or no readable criteria. Information only: nothing here edits a spec.
"""

from __future__ import annotations

import argparse
import json
import sys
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
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--fr", action="append", default=[])
    ap.add_argument("--catalog-file")
    ap.add_argument("--intent-json")
    ap.add_argument("--intent-key")
    ap.add_argument("--emit-triage", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--evidence")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.project_root).resolve()
    if not root.is_dir() or bool(args.intent_json) != bool(args.intent_key):
        print("ac_drift_review: need an existing --project-root, and --intent-json together with --intent-key", file=sys.stderr)
        return 2
    plugin = _compliance(_REPO)
    if not (args.catalog_file and args.intent_json) and str(plugin) not in sys.path:  # only the project readers need the plugin's modules
        sys.path.insert(0, str(plugin))
    from lib import ac_drift_review as review, ac_drift_review_inputs as inputs, ac_drift_review_model as model  # noqa: PLC0415
    try:
        catalog = inputs.fixture_catalog(Path(args.catalog_file)) if args.catalog_file else inputs.project_catalog(root)
        intent, note = (inputs.fixture_intent(Path(args.intent_json), args.intent_key), "") if args.intent_json else inputs.project_intent(root)
    except (ValueError, OSError, KeyError) as exc:
        print(f"ac_drift_review: cannot read the inputs: {type(exc).__name__}: {str(exc)[:150]}", file=sys.stderr)
        return 2
    routes = _routes(catalog)
    wanted = list(dict.fromkeys(args.fr)) or sorted(routes)
    unknown = [fr for fr in wanted if fr not in catalog["titles"]]
    if unknown:
        print("ac_drift_review: unknown requirement(s): " + ", ".join(unknown), file=sys.stderr)
        return 2
    if args.dry_run:
        for fr in wanted:
            print(review.call1_input({i: t for i, t in catalog["acs"].items() if i.rsplit(".AC", 1)[0] == fr}))
        return 0
    try:
        instructions = model.system_prompt(plugin.joinpath(*_AGENT))
    except review.ModelCallError as exc:
        print(f"ac_drift_review: cannot read the agent instructions: {str(exc)[:150]}", file=sys.stderr)
        return 2
    out, exit_code = [], 0
    for fr in wanted:
        trace: list = []
        res = review.review_fr(fr, catalog, intent, _recording(model.make_runner(instructions), trace), routes.get(fr, []))
        card = review.card_fields(res, catalog["titles"].get(fr, ""), catalog["fr_text"].get(fr, ""), intent["caps"])
        res["routed_by_code"] = fr in routes
        res["card"] = _emit(root, card) if (card and args.emit_triage) else ("would be written" if card else "none")
        res["trace"] = trace
        exit_code = exit_code or int(res["status"] != "checked")
        out.append(res)
    report = {"intent_note": note, "results": out}
    if args.evidence:
        Path(args.evidence).write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    for r in out:
        print(json.dumps({k: v for k, v in r.items() if k not in ("trace", "calls")}, ensure_ascii=True) if args.json else
              f"{r['fr']}: {r['status']} {r['verdict'] or r.get('reason', '')}" + (f" [{r['kind']}] {r['theme']}" if r["verdict"] == "drift" else "") + f" (card: {r['card']})")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
