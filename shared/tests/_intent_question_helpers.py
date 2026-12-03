"""Shared fixtures of the U2a2 tests (``test_intent_question.py``, ``test_intent_page.py``): in-process, stdlib only."""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from lib import intent_confirmation as ic
from lib.intent_question import group_questions

_TOOLS = Path(__file__).resolve().parents[1] / "scripts" / "tools"
SAMPLE = (Path(__file__).parent / "fixtures" / "intent" / "sample_intent.md").read_bytes().decode("utf-8").replace("\r\n", "\n")


def load_cli(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", _TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod          # register before exec (the loader rule)
    spec.loader.exec_module(mod)
    return mod


def make_doc(caps=(), ngs=(), product="Demo") -> dict:
    return {"intent_version": 1, "product": product,
            "intent": [{"id": "INT-01", "text": "Ship software faster with control.", "status": "assumption"}],
            "non_goals": [{"id": f"NG-{i:02d}", "text": t, "status": "assumption"} for i, t in enumerate(ngs, 1)],
            "capabilities": [{"id": f"CAP-{i:02d}", "name": f"Cap{i}", "text": t, "status": "assumption"} for i, t in enumerate(caps, 1)],
            "scenarios": [{"id": "SCN-01", "text": "A person describes an app and gets it deployed.", "status": "assumption"}]}


def as_visible(question: dict) -> dict:
    """The preview-shaped builder output as a panel that shows only the question text would show it: the preview text IS the question
    text (what ``--lang en`` builds directly). A preview alone never counts as shown (U2b, 3f-bis)."""
    prev = next((o["preview"] for o in question.get("options") or [] if isinstance(o.get("preview"), str)), question.get("preview"))
    if not isinstance(prev, str):
        return question
    return {**{k: v for k, v in question.items() if k != "preview"}, "question": prev,
            "options": [{k: v for k, v in o.items() if k != "preview"} for o in question["options"]]}


def _gate_except(texts: set[str]):
    """The real recompute gate, switched off only for the questions whose text is in ``texts`` (the artificial ones)."""
    real = ic.recompute_problem
    return lambda q, *a, **k: None if q.get("question") in texts else real(q, *a, **k)


def records_for(questions: list[dict], text: str, answers: dict[str, str], rendered: bool = True, de: dict | None = None) -> list[dict]:
    """The recorder's own verdict on a dialog: what the PostToolUse hook would write for these answers.

    ``rendered=True`` shows a preview-shaped question as its question text (see ``as_visible``); ``False`` keeps the previews as
    previews, which the recorder must leave unverified. ``de`` is the German sidecar the hook would read. A preview-shaped question
    turned into text by ``as_visible`` is a shape no builder makes, so the recompute gate (U2b-2) is switched off for that question alone and only
    the older verifier is exercised; every question built with ``lang="de"|"en"`` goes through the gate."""
    artificial = {as_visible(q)["question"] for q in questions if rendered and as_visible(q) is not q}      # per question, never "any"
    if rendered:
        answers = {as_visible(q)["question"]: a for q in questions for k, a in answers.items() if k == q["question"]}
        questions = [as_visible(q) for q in questions]
    questions = json.loads(json.dumps(questions))       # the real round trip: the recorder compares previews by object identity
    with patch.object(ic, "recompute_problem", _gate_except(artificial)) if artificial else nullcontext():
        return ic.build_records({"questions": questions}, {"answers": answers}, text, ts="t", session_id="s", tool_use_id="u",
                                dwell_s=None, de_text=json.dumps(de) if de else None)


def all_questions(doc: dict) -> list[dict]:
    stand = "Stand v1 · " + ic.short_digest(doc)
    return [q for g in ("intent", "non_goals", "capabilities", "scenarios") if doc[g] or g == "intent"
            for q in group_questions(doc, stand, g)]


def project(tmp_path: Path, intent_text: str = SAMPLE) -> Path:
    plan = tmp_path / ".shipwright" / "planning"
    (plan / "01-demo").mkdir(parents=True)
    (plan / "intent.md").write_text(intent_text, encoding="utf-8", newline="\n")
    (plan / "01-demo" / "spec.md").write_text(
        "## Functional Requirements\n\n"
        "| ID | Area | Capability | Name | Priority | Description | Basis | Layers |\n|---|---|---|---|---|---|---|---|\n"
        "| FR-01.01 | A | CAP-01 | Save a recipe | Must | SECRET-AC-TEXT: saves it. Then more. | code | unit |\n"
        "| FR-01.02 | A | CAP-01 | List recipes | Must | Lists them. | code | unit |\n"
        "| FR-01.03 | A | CAP-02 | Search by pantry | Must | Searches. | code | unit |\n"
        "| FR-01.04 | A |  | Orphan thing | Must | Nobody owns it. | code | unit |\n"
        "| FR-01.05 | A | CAP-09 | Ghost thing | Must | Names a missing capability. | code | unit |\n\n"
        "## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n| SCN-01 | FR-01.01, FR-01.02 |\n", encoding="utf-8", newline="\n")
    (tmp_path / ".shipwright" / "compliance").mkdir(parents=True)
    (tmp_path / ".shipwright" / "compliance" / "test-traceability.json").write_text(json.dumps({"requirements": {
        "01::FR-01.01": {"id": "FR-01.01", "tests": {"unit": [{"id": "a"}, {"id": "b"}], "e2e": [{"id": "c"}]}}}}), encoding="utf-8")
    return tmp_path
