"""Does one acceptance criterion match the prescribed shape? (Group I — I7)

``shared/fr-authoring.md`` §3b (added iterate-2026-09-06-fr-hygiene-touched-rows)
prescribes ``- (E) Given ... when ... then ...`` for a testable criterion —
already the house style used correctly throughout `shared/glossary.md` and
`shared/requirement-elicitation.md`, and already what
``references/path-a-feature.md``'s own MODIFY step asks authors to write. Until
now nothing checked it: ``lib.fr_criteria`` (I6's reader) verifies a criterion
EXISTS and is not a bare placeholder, never that it is in shape — a full prose
paragraph describing test status, exactly the leadwright failure mode this
check exists for, counted as "has criteria" with nothing to say it read wrong.

**Deliberately its own module, not a growth of ``fr_criteria.py``.** That
module is the single shared reader three other gates depend on (S5's
FR-coherence check, the cross-layer hard gate, I6) and sits at its own 300-line
budget; shape-judging one already-extracted criterion string is a narrower,
independent question that never needs to touch how criteria are FOUND. Kept
separate on purpose (Stage-1 spec review) so tightening the shape rule can
never accidentally touch ``criteria_texts``/``has_criteria``, which those three
other gates depend on staying exactly as permissive as they are today.

Pure: no I/O. Takes an already-extracted criterion string (e.g. from
``fr_criteria.criteria_for``), never a document.
"""

from __future__ import annotations

import re

CRITERION_FORM = "Given ..., when ..., then ... (with text in each clause)"

# Match the sentence, not a quoted example inside it. The catalog reader has
# already stripped the criterion marker. Clause text is checked separately so
# a template consisting only of punctuation cannot pass.
_QUOTED = re.compile(r'''"(?:\\.|[^"\\])*"|“[^”]*”|`[^`]*`|(?<!\w)'(?:[^']|'(?=\w))*'(?!\w)|‘(?:[^’]|’(?=\w))*’''')
_GIVEN_WHEN_THEN_RE = re.compile(
    r"\s*given\b\s+(.*?),\s*when\b\s+(.*?),\s*then\b\s+(.*)", re.IGNORECASE | re.DOTALL,
)


_CATALOG_SHAPE = re.compile(r"\bgiven\b\s+\S.*?\bwhen\b\s+\S.*?\bthen\b\s+\S", re.IGNORECASE | re.DOTALL)


def is_well_formed_criterion(text: str) -> bool:
    """Historical catalog check; retain compatibility with existing criterion syntax."""
    return bool(text and _CATALOG_SHAPE.search(text))


def is_well_formed_new_criterion(text: str) -> bool:
    """Require explicit comma-separated clauses when freezing new wording."""
    # Quoted labels are clause content, but their words cannot delimit clauses.
    masked = _QUOTED.sub(lambda span: "q" if any(c.isalnum() for c in span[0]) else ".", text or "")
    match = _GIVEN_WHEN_THEN_RE.match(masked)
    return match is not None and all(any(c.isalnum() for c in clause) for clause in match.groups())


__all__ = ["CRITERION_FORM", "is_well_formed_criterion", "is_well_formed_new_criterion"]
