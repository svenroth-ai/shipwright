"""The checker of one test-removal unit, ``Wt-T-nn`` (campaign dfp-binding, unit G13). Pure rules over facts read from git; ``tools/conversion_wave_test_removal``
collects them, from commits only, with the current remote main branch as the base (HEAD must contain it, so HEAD is the tree the change lands on).

**A removal passes only when all of this holds**, and nothing here trusts what the unit says about itself:

* the sealed record of a **merged** ``Tq`` resolved this test ``remove`` (the record at ``Tq``'s merge, on the base and in the campaign directory are the same,
  and each outside vote has its ledger reservation); ``Tz`` is merged into the base and the closure check passed;
* on the base tree the test still **qualifies** (``later`` lists why not): still a ``candidate``, eligible when judged alone, no ``covers``/``scenario``, not on
  ``orphans.json``, source, criteria wording, conftests and helpers as the panel saw them, and removing it removes exactly one collected test;
* the change removes **exactly that test**: the test ids differ by it alone, the file changed by the removal only, every plugin module it reached keeps a
  running test, only allowlisted paths changed (no other test, fixture, collection config, plugin file, lock, requirement or frozen file), the AC record
  holds ``unchanged`` items only, the removal row is written and the deleted file's bloat entry is gone.

A unit that does not remove the test commits only the row, ``outcome: later`` with a note and a ``cause``: ``check_failed`` when the test no longer qualifies,
``runner_gave_up`` when it does (shown as such in the final report). ``fallback_later`` in the result says the remedy is exactly that.
"""

from __future__ import annotations

import re

from lib.conversion_removal_finalize import COUNTED_DOC, INSERT_ONLY, ITERATES
from lib.conversion_stops import fr_of
from lib.conversion_wave import bloat_problems

__all__ = ["CAUSES", "OUTCOMES", "check", "own_unit_spec", "path_allowed"]

OUTCOMES = ("removed", "later")
CAUSES = ("check_failed", "runner_gave_up")
_SHARED_RECORDS = (*INSERT_ONLY, COUNTED_DOC)   # allowed by name; what may change inside them is `conversion_removal_finalize.record_problems`


def path_allowed(path: str, *, row_rel: str, protected: set[str], bloat_rel: str, run_id: str, worktree_key: str, finalize_logs: set[str]) -> bool:
    """True for the paths a removal unit may change besides its own test file: its row, the bloat baseline, the guide that counts tests and the records
    of **its own run** (changelog drop, decision drop, ADR, iterate entry, event drop, run folder) with the few shared logs finalizing appends to."""
    if path in protected:
        return False
    if path in (row_rel, bloat_rel) or path in _SHARED_RECORDS or path in finalize_logs:
        return True
    plan = f".shipwright/planning/iterate/{run_id.removeprefix('iterate-')}"
    if path in (f"{plan}.md", f"{plan}-miniplan.md", f".shipwright/planning/iterate/{run_id}.md", f".shipwright/planning/iterate/{run_id}-miniplan.md"):
        return True   # the spec and mini-plan a run writes when it is classified medium or higher
    if re.match(rf"\.shipwright/events/drops/{re.escape(worktree_key)}(-a\d+)?--[^/]*\Z", path):   # a retried unit's worktree ends in -a<N>
        return path.endswith(".jsonl")   # an event written without a run id is keyed by the unit's worktree, and F11 commits it
    name = path.rsplit("/", 1)[-1]
    own = name.startswith((f"{run_id}_", f"{run_id}.", f"{run_id}--")) or (
        path.startswith(".shipwright/planning/adr/") and name.startswith(f"{run_id}-"))   # only the ADR file is named <run_id>-<slug>
    if path.startswith(".shipwright/agent_docs/decision-drops/bullets/"):
        return f"--{run_id}--" in name and path.endswith(".md")   # a convention or learning bullet is named <target>--<run_id>--...
    if path.startswith(f".shipwright/planning/iterate/{run_id}/"):
        return not path.endswith((".py", ".pyi", ".toml", ".ini", ".cfg"))
    if path.startswith(ITERATES) and "/" in path[len(ITERATES):]:
        return False   # a run writes its entry at the top of the history; quarantine and backfill folders are not its own
    if path.startswith(("CHANGELOG-unreleased.d/", ".shipwright/agent_docs/decision-drops/", ".shipwright/agent_docs/iterates/",
                        ".shipwright/events/drops/", ".shipwright/planning/adr/")):
        return own and path.endswith((".md", ".json", ".jsonl"))
    return False

def own_unit_spec(path: str, status: str, prefix: str) -> bool:
    """The unit's own specification, added so its reviewers can read it from the pinned commit."""
    return bool(prefix) and status == "A" and path.endswith(".md") and (path == f"{prefix}.md" or path.startswith(f"{prefix}-"))


