"""Write a run's plan stub: ``.shipwright/planning/iterate/<run_id>/plan.md`` (one filename convention).

    uv run shared/scripts/tools/write_plan_stub.py --project-root . --run-id RID \
        --goal "WHAT the run delivers" --reason "WHY it is needed" --ref "PR/plan/brief reference" \
        [--tiny] [--ac FR-01.03.AC05 ...] [--gap-fr FR-01.11] [--ac-decision decided.json]

    uv run shared/scripts/tools/write_plan_stub.py --project-root . --from-json stub.json
        # stub.json: {"run_id","goal","reason","ref","tiny","ac":[...],"gap_fr","ac_decision","force"} - free text
        # never passes through a shell command line (flags given explicitly win over the file)

Three lines (goal = WHAT, reason = WHY, reference); ``--tiny`` writes one line; a run that changes
an AC (``--ac``) or declares a catalog gap (``--gap-fr``) gets the full stub. F5b stamps the file's
path on the event as ``plan_path`` when it exists. Refuses to overwrite an existing stub.

``--ac-decision`` takes the file ``ac_decision.py --out`` wrote (status ok): the stub then carries the frozen AC
copy (one line per item, the per-AC decisions) and is always the full stub. The authoritative freeze is an
append-only record next to it (``ac-record.jsonl``, :mod:`lib.ac_record`). A verified form repair or
an approved replacement appends a ``superseded`` line. The iterate freezes before the build; F5b only stamps the path.

    uv run shared/scripts/tools/write_plan_stub.py --project-root . --run-id RID --repair-ac-shape repair.json

``repair.json`` holds exactly ``{"item": 0, "old_text": "...", "new_text": "Given ..., when ..., then ..."}``.
Only a malformed frozen add/change can be repaired. With the operator's environment opt-in
``SHIPWRIGHT_AC_SHAPE_REVIEW=1``, two isolated, tool-free Claude CLI sessions each receive just the
two sentences and must agree on equivalence. No local verdict supplied by the caller is accepted. Exit 2 on invalid input,
no opt-in, unavailable review or a verdict other than equivalent.

Changing the frozen declaration through the normal writer requires a signed answer, even with ``--force``.
On exit 10 the writer prints a JSON question, which the operator answers through ``ac_decision.py answer``.
Pass the operator's answer on retry with ``--freeze-answers answers.json``. The approval is bound to the
run, current record and exact replacement; ``--force`` alone only overwrites the plan stub.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.ac_decision import ac_body, frozen_fields, stub_lines  # noqa: E402
from lib.ac_freeze_revision import replacement_approved, replacement_question, review_shape  # noqa: E402
from lib.ac_mode import is_safe_run_id  # noqa: E402
from lib.ac_record import append_record, history_for_write, record_path  # noqa: E402
from lib.ac_wording import wording_violations  # noqa: E402
from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.file_lock import FileLock, LockTimeout  # noqa: E402
from lib.fr_criterion_shape import CRITERION_FORM, is_well_formed_new_criterion  # noqa: E402
from lib.shipwright_paths import lock_beside  # noqa: E402
from lib.spec_chain import plan_rel_path, render_stub, stub_kind  # noqa: E402


def _repair_shape(root: str, run_id: str, review_file: str) -> dict:
    review = json.loads(Path(review_file).read_text(encoding="utf-8"))
    fields = {"item", "old_text", "new_text"}
    if (not isinstance(review, dict) or review.keys() != fields or type(review["item"]) is not int
            or not all(isinstance(review[k], str) and review[k].strip() for k in fields - {"item"})):
        raise ValueError("expected {item: integer, old_text, new_text}")
    history = record_path(root, run_id)
    raw, records = history_for_write(history)
    if not records:
        raise ValueError("no complete frozen record to repair")
    last = records[-1]
    result = _record_result(last)
    items = result["resolved_items"]
    n, old, new = review["item"], review["old_text"], review["new_text"].strip()
    if not 0 <= n < len(items) or items[n].get("kind") not in ("add", "change"):
        raise ValueError("item must be the zero-based position of a frozen add or change")
    prior_repair = last.get("shape_repair", {})
    if not isinstance(prior_repair, dict):
        raise ValueError("existing AC freeze has an invalid repair record")
    if prior_repair.get("item") == n and prior_repair.get("old_text") == old and items[n].get("new_text") == new:
        with _freeze_lock(root, run_id):
            if history.read_bytes() != raw:
                raise ValueError("the frozen record changed; read the current wording again")
            _repair_stub(root, run_id, _record_result(last))
        return last
    if items[n].get("new_text") != old or is_well_formed_new_criterion(ac_body(old)):
        raise ValueError("old_text must exactly match the currently frozen, malformed new_text")
    if not is_well_formed_new_criterion(ac_body(new)):
        raise ValueError(f"new_text must use the form {CRITERION_FORM}")
    if bad := wording_violations(new):
        raise ValueError("new_text must read as an outcome: " + "; ".join(bad))
    if os.environ.get("SHIPWRIGHT_AC_SHAPE_REVIEW") != "1":
        raise ValueError("wording review is not enabled; ask the operator before replacing the freeze")
    reason = review_shape(old, new)
    with _freeze_lock(root, run_id):
        if history.read_bytes() != raw:
            raise ValueError("the frozen record changed during review; review the current wording again")
        items[n] = {**items[n], "new_text": new}
        result = _record_result(last)
        stub = Path(root) / plan_rel_path(run_id)
        body = _repair_body(stub, result)
        rec = append_record(root, run_id, result, shape_repair={"item": n, "old_text": old, "reason": reason})
        durable_atomic_write(stub, body)
        return rec


def _record_result(record: dict) -> dict:
    items, decisions, unattended = record.get("items"), record.get("decisions"), record.get("unattended")
    if (not isinstance(items, list) or not isinstance(decisions, list) or len(items) != len(decisions)
            or not all(isinstance(row, dict) for row in items + decisions) or not isinstance(unattended, bool)):
        raise ValueError("existing AC freeze has no usable items and decisions")
    return {"resolved_items": items, "ac_decisions": decisions, "unattended": unattended}


def _repair_body(stub: Path, result: dict) -> str:
    body = "\n".join(line for line in stub.read_text(encoding="utf-8").split("\n")
                     if not line.startswith(("AC item: ", "AC decisions: ")))
    return body.rstrip("\n") + "\n" + "\n".join(stub_lines(result)) + "\n"


def _repair_stub(root: str, run_id: str, result: dict) -> None:
    stub = Path(root) / plan_rel_path(run_id)
    durable_atomic_write(stub, _repair_body(stub, result))


def _freeze_lock(root: str, run_id: str) -> FileLock:
    return FileLock(lock_beside(Path(root) / ".shipwright" / "runtime" / "ac-freeze-locks" / run_id))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--from-json", default="", help="JSON file with run_id/goal/reason/ref/tiny/ac/gap_fr/force (free text never on a command line)")
    ap.add_argument("--run-id", default="")
    ap.add_argument("--goal", default="")
    ap.add_argument("--reason", default="")
    ap.add_argument("--ref", default="")
    ap.add_argument("--tiny", action="store_true")
    ap.add_argument("--ac", action="append", default=[])
    ap.add_argument("--gap-fr", default="")
    ap.add_argument("--ac-decision", default="", help="decided.json from ac_decision.py --out (status ok): adds the frozen AC record")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--repair-ac-shape", default="", help="JSON proposal for a sentence-form-only repair")
    ap.add_argument("--freeze-answers", default="", help="operator-signed answer to a frozen replacement question")
    args = ap.parse_args()
    if args.repair_ac_shape:
        if not is_safe_run_id(args.run_id):
            ap.error("--run-id must be a plain run id (letters, digits, '_', '.', '-')")
        if any((args.from_json, args.goal, args.reason, args.ref, args.tiny, args.ac, args.gap_fr, args.ac_decision, args.force, args.freeze_answers)):
            ap.error("--repair-ac-shape combines only with --project-root and --run-id")
        try:
            rec = _repair_shape(args.project_root, args.run_id, args.repair_ac_shape)
        except (OSError, ValueError, LockTimeout) as exc:
            ap.error(f"--repair-ac-shape: {exc}")
        print(json.dumps({"status": "ok", "run_id": args.run_id, "seq": rec["seq"], **rec["shape_repair"]}))
        return 0
    if args.from_json:
        try:
            data = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            ap.error(f"--from-json unreadable: {exc}")
        if not isinstance(data, dict):
            ap.error("--from-json must hold a JSON object")
        if not args.ac_decision and data.get("ac_decision"):
            args.ac_decision = str(data["ac_decision"])
        for key in ("run_id", "goal", "reason", "ref", "gap_fr"):
            if not getattr(args, key) and data.get(key):
                setattr(args, key, str(data[key]))
        args.tiny = args.tiny or bool(data.get("tiny"))
        args.force = args.force or bool(data.get("force"))
        if not args.ac and isinstance(data.get("ac"), list):
            args.ac = [str(a) for a in data["ac"]]
    for key in ("run_id", "goal", "reason", "ref"):
        if not getattr(args, key):
            ap.error(f"{key.replace('_', '-')} is required (flag or --from-json)")
    if not is_safe_run_id(args.run_id):
        ap.error("--run-id must be a plain run id (letters, digits, '_', '.', '-')")
    try:
        with _freeze_lock(args.project_root, args.run_id):
            return _write_stub(ap, args)
    except (OSError, ValueError, LockTimeout) as exc:
        ap.error(f"cannot write plan stub: {exc}")


def _write_stub(ap: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    target = Path(args.project_root) / plan_rel_path(args.run_id)
    if target.exists() and not args.force:
        print(f"write_plan_stub: {target} exists (use --force to replace)", file=sys.stderr)
        return 1
    decided: dict = {}
    if args.ac_decision:
        try:
            decided = json.loads(Path(args.ac_decision).read_text(encoding="utf-8"))
            if decided.get("status") == "skipped":  # off, or an environment fault: no AC stub, no error (F11 still warns for an observable diff)
                decided = {}
            elif decided.get("status") != "ok":
                raise ValueError(f"status is {decided.get('status')!r}, not 'ok' (answer the questions first)")
            if decided and decided.get("run_id") != args.run_id:
                raise ValueError(f"it was made for run {decided.get('run_id')!r}, not {args.run_id!r} (run ac_decision.py again with --run-id {args.run_id})")
        except (OSError, ValueError, KeyError, AttributeError) as exc:
            ap.error(f"--ac-decision unusable: {exc}")
    raw, prior = history_for_write(record_path(args.project_root, args.run_id))
    last = prior[-1] if prior else None
    approval = None
    write_record = bool(decided)
    if last is not None and not decided:
        decided = _record_result(last)
    if decided:
        rows = decided.get("resolved_items")
        decisions = decided.get("ac_decisions")
        if not (isinstance(rows, list) and rows and isinstance(decisions, list) and len(rows) == len(decisions)
                and all(isinstance(row, dict) for row in rows + decisions)):
            ap.error("--ac-decision must contain one decision per frozen item")
        if last and not (isinstance(last.get("items"), list) and isinstance(last.get("decisions"), list)
                         and len(last["items"]) == len(last["decisions"]) and isinstance(last.get("unattended"), bool)):
            ap.error("existing AC freeze is unreadable; nothing was replaced")
        old_items = last["items"] if last else []
        items = [frozen_fields(item) for item in rows]
        for n, item in enumerate(items):
            if item not in old_items and item.get("kind") in ("add", "change") and not is_well_formed_new_criterion(ac_body(item.get("new_text"))):
                ap.error(f"item {n}: new_text must use the form {CRITERION_FORM}")
        if last and items == old_items:
            decided = _record_result(last)
            write_record = False
        elif last:
            previous = list(zip(old_items, last["decisions"], strict=True))
            merged = []
            for item, decision in zip(items, decisions, strict=True):
                match = next((n for n, (old, _) in enumerate(previous) if old == item), None)
                merged.append(decision if match is None else previous.pop(match)[1])
            question = replacement_question(args.project_root, args.run_id, raw, last, items, merged)
            try:
                answers = json.loads(Path(args.freeze_answers).read_text(encoding="utf-8")) if args.freeze_answers else None
                approved = replacement_approved(question, answers)
            except (OSError, ValueError, RuntimeError) as exc:
                ap.error(f"--freeze-answers unusable: {exc}")
            if not approved:
                print(json.dumps({"status": "ask", "questions": [question]}, ensure_ascii=True))
                return 10
            approval = question["question_sha256"]
            decided = {**decided, "unattended": last["unattended"], "ac_decisions": merged}
    ac_lines = stub_lines(decided) if decided else []
    kind = "full" if ac_lines else stub_kind(args.ac, args.gap_fr, args.tiny)
    body = render_stub(kind, args.goal, args.reason, args.ref, args.ac, args.gap_fr) + "".join(line + "\n" for line in ac_lines)
    if write_record:
        append_record(args.project_root, args.run_id, decided, approved_replacement=approval)
    durable_atomic_write(target, body)
    print(f"{kind} stub written: {plan_rel_path(args.run_id)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
