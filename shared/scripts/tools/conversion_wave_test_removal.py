"""The facts of one ``Wt-T-nn`` unit, read from git (campaign dfp-binding, unit G13); the rules are ``lib/conversion_wave_removal``.

Everything is read from commits: the **base** is always the remote main branch, refreshed first (a stale tracking ref is refused when a remote exists), and
**HEAD** is the unit's commit. The test's standing is worked out again on the base tree with ``conversion_eligibility``; the panel record is the campaign's
hashed copy and must equal the one ``Tq`` merged and the one on the base. ``--change``, ``--removals``, ``--use-pin`` and another ``--base`` are refused:
nothing the unit writes about itself is a fact.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import append_iterate_entry
from conversion_report import Unusable
from conversion_wave_inputs import parse_json, rel_in, same_as_head
from conversion_wave_merge_tree import cross_check_run_id, merged_commit
from lib import conversion_panel as panel_flow
from lib import conversion_panel_auth as auth
from lib import conversion_panel_dossier as doss
from lib import conversion_wave_collect as collect
from lib import shipwright_paths as _sp
from lib.conversion_binding import analyse
from lib.conversion_binding_modules import Index
from lib.conversion_eligibility import evaluate, reaching
from lib.conversion_eligibility_source import frozen_files
from lib.conversion_removal_basis import collection_doubts, deletion_problems, edit_problems, fingerprint
from lib.conversion_removal_finalize import record_problems, retired
from lib.conversion_removal_record import removals
from lib.conversion_repo_view import open_view

__all__ = ["facts_for", "test_ids"]

_SHA = re.compile(r"^[0-9a-f]{40}\Z")
_BASES = (None, "origin/main", auth.MAIN_REF)
_RUN_ID = re.compile(r"^[a-z]+-\d{4}-\d{2}-\d{2}-[A-Za-z0-9._-]+\Z")   # a full run id: a short token would make other runs' records "its own"


def _ancestor(root: Path, old: object, new: str) -> bool:
    if not (isinstance(old, str) and _SHA.match(old)):
        return False
    r = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", old, new], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    return r.returncode == 0


def _base_commit(root: Path) -> str:
    if auth.has_remote(root) and not auth.fetch_ref(root, auth.MAIN_REF):
        raise Unusable("the remote main branch could not be fetched: a removal is never checked against a stale base")
    sha = auth.commit_of(root, auth.MAIN_REF)
    if not sha:
        raise Unusable(f"{auth.MAIN_REF} does not exist: a removal is checked against the remote main branch only")
    return sha


def test_ids(definition: dict, view) -> set[str]:
    """Every test id of the plugin's test roots in ``view``, read by AST (a file that does not parse stands for itself)."""
    idx = Index(view, definition["plugin_root"], definition["test_roots"])
    out: set[str] = set()
    for f in idx.files:
        name = f.rsplit("/", 1)[-1]
        if idx.in_tests(f) and f.endswith(".py") and name != "conftest.py" and (name.startswith("test_") or f.endswith("_test.py")):
            sc = idx.scan(f)
            out |= {u.id for u in sc.units} if sc is not None and sc.ok else {f"{f}::*"}
    return out


test_ids.__test__ = False   # a helper, not a pytest test


def _unit_row(state: dict, unit_id: str) -> dict:
    return next((u for u in state.get("units") or [] if u.get("id") == unit_id), {})


def _panel_problems(root: Path, state: dict, rec: dict, base: str, base_view, t0_rel: str, test: str) -> list[str]:
    """Why the record cannot carry a removal here: ``Tq`` not merged into the base, another record than ``Tq`` merged, an outside vote without a reservation."""
    out = []
    tq = _unit_row(state, "Tq")
    merged = tq.get("merged_commit")
    if tq.get("status") != "merged" or not _ancestor(root, merged, base):
        return ["the panel unit Tq is not merged into the base: no test is removed"]
    rel = f"{t0_rel}/panel.json"
    for what, view in (("the record Tq merged", open_view(root, merged)), ("the record on the base", base_view)):
        if parse_json(view.read(rel), what) != rec:
            out.append(f"{what} differs from the campaign's copy of the panel record")
    try:
        ledger = json.loads((base_view.read(f"{t0_rel}/{auth.LEDGER_FILE}") or "[]").lstrip("﻿"))
        reserved = {(e.get("voice"), e.get("test"), e.get("dossier")) for e in ledger}
    except (ValueError, AttributeError, TypeError):
        reserved = set()
    out += [f"the {a['voice']} vote for the test has no reservation in the panel ledger" for a in rec["answers"]
            if a["test"] == test and a["voice"] in ("gpt", "glm") and (a["voice"], a["test"], a["dossier"]) not in reserved]
    return out