def _row_problems(row: object, facts: dict, removed: bool) -> list[str]:
    where = facts["row_rel"]
    if not isinstance(row, dict):
        return [f"{where}: the removal unit writes its row (row, test, outcome, note) as one JSON object"]
    out = []
    if row.get("row") != facts["row"] or row.get("test") != facts["test"]:
        out.append(f"{where}: the row must name {facts['row']} and the test the panel record holds for it")
    want = "removed" if removed else "later"
    if row.get("outcome") != want:
        out.append(f"{where}: outcome is {row.get('outcome')!r}, but the commit {'removes' if removed else 'keeps'} the test ({want!r})")
    if not (isinstance(row.get("note"), str) and row["note"].strip()):
        out.append(f"{where}: a note says why")
    if not removed:
        cause = "check_failed" if facts["later"] else "runner_gave_up"
        if row.get("cause") != cause:
            out.append(f"{where}: cause must be {cause!r} ({'the test no longer qualifies' if facts['later'] else 'the test still qualifies, so leaving it is the unit giving up'})")
    return out


def _ac_problems(facts: dict, removed: bool) -> list[str]:
    items = facts.get("ac_items") or []
    out = [f"ac record: {i.get('ac')} is recorded as {i.get('kind')!r}; a test-removal unit records `unchanged` only" for i in items if i.get("kind") != "unchanged"]
    out += [f"ac record: {i.get('ac')} is not a criterion of the requirements in scope" for i in items if i.get("kind") == "unchanged" and fr_of(i.get("ac")) not in facts["scope_frs"]]
    if removed and not items:
        out.append("no ac-at-start record with `unchanged` items in this change (P21): write it before the commit and pass --run-id")
    return out


def check(facts: dict) -> dict:
    """``{"ok", "unit", "refusals", "fallback_later", "later_reasons", "outcome"}`` for one removal unit's commit; nothing is written."""
    out: list[str] = list(facts.get("blocked") or [])
    removed = facts["removed"]
    later = list(facts["later"])
    if not facts.get("tz_merged"):
        out.append("the wave starts after Tz is merged into the base: Tz is not")
    if not facts.get("closure_ok"):
        out.append("the wave starts after the closure check: it has not passed")
    if not facts.get("head_contains_base"):
        out.append("HEAD does not contain the current main branch: merge it into your branch, then run the check again")
    own_file = facts["test"].split("::", 1)[0]
    for path in sorted(facts["changed"]):
        if (removed and path == own_file) or own_unit_spec(path, facts["changed"][path], facts.get("unit_spec_prefix", "")):
            continue
        if facts["changed"][path] == "D" and path.startswith(ITERATES):
            if path not in facts["retired"]:
                out.append(f"{path}: a test-removal unit deletes only the iterate entries retention drops (the oldest ones beyond the cap)")
            continue
        if not path_allowed(path, row_rel=facts["row_rel"], protected=facts["protected"], bloat_rel=facts["bloat_rel"], run_id=facts["run_id"],
                            worktree_key=facts["worktree_key"], finalize_logs=facts["finalize_logs"]):
            out.append(f"{path}: a test-removal unit may not change this file")
    out += facts["record_problems"]
    lost, new = set(facts["lost_ids"]), set(facts["new_ids"])
    if removed:
        out += [f"falls to later: {why}" for why in later]
        out += [f"falls to later: after the removal no running test exercises {m}" for m in facts["lonely"]]
        if lost != {facts["test"]} or new:
            out.append(f"the change must remove exactly {facts['test']}: gone {sorted(lost - {facts['test']})[:3]}, new {sorted(new)[:3]}")
        out += facts["edit_problems"]
    elif lost or new:
        out.append(f"a unit that leaves the test changes no test: gone {sorted(lost)[:3]}, new {sorted(new)[:3]}")
    out += _row_problems(facts.get("row_data"), facts, removed)
    out += _ac_problems(facts, removed)
    deleted = {p for p, status in facts["changed"].items() if status == "D"}
    bloat_problems(facts, deleted, out)
    before = {e["path"]: e for e in facts["bloat"].get("before", [])}
    after = {e["path"]: e for e in facts["bloat"].get("after", [])}
    out += [f"{p}: a removal unit changes only the bloat entry of its own test file" for p in sorted(set(before) | set(after)) if p != own_file and before.get(p) != after.get(p)]
    fallback = bool(later) or bool(removed and facts["lonely"])
    return {"ok": not out, "unit": facts["unit"], "refusals": out, "fallback_later": fallback, "later_reasons": later,
            "outcome": "removed" if removed else "later"}
