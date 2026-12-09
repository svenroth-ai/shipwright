"""The records that let a lost test-to-requirement link through the F11 tag gate.

A link lost between the merge-base and the head (a dropped tag, a swapped requirement, a deleted
test) is accepted only with TWO records for the same ``file::test::FR-xx.yy``:

* the author's ``tag-misfit`` exemption in the F5c entry (``lib.exemption_record``), and
* the code-reviewer's verdict on it, ``accept`` or ``refuse``, stored in the run's review file
  (``reviews.json``) as ``reviews.code.misfit_verdicts`` - the exemption-record shape
  ``{kind: "verdict", scope, reason_code}``, written by ``tools/record_misfit_pass.py verdict``.

What only an operator may decide (a requirement left deliberately uncovered, a change that loses more
links than the share threshold allows) is ``operator_records`` in the same file, kind
``operator_decision``, written by ``tools/record_misfit_pass.py operator``; the F11 result prints every honoured one.

Both are BOUND to a commit (a verdict also to its source, `recorded_by`; an operator record to the commit only): a record counts only while its ``reviewed_commit`` is a full SHA that is the
head or an ancestor of it with nothing but non-code changes in between (``lib.review_attestation``).
The code-review row must be ``completed``, ``verdict: pass`` and recorded from ``code-reviewer``; a
conflicting pair of entries for one scope honours neither. This closes a record written for another
commit, by another source or left stale - it does not make a file edit by hand impossible (git history
and the PR diff show it, as for every review row).

Pure: :func:`parse_records` takes the parsed record and a ``current(sha) -> why-not | None`` callable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

try:
    from .exemption_record import record_item_error
except ImportError:  # loaded with lib/ itself on sys.path
    from exemption_record import record_item_error  # type: ignore[no-redef]

__all__ = ["MISFIT", "Records", "operator_block_error", "parse_records", "verdicts_error"]

MISFIT = "tag-misfit"
_SHA_RE = re.compile(r"[0-9a-f]{40}")
_CODE_REVIEWER = "code-reviewer"


@dataclass
class Records:
    verdicts: dict[str, str] = field(default_factory=dict)             # scope -> accept | refuse
    operator: frozenset[tuple[str, str]] = frozenset()                 # (reason_code, scope)
    problems: list[str] = field(default_factory=list)                  # why a present record was not honoured


def verdicts_error(items: Any, where: str) -> str | None:
    if not isinstance(items, list):
        return f"{where} must be a list"
    for index, item in enumerate(items):
        err = record_item_error(item, f"{where}[{index}]", "verdict")
        if err:
            return err
    return None


def operator_block_error(block: Any, where: str = "operator_records") -> str | None:
    if not isinstance(block, dict):
        return f"{where} must be an object {{reviewed_commit, items}}"
    if not _SHA_RE.fullmatch(str(block.get("reviewed_commit") or "")):
        return f"{where}.reviewed_commit must be a full 40-hex commit SHA"
    items = block.get("items")
    if not isinstance(items, list):
        return f"{where}.items must be a list"
    for index, item in enumerate(items):
        err = record_item_error(item, f"{where}.items[{index}]", "operator_decision")
        if err:
            return err
    return None


def _unique(items: list[dict], problems: list[str], what: str) -> dict[tuple[str, ...], str]:
    """``key -> reason_code``; a scope recorded with two different answers is honoured in neither."""
    seen: dict[tuple[str, ...], set[str]] = {}
    for item in items:
        seen.setdefault((str(item["scope"]).replace("\\", "/"),), set()).add(str(item["reason_code"]))
    out: dict[tuple[str, ...], str] = {}
    for key, codes in seen.items():
        if len(codes) > 1:
            problems.append(f"{what} for {key[0]} conflict ({', '.join(sorted(codes))}): none is honoured")
        else:
            out[key] = next(iter(codes))
    return out


def parse_records(record: dict | None, current: Callable[[str], str | None]) -> Records:
    out = Records()
    if not isinstance(record, dict):
        return out
    code = (record.get("reviews") or {}).get("code")
    if isinstance(code, dict) and code.get("misfit_verdicts"):
        err = verdicts_error(code["misfit_verdicts"], "reviews.code.misfit_verdicts")
        sha = str(code.get("reviewed_commit") or "")
        if err:
            out.problems.append(f"tag-misfit verdicts refused: {err}")
        elif code.get("status") != "completed" or code.get("verdict") != "pass" or code.get("recorded_by") != _CODE_REVIEWER:
            out.problems.append("tag-misfit verdicts refused: the code row is not a completed pass recorded from code-reviewer")
        elif not _SHA_RE.fullmatch(sha):
            out.problems.append("tag-misfit verdicts refused: the code row records no reviewed_commit")
        elif (why := current(sha)):
            out.problems.append(f"tag-misfit verdicts refused: {why}")
        else:
            out.verdicts = {k[0]: v for k, v in _unique(code["misfit_verdicts"], out.problems, "verdicts").items()}
    block = record.get("operator_records")
    if block:
        err = operator_block_error(block)
        if err:
            out.problems.append(f"operator records refused: {err}")
        elif (why := current(block["reviewed_commit"])):
            out.problems.append(f"operator records refused: {why}")
        else:
            pairs = {(str(i["reason_code"]), str(i["scope"]).replace("\\", "/")) for i in block["items"]}
            out.operator = frozenset(pairs)
    return out
