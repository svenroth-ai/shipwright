"""The facts of the final report's test section (campaign dfp-binding, unit G13), read from commits: the plugin's tests at ``T0``'s merge and at ``HEAD``,
each removal unit's row as its own merge left it (so an undone removal is still seen), and the approved changes of frozen files each merged unit carried.
Rendering and judging: ``lib/conversion_final_tests``.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from conversion_wave_inputs import parse_json, rel_in
from conversion_wave_test_removal import test_ids
from lib import conversion_final_tests
from lib import frozen_authority as fa
from lib.conversion_binding import analyse
from lib.conversion_binding_modules import Index
from lib.conversion_eligibility import reaching
from lib.conversion_final import released_ids, unit_label
from lib.conversion_ids import is_lock_exempt_unit, is_retire_unit, unit_for_row
from lib.conversion_removal_record import removals
from lib.conversion_repo_view import ViewError, open_view

__all__ = ["tests_section"]

_SHA = re.compile(r"^[0-9a-f]{40}\Z")


def _git(root: Path, *args: str) -> str | None:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    return r.stdout if r.returncode == 0 else None


def _entries(root: Path, ref: str, rel: str) -> list:
    text = _git(root, "show", f"{ref}:{rel}")
    if not text or not text.strip():
        return []
    data = json.loads(text.lstrip("﻿"))
    if not isinstance(data, list):
        raise ValueError(f"{rel} at {ref[:9]} is not a list")
    return data


def _deltas(root: Path, units: list[dict]) -> tuple[list[str], list[str]]:
    """``(lines, problems)``: the new approved deltas of every merged unit's commit, as ``check_frozen_authority.py`` prints them."""
    lines: list[str] = []
    problems: list[str] = []
    for u in units:
        commit = u.get("merged_commit")
        if u.get("status") != "merged" or not (isinstance(commit, str) and _SHA.match(commit)):
            continue
        listed = _git(root, "diff", "--name-only", "--no-renames", f"{commit}^1", commit)
        if listed is None:
            problems.append(f"unit {u['id']}: the merged commit cannot be read, so its changes of frozen files are unknown")
            continue
        changed = listed.split("\n")
        rows = []
        for rel in (p for p in changed if p.rsplit("/", 1)[-1] == fa.DELTAS_NAME):
            try:
                rows += [(d, fa.classify(d.get("scenario"), changed)) for d in fa.new_deltas(_entries(root, f"{commit}^1", rel), _entries(root, commit, rel))]
            except ValueError as exc:
                problems.append(f"unit {u['id']}: {exc}")
        lines += [f"{unit_label(u['id'])}: {line}" for line in fa.render_report(rows)]
    return lines, problems


def _removals(definition: dict, root: Path, t0_rel: str, rec: dict, units: list[dict], prs: dict, head_ids: set[str]) -> list[dict]:
    by_id = {u["id"]: u for u in units}
    released = released_ids(units)
    out = []
    for row, test in removals(rec):
        uid = unit_for_row(row)
        unit = by_id.get(uid)
        entry = {"row": row, "test": test, "unit": uid, "status": None if unit is None else unit.get("status"), "released": uid in released,
                 "pr": prs.get(uid, "none recorded"), "recorded": None, "absent_at_merge": False, "absent_before": False, "present_now": test in head_ids}
        commit = (unit or {}).get("merged_commit")
        if entry["status"] == "merged" and isinstance(commit, str) and _SHA.match(commit):
            view = open_view(root, commit)
            entry["recorded"] = parse_json(view.read(f"{t0_rel}/removed/{row}.json"), f"removed/{row}.json at {commit[:9]}")
            entry["absent_at_merge"] = test not in test_ids(definition, view)
            parent = (_git(root, "rev-parse", "--verify", f"{commit}^1") or "").strip()
            entry["absent_before"] = bool(_SHA.match(parent)) and test not in test_ids(definition, open_view(root, parent))
        out.append(entry)
    return out


def _lonely(definition: dict, root: Path, rec: dict, removed: list[dict], after: dict, view) -> list[str]:
    """Plugin modules the removed tests reached that no running test reaches now (two removals that crossed would show here)."""
    seen = rec.get("tree_commit")
    if not removed or not (isinstance(seen, str) and _SHA.match(seen)):
        return []
    then = Index(open_view(root, seen), definition["plugin_root"], definition["test_roots"])
    now = Index(view, definition["plugin_root"], definition["test_roots"])
    running = reaching(after["tests"], now)
    modules: set[str] = set()
    for r in removed:
        modules |= then.reach(r["test"].split("::", 1)[0])["plugin"]
    return sorted(m for m in modules if m in now.files and not running.get(m))


