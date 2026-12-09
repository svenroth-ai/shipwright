"""The fix-wave checker (campaign dfp-generator, unit G9).

The wave is the units the operator approved at gate 1: ``Wf-F-nn`` fixes finding ``F-nn``, ``Ww-W-nn`` handles weight row ``W-nn`` (see
``conversion_extend_units``). :func:`check` reads one wave unit's change (facts, see below) and the operator's resolved answers and refuses what the
brief forbids; it only reports, it never edits. It refuses:

* a unit whose own id is not approved for the wave (a ``later`` / ``no`` answer, or an id gate 1 never held): weight rows found after gate 1 default to
  ``later`` and are never removed without a gate-1 or stop-3 approval;
* a wave that starts before Tz is merged and the closure check passed;
* any moved trace field, lock entry or ``REQUIRED`` file, and any delta, that is not tied to the unit's own approved id: each wave unit writes its own
  deltas, and every delta cites that id in ``cites``;
* a unit that changes something an item authorizes (a move, a delta, a removal, a gate gone, a shrunk ``REQUIRED`` set, a refreshed promise export: a changed criterion) without its own ac-at-start ``change`` / ``remove`` item
  (P21: the item is what authorizes the lock change); a finding fix whose diff touches none of those, such as one that only writes its disposition line, needs no item (a file of the plugin's golden folder, such as its promise list or a promise test edited in place, or a refreshed promise export also needs it);
* a removal that is not the unit's own approved row, of a hook (keep-only), of a gate shared with another plugin, of anything with an anchor (not weight),
  or of an enforcement-baseline gate without a replacing promise test and a probe record (``conversion_baseline``); a conditional row
  (``remove_if_tp_test``) whose test is missing, not promise-locked or without probe records is refused with ``fallback_later``;
* bloat-baseline changes: a removed file's stale entry kept, a new entry, a raised ``limit`` or ``current``; and a changed file over the 300-line cap
  (or over its own baseline entry); and a removal without ``docs/hooks-and-pipeline.md`` in the same diff.

``change`` keys: ``unit``; ``moves`` ``[{scenario, field?}]``; ``deltas`` (the entries ADDED to ``approved_deltas.json``); ``ac_items`` ``[{kind, ac}]``;
``removals`` ``[{row, files, promise_test?}]``; ``gone`` (gate entry ids that vanished from an enforcement source); ``deltas_dropped``; ``touched`` (every changed path; a decisions file among them is refused); ``bloat`` ``{before, after}`` (lists of baseline entries); ``file_lines`` ``{path: lines}``;
``docs_updated``; ``findings_lines`` (the diff lines of the findings file, ``-old`` / ``+new``). ``ctx``: ``resolved`` (``conversion_decisions.resolve``),
``entries`` (T0's weight entries by id), ``baseline`` (``conversion_baseline.load_context``), ``probes`` (and ``probes_base``, the records at the branch point),
``lock_tests`` (ids of promise-locked tests), ``tz_merged``, ``closure_ok``, ``t0_rel`` (T0's folder), ``definition_rel`` and ``findings_rel`` (repo paths a
unit may not edit or may change only on its own line), ``fresh_export`` (the plugin's registered export when it equals the committed promise list, else
None). Two more refusals: under T0's folder a unit writes only ``probe_records.json`` (records of its own row, removing units only), its own
``removed/<row>.json`` (a removing unit must write it; a row file without a removal is refused) and, a ``Wf`` unit only, ``fresh_export``; in the
findings file only the disposition line of the unit's own id may change. Pure functions.
"""

from __future__ import annotations

import re

from lib.conversion_baseline import REPLACEABLE, baseline_hits, probe_for, probe_problems
from lib.conversion_ids import wave_unit

__all__ = ["CAP", "bloat_problems", "check", "unit_target", "approved_ids"]

CAP = 300
_WEIGHT_DO = ("write_promise", "remove", "remove_if_tp_test")


