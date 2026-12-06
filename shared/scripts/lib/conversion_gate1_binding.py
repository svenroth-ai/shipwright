"""The chain section of the gate-1 document: from capability to test (campaign dfp-binding, unit G11).

Read-only information for the operator, drawn from T0's ``binding.json`` (``conversion_binding``). It asks nothing: a gap in the chain
(a requirement without a capability, a criterion without a test that runs) stops the document before it is rendered
(``conversion_report.cmd_gate1``), so what is listed here is what is left. Plain words; the terms it uses are explained in the glossary.
"""

from __future__ import annotations

from lib.conversion_binding_chain import covering_tests, gaps, intent_state

__all__ = ["check", "section"]

_SHOWN = 12
_WORDS = (
    ("bound", "claim a promise or a key scenario by a marker"),
    ("gate_or_hook", "guard a gate or hook of the plugin"),
    ("uncertain", "run the plugin's own code in a way the analysis cannot follow (kept out of any proposal to remove tests)"),
    ("module_anchored", "exercise code that a promise test also reaches"),
    ("candidate", "no rule places them (the only tests a later step may propose to remove)"),
    ("orphan", "belong to code that no longer exists"),
)


def check(binding: dict, ac_texts: dict, scope_frs: list, view) -> list[str]:
    """The gaps of ``binding``'s chain, worked out here from the chain itself (the stored ``blocking`` list is not read at all).

    The chain is not taken on its word either: each criterion's tests are rebuilt from the stored test rows, and the intent state is read again from
    the present ``intent.md``. Raises ``ValueError`` when the chain does not belong to the present spec, scope or intent, does not follow from its own
    test rows, or is malformed: the data was produced for something else (or edited), and must be produced again."""
    chain = binding.get("chain")
    if not isinstance(chain, dict) or not isinstance(chain.get("acs"), dict) or not isinstance(chain.get("frs"), dict) or not isinstance(binding.get("tests"), list):
        raise ValueError("holds a chain of the wrong shape")
    if set(chain["acs"]) != set(ac_texts):
        raise ValueError("lists other acceptance criteria than the spec holds now")
    if set(chain["frs"]) != set(scope_frs):
        raise ValueError("lists other requirements than the definition's scope")
    if chain.get("intent") != intent_state(view):
        raise ValueError("names another intent state than the present intent.md has")
    rebuilt = covering_tests([r for r in binding["tests"] if isinstance(r, dict) and "id" in r], chain["acs"])
    for key, row in chain["acs"].items():
        if not isinstance(row, dict) or sorted(row.get("tests") or []) != rebuilt[key]:
            raise ValueError(f"lists other tests for {key} than its own test rows give")
    return gaps(chain)


def _cell(text: object) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def section(binding: dict | None) -> list[str]:
    """Section lines (``## 2a``), or a short note when the binding data was not produced for this campaign."""
    head = ["## 2a. From capability to test", ""]
    if not binding:
        return head + ["The binding check was not run for this campaign (it was started before the check existed); nothing below applies, and no test is proposed for removal.", ""]
    chain, counts, files = binding["chain"], binding["counts"], binding["files"]
    out = head + ["Read only, nothing to answer. It shows the link from each requirement to a capability of the product, and from each criterion to a test that runs."]
    if chain["intent"] == "none":
        out += ["", "No product intent is written in this repository, so the link to a capability is not checked."]
    else:
        out += ["", "| Requirement | Capability |", "|---|---|"] + [f"| {fr} | {_cell(v['capability'] or '-')} |" for fr, v in sorted(chain["frs"].items())]
    out += ["", f"{files['test_files']} test files with {counts['tests']} tests are sorted into classes by reading them (nothing is run):", ""]
    out += [f"- {counts['classes'][k]} {text}" + (f" ({counts['bound_conditional']} only run under a condition, {counts['covered_but_skipped']} are skipped for good and cover nothing)" if k == "bound" else "")
            for k, text in _WORDS if counts["classes"].get(k)]
    if counts["shielded_by_dynamic_reach"]:
        out.append(f"- {counts['shielded_by_dynamic_reach']} tests are kept out of any proposal only because they start the plugin's code indirectly.")
    unreached = chain["acs_without_scenario"]
    out += ["", f"{len(chain['acs']) - len(unreached)} of {len(chain['acs'])} criteria are reached by a test that belongs to a key scenario (one of the product's named user stories)."]
    if unreached:
        out.append("No key scenario reaches: " + ", ".join(unreached[:_SHOWN]) + (f" and {len(unreached) - _SHOWN} more" if len(unreached) > _SHOWN else "") + ".")
    return out + [""]
