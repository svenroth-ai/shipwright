"""The base branch's merge rules as GitHub reports them (dfp-generator G1).

Two facts are read: which status contexts GitHub REQUIRES (``gh pr checks
--required`` lists only checks that already reported, so a required context that
never ran is invisible there), and which OTHER rule types guard the branch. An
admin merge skips every one of them, not only the status checks, so a caller that
offers an admin line must show the second list.
"""

from __future__ import annotations

import json
from typing import Callable

GH = Callable[[list[str]], str]

#: Rule types that never stand between a PR and its merge.
_NEUTRAL_RULES = frozenset({"required_status_checks", "deletion", "non_fast_forward", "creation"})
#: Classic-protection fields that gate a merge besides the status checks.
_CLASSIC_GATES = ("required_pull_request_reviews", "required_signatures",
                  "required_conversation_resolution", "required_linear_history", "lock_branch")


def _absent(exc: RuntimeError) -> bool:
    """True only for GitHub's documented answer for an unprotected branch. Any other
    failure, a different 404 included (a token that may not read the policy gets
    one), is an unreadable source, never "no requirement"."""
    return "Branch not protected" in str(exc)


def branch_rules(gh: GH, base: str) -> tuple[set[str], list[str]]:
    """``(required contexts, other gating rule types)`` of ``base``, from rulesets
    AND classic protection. A source that fails for any reason but "not protected"
    raises: an unreadable source is never read as "no requirement"."""
    contexts: set[str] = set()
    other: set[str] = set()
    try:
        listed = json.loads(gh(["api", f"repos/{{owner}}/{{repo}}/rules/branches/{base}",
                                "--paginate", "--slurp"]))
        # --slurp wraps each page in an array; a plain list of rules is read as one page
        for rule in [x for page in listed for x in (page if isinstance(page, list) else [page])]:
            if rule.get("type") == "required_status_checks":
                for chk in (rule.get("parameters") or {}).get("required_status_checks") or []:
                    contexts.add(str(chk["context"]))
            elif rule.get("type") not in _NEUTRAL_RULES:
                other.add(str(rule.get("type")))
    except RuntimeError as exc:
        if not _absent(exc):
            raise
    try:
        prot = json.loads(gh(["api", f"repos/{{owner}}/{{repo}}/branches/{base}/protection"]))
        contexts.update(str(c) for c in
                        ((prot.get("required_status_checks") or {}).get("contexts") or []))
        for gate in _CLASSIC_GATES:
            value = prot.get(gate)
            if value and (not isinstance(value, dict) or value.get("enabled", True)):
                other.add(gate)
    except RuntimeError as exc:
        if not _absent(exc):
            raise
    return contexts, sorted(other)