def _lost(definition: dict, root: Path, t0_rel: str, units: list[dict], rec: dict | None) -> tuple[list[str], list[str]]:
    """``(unexplained, replaced)`` test ids of the plugin that were there after T0's merge and are gone at HEAD. Explained: a removal the panel approved,
    the orphan list, the merge of a gate or finding unit or a retire unit the operator approved at gate 1, a test that moved (same name, new place) and a prose pin T0
    recorded (P11: moved or replaced). Moved tests and replaced pins are listed so they stay visible."""
    start = next((u.get("merged_commit") for u in units if u.get("id") == "T0"), None)
    if not (isinstance(start, str) and _SHA.match(start)):
        return [], []
    try:
        before_view = open_view(root, start)
        before = test_ids(definition, before_view)
    except ViewError:
        return [], []   # the report already says the state after T0 cannot be read
    head_view = open_view(root, (_git(root, "rev-parse", "HEAD") or "").strip())
    now = test_ids(definition, head_view)
    lost = before - now
    if rec is not None:
        lost -= {test for _row, test in removals(rec)}
    orphans = (parse_json(head_view.read(f"{t0_rel}/orphans.json"), "orphans.json") or {}).get("orphans") or []
    lost = {t for t in lost if not any(o in (t, t.split("::")[0], t.split("::")[0].rsplit("/", 1)[-1], t.rsplit("::", 1)[-1]) or t.endswith(f"/{o}") for o in orphans)}
    retired: list[str] = []
    for u in units:
        commit = u.get("merged_commit")
        if lost and u.get("status") == "merged" and (is_lock_exempt_unit(u.get("id")) or is_retire_unit(u.get("id"))) and isinstance(commit, str) and _SHA.match(commit):
            parent = (_git(root, "rev-parse", "--verify", f"{commit}^1") or "").strip()
            if _SHA.match(parent):
                try:
                    gone = (lost & test_ids(definition, open_view(root, parent))) - test_ids(definition, open_view(root, commit))
                except ViewError:
                    continue   # a merge that cannot be read explains nothing: the test stays an open point
                lost -= gone
                if is_retire_unit(u.get("id")):   # a retirement removes tests on the operator's approval: shown by name, never silently explained
                    retired += [f"{t} (retired by {u['id']})" for t in sorted(gone)]
    pins = (parse_json(before_view.read(f"{t0_rel}/pins.json"), "pins.json after T0") or {}).get("pinned_files") or {}
    arrived = [t.split("::", 1)[1] for t in now - before]
    replaced: list[str] = []
    for test in sorted(lost):
        rel, name = test.split("::", 1)
        if name != "*" and name in arrived:
            arrived.remove(name)
            replaced.append(f"{test} (moved)")
        elif name.rsplit("::", 1)[-1] in {str(p).split("[", 1)[0].rsplit("::", 1)[-1] for p in pins.get(rel, [])}:
            replaced.append(f"{test} (prose pin)")
    return sorted(lost - {line.rsplit(" (", 1)[0] for line in replaced}), replaced + retired


def tests_section(definition: dict, root: Path, t0: Path, units: list[dict], prs: dict, record: dict) -> tuple[list[str], list[str]]:
    """``(lines, problems)`` for the report. A campaign without a panel unit (created before it) gets the frozen-file lines only."""
    by_id = {u["id"]: u for u in units}
    deltas, problems = _deltas(root, units)
    facts: dict = {"deltas": deltas, "problems": problems}
    rec = record.get("panel")
    t0_rel = rel_in(root, str(t0)) or ""
    if "Tq" in by_id or any(is_retire_unit(i) for i in by_id):   # a campaign created before the panel is not asked where its tests went; a retirement always is
        facts["unexplained"], facts["replaced"] = _lost(definition, root, t0_rel, units, rec)
    if rec is None:
        tq = by_id.get("Tq")
        facts["not_run"] = tq is not None and tq.get("status") != "merged"
        return conversion_final_tests.section(facts)
    head = (_git(root, "rev-parse", "HEAD") or "").strip()
    head_view = open_view(root, head)
    after = analyse(definition, head_view)
    start = (by_id.get("T0") or {}).get("merged_commit")
    try:
        before = analyse(definition, open_view(root, start)) if isinstance(start, str) and _SHA.match(start) else None
    except ViewError:
        before = None
    if before is None:
        problems.append("the tests as they were after T0 cannot be read (its merge commit is not in this repository): no before count")
    rows = _removals(definition, root, t0_rel, rec, units, prs, test_ids(definition, head_view))
    gone = [r for r in rows if r["status"] == "merged" and r["absent_at_merge"] and not r["present_now"]]
    facts.update({
        "ran": True,
        "before": None if before is None else {"commit": start, "counts": before["counts"]},
        "after": {"commit": head, "counts": after["counts"]},
        "removals": rows,
        "kept": [{"test": t, "outcome": v.get("outcome"), "cause": v.get("cause")} for t, v in sorted((rec.get("resolved") or {}).items()) if v.get("outcome") != "remove"],
        "lonely": _lonely(definition, root, rec, gone, after, head_view),
    })
    return conversion_final_tests.section(facts)