def unit_target(unit_id: object) -> tuple[str, str] | None:
    """``("Wf", "F-01")`` for ``Wf-F-01``, ``("Ww", "W-02")`` for ``Ww-W-02``, else None (a ``Wt`` unit has its own checker, ``conversion_wave_removal``)."""
    found = wave_unit(unit_id)
    return found if found and found[0] in ("Wf", "Ww") else None


def approved_ids(resolved: dict) -> list[str]:
    """Every finding or weight id the operator approved for the wave (an answer of ``take along``)."""
    ids = [k for k, v in resolved.get("findings", {}).items() if v == "fix"]
    return sorted(ids + [k for k, v in resolved.get("weight", {}).items() if v.get("do") in _WEIGHT_DO])


def _tied(move: dict, deltas: list[dict], own: str) -> bool:
    """A delta for exactly this scenario (and field) that cites ``own``; a frozen file's move carries its hashes, and then the delta must name both."""
    def same(d: dict) -> bool:
        return d.get("scenario") == move.get("scenario") and move.get("field") in (None, d.get("field")) and own in (d.get("cites") or []) \
            and all(k in d and d[k] == move[k] for k in ("before", "after") if k in move)   # a delta that leaves one hash out covers neither a delete nor an add
    return any(same(d) for d in deltas)


def _dicts(change: dict, key: str) -> list[dict]:
    """The list under ``key``, every member an object: anything else is a named refusal (``ValueError``), never an AttributeError."""
    if key not in change:
        return []
    value = change[key]
    if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
        raise ValueError(f"change key {key!r} must be a list of objects")
    return value


def _deleted_problems(files: list, own: str, entry: dict | None, ctx: dict) -> list[str]:
    """Why deleting these files would break another gate (``entry``: this unit's own gate, whose files may go; ``None`` in a unit that removes no gate)."""
    out, mine = [], (entry.get("source"), entry.get("script")) if entry else ()
    for path in files:
        if path in mine:
            continue
        named = re.compile(r"(?<![\w.-])" + re.escape(path) + r"(?![\w-])")   # the whole repo path (also after "./", "$GITHUB_WORKSPACE/" or "${{ github.workspace }}/"), not a file name inside a longer one; a path under another directory also matches: over-refusal, never a miss
        if any(named.search(s) for s in ctx.get("head_refs", [])):
            out.append(f"{own}: deletes {path}, which an enforcement source (workflow, guard list, registry, CODEOWNERS) still names after this change: whatever runs it would point at a missing file")
        owners = sorted(e["id"] for e in ctx.get("base_entries", []) if (entry is None or e.get("id") != entry.get("id")) and path in (e.get("source"), e.get("script")))
        if owners:
            out.append(f"{own}: deletes {path}, which another gate ({', '.join(owners)}) runs: the gate would point at a missing file")
        hits = baseline_hits({"kind": "other", "source": path, "name": path, "anchors": []}, ctx["baseline"])
        if hits:
            out.append(f"{own}: deletes {path}, which is not this gate's own file and belongs to the enforcement baseline ({', '.join(hits)})")
    return out