def _later_reasons(definition: dict, root: Path, rec: dict, test: str, base: str, base_view, idx: Index, orphans: list[str], pinned: list[str]) -> list[str]:
    """Why the test no longer qualifies on the base tree (empty: it still does)."""
    rel = test.split("::", 1)[0]
    judged = evaluate(definition, base_view, orphans=orphans, pinned=pinned, only=test)
    row = next((r for r in judged["tests"] if r["id"] == test), None)
    if row is None:
        return ["the test is not in the base tree any more"]
    out = []
    if any(o in (test, rel, rel.rsplit("/", 1)[-1], test.rsplit("::", 1)[-1]) or test.endswith("/" + o) for o in orphans):
        out.append("it is on the orphan list, which handles it")
    if row["class"] != "candidate":
        out.append(f"it is no longer a candidate: its class is {row['class']} ({row['reason'] or 'marked'})")
    else:
        out += judged["candidates"][test]["reasons"]
    if row["covers"] or row["scenarios"] or row.get("dead_covers"):
        out.append("it carries a covers or scenario marker now")
    cand = rec["candidates"][test]
    source = doss.source_of(base_view.read(rel), test)
    if source is None or doss.digest(source) != cand.get("source_digest"):
        out.append("its source changed since the panel saw it")
    elif test in panel_flow.stale(definition, base_view, {"candidates": {test: cand}}):
        out.append("the wording of the acceptance criteria changed since the panel answered")
    seen = rec.get("tree_commit")
    if not _ancestor(root, seen, base):
        out.append("the tree the panel saw is not part of the base's history")
    else:
        before = open_view(root, seen)
        then = fingerprint(Index(before, definition["plugin_root"], definition["test_roots"]), before, test)
        if then is None or then != fingerprint(idx, base_view, test):
            out.append("its file, a conftest or a helper it uses changed since the panel saw it")
    return out + collection_doubts(idx, base_view, test)


