"""The three evidence rules of the constitution (agent-docs B4b), approved by the operator.

They are cross-cutting agent discipline, so they stand once, in the constitution, and no longer in this
repository's conventions. The constitution ships to customer projects.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from lib import constitution_register as cr

ROOT = Path(__file__).resolve().parents[2]
CONSTITUTION = ROOT / "shared" / "constitution.md"
CONVENTIONS_DOC = ROOT / ".shipwright" / "agent_docs" / "conventions.md"

RULES = (
    ("Show that a test written for a defect fails with the defect put back",
     "(or the call that connects the fix removed) before trusting it green",
     "run the real code that writes it and read back what it wrote"),
    ("Check a claim taken from a triage item, decision record or document at its source",
     "a suggested fix is a hypothesis", "a cited id may not exist"),
    ("Say that something was filed or fixed only after seeing it",
     "exists before a record names it", "only when the change is in the diff"),
)


@pytest.mark.covers("FR-01.11/AC129")
@pytest.mark.parametrize("fragments", RULES, ids=("defect-test", "claim-at-source", "filed-or-fixed"))
def test_the_constitution_requires_the_evidence_rule_always(fragments: tuple[str, ...]) -> None:
    always = [r.text for r in cr.parse_rules(CONSTITUTION.read_text(encoding="utf-8")) if r.tier == "always"]
    matching = [text for text in always if all(f in text for f in fragments)]
    assert len(matching) == 1, f"expected one ALWAYS rule holding {fragments}, found {len(matching)}"


@pytest.mark.covers("FR-01.11")
def test_the_conventions_document_no_longer_states_them() -> None:
    text = CONVENTIONS_DOC.read_text(encoding="utf-8")
    assert "(pending constitution answer" not in text
    assert [f[0] for f in RULES if f[0].replace("triage item", "card") in text] == []