def _removal(r: dict, own: str, do: str, ctx: dict, out: list[str], flags: dict) -> None:
    ans = ctx["resolved"]["weight"].get(own, {})
    entry = ctx["entries"].get(ans.get("entry"))
    if r.get("row") is None:
        out.append(f"{own}: files were deleted but no row is named: pass --removals FILE with [{{\"row\": \"{own}\", \"promise_test\": ...}}] so the deletion is attached to its gate")
        return
    if r.get("row") != own:
        out.append(f"removal of row {r.get('row')!r}: this unit may remove only its own row {own}")
        return
    if do not in ("remove", "remove_if_tp_test"):
        out.append(f"{own} was answered keep + write the promise at gate 1: nothing is removed")
        return
    if entry is None:
        out.append(f"{own}: entry {ans.get('entry')!r} is not in T0's weight list")
        return
    out += _deleted_problems(r.get("files", []), own, entry, ctx)   # a deletion is attributed to the row, or it must not belong to the baseline itself or to another gate
    if entry.get("kind") == "hook":
        out.append(f"{own}: a hook is keep-only")
    if entry.get("shared"):
        out.append(f"{own}: the gate serves other plugins and is never removable from one plugin's campaign")
    if not entry.get("weight_without_promise") or entry.get("anchors"):
        out.append(f"{own}: the gate has an anchor ({', '.join(entry.get('anchors') or ['none'])}), so it is not weight without a promise")
    hits = baseline_hits(entry, ctx["baseline"])
    test = ans.get("tp_test") or r.get("promise_test")
    if ans.get("tp_test") and r.get("promise_test") not in (None, ans["tp_test"]):
        out.append(f"{own}: the removal names test {r['promise_test']!r}, gate 1 named {ans['tp_test']!r}")
    if hits and (entry.get("kind") not in REPLACEABLE or any(not h.startswith(("required_check:", "verify_local_guard")) for h in hits)):
        out.append(f"{own}: touches the enforcement baseline ({', '.join(hits)}) and runs where no promise test runs (only a required CI job or a verify_local guard can be replaced)" + ("; the row falls back to later" if do == "remove_if_tp_test" else ""))
        flags["fallback_later"] = flags["fallback_later"] or do == "remove_if_tp_test"
        return
    if not (hits or do == "remove_if_tp_test"):
        return
    why = f"touches the enforcement baseline ({', '.join(hits)})" if hits else "is conditional on its promise test"
    if not test:
        out.append(f"{own}: {why} and names no promise test" + ("; the row falls back to later" if do == "remove_if_tp_test" else ""))
        flags["fallback_later"] = flags["fallback_later"] or do == "remove_if_tp_test"
    elif test not in ctx.get("lock_tests", ()):
        out.append(f"{own}: promise test {test!r} is not promise-locked" + ("; the row falls back to later" if do == "remove_if_tp_test" else ""))
        flags["fallback_later"] = flags["fallback_later"] or do == "remove_if_tp_test"
    elif probe_for(test, ctx.get("probes"), own) is None:
        out.append(f"{own}: {why}; no complete probe record shows test {test!r} going red when the gate's condition is broken")
        flags["fallback_later"] = flags["fallback_later"] or do == "remove_if_tp_test"


def bloat_problems(change: dict, removed: set[str], out: list[str]) -> None:
    b = change.get("bloat") or {}
    before = {e["path"]: e for e in b.get("before", [])}
    after = {e["path"]: e for e in b.get("after", [])}
    out += [f"{p}: the file is removed but its bloat-baseline entry stays (drop it in the same diff)" for p in sorted(removed & set(after))]
    lines = change.get("file_lines") or {}
    for p, e in sorted(after.items()):
        if p not in before:
            out.append(f"{p}: a new bloat-baseline entry (the baseline never takes new entries)")
            continue
        if e.get("current", 0) > before[p].get("current", 0) or e.get("limit", 0) > before[p].get("limit", 0):
            out.append(f"{p}: the bloat baseline is raised (lowering is allowed, raising never)")
        kept = sorted(k for k in set(e) | set(before[p]) if k not in ("current", "limit", "note") and e.get(k) != before[p].get(k))
        if kept:
            out.append(f"{p}: the bloat-baseline entry's {', '.join(kept)} changed (a wave unit may only lower current and limit, or delete the entry of a file it removed or brought under the cap)")
    out += [f"{p}: the bloat-baseline entry was deleted but the file is neither removed nor under the {CAP}-line cap" for p in sorted(set(before) - set(after) - removed)
            if lines.get(p, CAP + 1) > CAP]
    for p, n in sorted(lines.items()):
        top = before[p]["current"] if p in before else CAP
        if n > top:
            out.append(f"{p}: {n} lines, over {top} (the 300-line cap is unchanged; a baselined file may not grow)")