def facts_for(a, definition: dict, root: Path, campaign: Path, t0: Path, state: dict, record: dict, closure_ok: bool) -> dict:
    """The facts ``lib.conversion_wave_removal.check`` reads, plus ``inputs`` (what the verdict was checked with)."""
    if a.change or a.removals or a.use_pin or a.golden_dir or a.base not in _BASES:
        raise Unusable("a test-removal unit is checked from git against origin/main only: --change, --removals, --golden-dir, --use-pin and another --base are refused")
    rec = record.get("panel")
    if rec is None:
        raise Unusable("decisions.resolved.json holds no panel record: this campaign removes no test (Tq did not merge, or extend ran before the panel)")
    row = a.unit.split("-", 1)[1]
    named = dict(removals(rec))
    if row not in named:
        raise Unusable(f"{row} is not a removal the panel record holds")
    test = named[row]
    rel = test.split("::", 1)[0]
    if not any(rel.startswith(r.rstrip("/") + "/") for r in definition["test_roots"]):
        raise Unusable(f"{test} is not under the plugin's test roots")
    t0_rel = rel_in(root, str(t0))
    if t0_rel != f".shipwright/planning/campaigns/{campaign.name}-t0":
        raise Unusable(f"--t0-dir {t0} is not the T0 folder of the campaign {campaign.name} inside {root}: a removal reads its lists from that folder only")
    base, head = _base_commit(root), collect.head_commit(root)
    if a.merge_tree and a.merge_tree != head:
        raise Unusable(f"--merge-tree names {a.merge_tree[:12]}, but {root} is at {head[:12]}: check out the pinned head first")
    run_id = a.run_id
    if not (run_id and _RUN_ID.match(run_id)):
        raise Unusable("a test-removal unit is checked with its own --run-id: only that run's records may come with the removal")
    if a.merge_tree:
        cross_check_run_id(root, base, head, run_id)
    head_view = open_view(root, head)
    for path, what in ((Path(a.definition), "the definition"), (root / definition["findings_file"], "the findings file"), (t0 / "weight.json", "T0's weight list")):
        same_as_head(root, head_view, path.resolve(), what)
    if a.merge_tree:   # from here on HEAD is what the squash would put on main
        head = merged_commit(root, base, head)
        head_view = open_view(root, head)
    base_view = open_view(root, base)
    blocked = _panel_problems(root, state, rec, base, base_view, t0_rel, test)
    listed = parse_json(base_view.read(f"{t0_rel}/orphans.json"), "orphans.json on the base")
    if listed is None:
        blocked.append("orphans.json is not on the base: Tz writes it (an empty list when there are none)")
        listed = {"orphans": []}
    orphans = listed.get("orphans") if isinstance(listed, dict) else None
    if not isinstance(orphans, list) or any(not isinstance(o, str) for o in orphans):
        raise Unusable('orphans.json must be {"orphans": [<test names>]}')
    pinned = sorted((parse_json(base_view.read(f"{t0_rel}/pins.json"), "pins.json on the base") or {}).get("pinned_files") or {})
    idx = Index(base_view, definition["plugin_root"], definition["test_roots"])
    base_ids, head_ids = test_ids(definition, base_view), test_ids(definition, head_view)
    removed = test in base_ids and test not in head_ids   # a test main already lost was not removed by this unit: it records "later"
    changed = collect.changes(root, base, head)
    lonely: list[str] = []
    problems: list[str] = []
    if removed:
        modules = idx.reach(rel)["plugin"]
        after = analyse(definition, head_view)
        head_idx = Index(head_view, definition["plugin_root"], definition["test_roots"])
        running = reaching(after["tests"], head_idx)
        lonely = sorted(m for m in modules if m in head_idx.files and not running.get(m))
        text = head_view.read(rel)
        if text is not None:
            problems = edit_problems(base_view.read(rel) or "", text, test)
        elif any(i != test and i.split("::", 1)[0] == rel for i in base_ids):
            problems = [f"{rel} is deleted although it holds other tests"]
        else:
            problems = deletion_problems(base_view.read(rel) or "", test)
    ac_rel = f".shipwright/planning/iterate/{run_id}/ac-record.jsonl"
    bloat_head, bloat_base = _sp.rel_at("bloat_baseline", head, root), _sp.rel_at("bloat_baseline", base, root)
    protected = {rel_in(root, a.definition) or "", definition["findings_file"]}
    for view in (base_view, head_view):
        protected |= frozen_files(view, view.files())
    inside = _ancestor(root, _unit_row(state, "Tz").get("merged_commit"), base)
    config = parse_json(head_view.read(_sp.rel_at("run_config", head, root)), "the run config at HEAD") or {}
    events = _sp.rel_at("events", head, root)
    dropped = retired(changed, base_read=base_view.read, head_read=head_view.read, head_files=head_view.files(),
                      pins=set(config.get("iterate_retention_pins") or []), cap=append_iterate_entry.ITERATE_RETENTION, protected=protected)
    shared = record_problems(changed, base_read=base_view.read, head_read=head_view.read, logs={events}, bloat=(bloat_base, bloat_head))
    return {"unit": a.unit, "row": row, "test": test, "blocked": blocked, "tz_merged": _unit_row(state, "Tz").get("status") == "merged" and inside,
            "closure_ok": closure_ok, "head_contains_base": _ancestor(root, base, head),
            "later": _later_reasons(definition, root, rec, test, base, base_view, idx, orphans, pinned),
            "removed": removed, "lost_ids": sorted(base_ids - head_ids), "new_ids": sorted(head_ids - base_ids), "lonely": lonely, "edit_problems": problems,
            "changed": changed, "protected": protected, "t0_rel": t0_rel, "row_rel": f"{t0_rel}/removed/{row}.json", "bloat_rel": bloat_head, "run_id": run_id,
            "worktree_key": f"campaign-{campaign.name}--{a.unit}"[:80],
            "unit_spec_prefix": f".shipwright/planning/iterate/campaigns/{campaign.name}/sub-iterates/{a.unit}",
            "finalize_logs": {events}, "retired": dropped, "record_problems": shared,
            "row_data": parse_json(head_view.read(f"{t0_rel}/removed/{row}.json"), "the removal row at HEAD"), "scope_frs": definition["scope_frs"],
            "ac_items": collect.ac_items(root, head, run_id) if ac_rel in changed else [],
            "bloat": {"before": (parse_json(base_view.read(bloat_base), bloat_base) or {}).get("entries", []),
                      "after": (parse_json(head_view.read(bloat_head), bloat_head) or {}).get("entries", [])},
            "file_lines": {p: len((head_view.read(p) or "").splitlines()) for p, s in changed.items() if s != "D" and p.endswith(".py")},
            "inputs": {"base": base, "head": head, "t0_dir": t0_rel, "campaign_dir": str(campaign), "definition": a.definition, "run_id": run_id}}