def _t0_problems(touched: list, t0: str, own: str, removes: bool, export: str | None = None) -> list[str]:
    """Under T0's folder a wave unit may write only ``probe_records.json``, when it removes a gate its own ``removed/<row>.json``, and ``export``
    (a finding fix's refreshed promise export, ``None`` otherwise): an allowlist."""
    if not t0:
        return []
    mine = f"{t0}/removed/{own}.json"
    out = [f"{p}: a wave unit never edits T0's own result (the weight list and orphan list are what the operator answered)" for p in touched
           if p.startswith(t0 + "/") and p.rsplit("/", 1)[-1] in ("weight.json", "orphans.json")]
    out += [f"{p}: under T0's folder a wave unit writes only probe_records.json and, when it removes a gate, its own {mine}; a finding fix may also write "
            "its plugin's registered export when it equals what the committed promise list produces" for p in touched
            if p.startswith(t0 + "/") and p not in (f"{t0}/probe_records.json", mine, export) and p.rsplit("/", 1)[-1] not in ("weight.json", "orphans.json")]
    if mine in touched and not removes:
        out.append(f"{mine}: only a unit that removes a gate (answered remove, and not falling back to later) writes a removal row")
    if removes and mine not in touched:
        out.append(f"{own}: a removing unit writes its row to {mine} (`final` reads the removals from there)")
    return out


def _probe_diff_problems(base: object, head: object, own: str, removes: bool) -> list[str]:
    """Records added, changed or dropped between the branch point and HEAD may belong only to the unit's own row, and only a removing unit may touch the file."""
    def records(data: object) -> list:
        recs = data.get("records") if isinstance(data, dict) else None
        return recs if isinstance(recs, list) else []
    old, new = records(base), records(head)
    moved = [r for r in new if r not in old] + [r for r in old if r not in new]
    foreign = [r for r in moved if not removes or not (isinstance(r, dict) and r.get("row") == own)]
    return [f"probe_records.json: a wave unit may add or change only records of its own row ({own}), and only a removing unit may touch the file"] if foreign else []


def _findings_problems(lines: list, own: str, rel: str | None) -> list[str]:
    """``lines`` are the diff lines of the findings file (``-old`` / ``+new``): only the disposition line of the unit's own id may change."""
    own_line = re.compile(rf"^\s*(?:[-*]\s+)?Disposition:\s*{re.escape(own)}\s*:")
    return [f"{rel or 'the findings file'}: a wave unit may change only the disposition line of its own id ({own}); changed: {str(x)[1:][:80]!r}" for x in lines if not own_line.match(str(x)[1:])]


def _nothing_to_authorize(change: dict, moves: list, deltas: list, dropped: list, export: str | None = None, golden: str | None = None) -> bool:
    """The unit removes and moves nothing an ac-at-start item could authorize (no lock, trace, ``REQUIRED``, delta, gate change, refreshed promise export or any file in the golden folder, such as the promise list or a promise test edited in place): it needs no item."""
    return not (change.get("removals") or change.get("gone") or moves or deltas or dropped or change.get("required_dropped") or change.get("required_touched") or any(p == export or (golden and p.startswith(golden + "/")) for p in change.get("touched") or []))


def check(change: dict, ctx: dict) -> dict:
    """``{"ok", "unit", "refusals", "fallback_later"}`` for one wave unit's change; nothing is written."""
    out: list[str] = []
    flags = {"fallback_later": False}
    target = unit_target(change.get("unit"))
    if target is None:
        return {"ok": False, "unit": change.get("unit"), "refusals": [f"{change.get('unit')!r} is not a wave unit id (Wf-F-nn or Ww-W-nn)"], "fallback_later": False}
    prefix, own = target
    res = ctx["resolved"]
    if prefix == "Wf":
        do, approved = "fix", res.get("findings", {}).get(own) == "fix"
    else:
        do = res.get("weight", {}).get(own, {}).get("do")
        approved = do in _WEIGHT_DO
    if not approved:
        out.append(f"{own} is not approved for the wave (gate 1 answered later or no, or never listed it); rows found after gate 1 default to later")
        return {"ok": False, "unit": change["unit"], "refusals": out, "fallback_later": False}
    if not ctx.get("tz_merged"):
        out.append("the wave starts after Tz is merged: Tz is not")
    if not ctx.get("closure_ok"):
        out.append("the wave starts after the closure check: it has not passed")
    deltas = _dicts(change, "deltas")
    moves, ac_items, removals = _dicts(change, "moves"), _dicts(change, "ac_items"), _dicts(change, "removals")
    dropped = _dicts(change, "deltas_dropped")
    out += [f"delta for {d.get('scenario')}/{d.get('field')} does not cite {own}: each wave unit writes its own deltas citing its own id" for d in deltas if own not in (d.get("cites") or [])]
    out += [f"{m.get('scenario')} ({m.get('field') or 'any field'}) moved with no approved delta citing {own} (a frozen file's delta must also name its before and after hash)" for m in moves if not _tied(m, deltas, own)]
    if _nothing_to_authorize(change, moves, deltas, dropped, ctx.get("fresh_export"), ctx.get("golden_dir")) and (prefix == "Wf" or do == "remove_if_tp_test"):   # nothing a lock or an item covers changed (a finding whose tests already exist, a conditional row falling back to later): no item is needed; an empty keep+promise or removal unit is still refused
        flags["fallback_later"] = do == "remove_if_tp_test"
    elif not [i for i in ac_items if i.get("kind") in ("change", "remove")]:
        out.append("no ac-at-start `change` or `remove` item in the diff (P21: the item authorizes the lock change)")
    gone = list(change.get("gone") or [])   # gates that no longer exist in an enforcement source (ci.yml job, hook, guard, verifier)
    own_entry = res.get("weight", {}).get(own, {}).get("entry") if prefix == "Ww" else None
    out += [f"gate {g} disappeared from an enforcement source and is not this unit's own row" for g in gone if g != own_entry]
    if own_entry in gone and not removals:
        removals = [{"row": own, "files": []}]   # edited out of its file: still a removal, with every removal rule
    out += [f"{p}: an earlier approved delta was changed or removed (approved deltas are append-only)" for p in
            [f"{d.get('scenario')}/{d.get('field')}" for d in dropped]]
    removes_gate = prefix == "Ww" and do in ("remove", "remove_if_tp_test")
    if removes_gate:
        for r in removals:
            _removal(r, own, do, ctx, out, flags)
    else:   # a finding fix or a keep+promise unit removes no gate: it may delete its own files (a dead helper, a split file), but not a gate's
        if gone or any(r.get("row") is not None for r in removals):
            out.append(f"a finding fix removes nothing: a removal needs a gate-1 weight row answered remove, and you pass --removals FILE to name its row and files ({own} is {'a finding' if prefix == 'Wf' else 'answered keep + write the promise'})")
        out += _deleted_problems([f for r in removals for f in r.get("files", [])], own, None, ctx)
    bloat_problems(change, {f for r in removals for f in r.get("files", [])}, out)
    if removals and removes_gate and not change.get("docs_updated"):
        out.append("a removed gate needs docs/hooks-and-pipeline.md updated in the same diff")
    out += [f"{p}: a wave unit never touches the operator's decisions file" for p in change.get("touched") or [] if p.rsplit("/", 1)[-1].startswith("decisions")]
    out += [f"{p}: dropped from the freeze test's REQUIRED set (a wave unit may add to the frozen harness set, never shrink it)" for p in change.get("required_dropped") or []]
    d_rel = ctx.get("definition_rel")
    out += [f"{p}: a wave unit never edits the conversion definition (it names which gates the checker watches)" for p in change.get("touched") or [] if d_rel and p == d_rel]
    removes = removes_gate and bool(removals) and not flags["fallback_later"]   # a conditional row that falls back to later by deleting nothing writes no row
    if removes_gate and do == "remove" and not removals:
        out.append(f"{own} was answered remove but nothing was removed: no file deleted, no gate gone from an enforcement source, no --removals row")
    out += _t0_problems(change.get("touched") or [], (ctx.get("t0_rel") or "").rstrip("/"), own, removes, ctx.get("fresh_export") if prefix == "Wf" else None)
    if "probes_base" in ctx:
        out += _probe_diff_problems(ctx["probes_base"], ctx.get("probes"), own, removes)
    out += _findings_problems(change.get("findings_lines") or [], own, ctx.get("findings_rel"))
    out += [f"probe_records.json: {p}" for p in probe_problems(ctx.get("probes"))]
    return {"ok": not out, "unit": change["unit"], "refusals": out, "fallback_later": flags["fallback_later"]}
