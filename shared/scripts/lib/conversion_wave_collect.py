"""Collect the facts of one wave unit's change from git (campaign dfp-generator, unit G9).

``collect`` compares the commit ``head`` of a repository with ``base`` and returns the ``change`` that ``conversion_wave.check`` reads, so the checker
is fed by the repository and not by what a unit says about itself. The comparison is commit against commit, because the pull request carries the
commit: an edit that is not committed is not part of it and is not read (neither the diff, nor a file's hash, nor a lock, nor the AC record):

* ``moves``: every changed path that the freeze lock (``golden.lock.json``) froze, as ``{scenario: <path>, field: "sha256", before, after}`` (the form
  ``golden_trace.freeze_problems`` reads, with the locked hash and the hash of the file now, CRLF read as LF; the checker requires the delta to name both,
  so one delta cannot cover a file that also holds another edit), and every changed, added or removed entry of ``promise.lock.json`` as ``{scenario: "<path>::<test>"}``;
  ``REQUIRED`` files and trace files are in the freeze lock, so they are covered by the first rule;
* ``deltas``: the entries ADDED to ``approved_deltas.json`` since ``base`` (the file only grows: ``deltas_dropped`` lists entries that were changed or
  removed, which the checker refuses); added, removed or changed entries of ``golden.lock.json`` and of the freeze test's ``REQUIRED`` tuple are moves too;
* ``gone``: ids of the weight entries (``conversion_weight_sources``: hooks, CI jobs, verifiers, guards of the definition's ``enforcement_sources``) that
  existed at ``base`` and no longer exist, so a gate edited out of ``ci.yml`` or ``hooks.json`` is a removal even though no file was deleted;
* ``removals``: each deleted file; a unit that removes a gate names the row and its promise test in ``removals_file`` (a JSON list the unit writes:
  ``[{"row", "promise_test"?}]``), and the deleted files are attached to that row;
* ``bloat`` before and after, ``file_lines`` of every changed or added ``.py`` file (the 300-line cap), ``docs_updated`` (``docs/hooks-and-pipeline.md``),
  and ``ac_items`` of the unit's own AC record; ``required_touched`` lists the ``REQUIRED`` harness files edited in place (a plugin without a freeze lock yet has no move for them).

Only ``git`` is run, read-only. A file that cannot be read (a binary, a bad JSON where JSON is required) is an error, never an empty fact.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import subprocess
from pathlib import Path

from lib import shipwright_paths as _sp
from lib.conversion_baseline import required_paths
from lib.conversion_weight_sources import entries_for

__all__ = ["ac_items", "changes", "collect", "head_commit"]

_DOCS = "docs/hooks-and-pipeline.md"


def _git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])} failed: {(r.stderr or '').strip()[:200]}")
    return r.stdout


def _show(root: Path, base: str, rel: str) -> str | None:
    r = subprocess.run(["git", "-C", str(root), "show", f"{base}:{rel}"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    return r.stdout if r.returncode == 0 else None


def _json(text: str | None, what: str):
    try:
        return None if text is None else json.loads(text.lstrip("﻿"))
    except ValueError as exc:
        raise ValueError(f"{what} is not valid JSON: {exc}") from exc


def head_commit(root: Path | str) -> str:
    """The full id of ``HEAD`` (what the pull request carries)."""
    return _git(Path(root), "rev-parse", "--verify", "HEAD").strip()


def changes(root: Path, base: str, head: str) -> dict[str, str]:
    """``{path: A|M|D}`` of commit ``head`` against ``base`` (nothing uncommitted, no untracked file)."""
    out: dict[str, str] = {}
    parts = [p for p in _git(root, "diff", "--name-status", "--no-renames", "-z", base, head).split("\0") if p]
    for status, path in zip(parts[::2], parts[1::2]):
        out[path] = status[0]
    return out


def _sha(root: Path, head: str, rel: str) -> str | None:
    """sha256 of the file at ``head`` with CRLF read as LF (the freeze test's hash), ``None`` when it is gone."""
    r = subprocess.run(["git", "-C", str(root), "show", f"{head}:{rel}"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    return hashlib.sha256(r.stdout.replace(b"\r\n", b"\n")).hexdigest() if r.returncode == 0 else None


def _lock_entries(root: Path, base: str, head: str, rel: str) -> tuple[dict, dict]:
    return _json(_show(root, base, rel), f"{rel} at {base}") or {}, _json(_show(root, head, rel), f"{rel} at {head}") or {}


def ac_items(root: Path, head: str, run_id: str | None) -> list[dict]:
    text = _show(root, head, f".shipwright/planning/iterate/{run_id}/ac-record.jsonl") if run_id else None
    if not text:
        return []
    recs = [json.loads(line) for line in text.splitlines() if line.strip()]
    return list(max(recs, key=lambda r: r.get("seq", 0)).get("items", [])) if recs else []


def _line_count(root: Path, head: str, rel: str) -> int:
    text = _show(root, head, rel)
    if text is None:   # a file that cannot be read is an error, never a file of zero lines under the cap
        raise RuntimeError(f"cannot read {rel} at {head[:9]} to count its lines")
    return len(text.splitlines())


def _findings_lines(root: Path, base: str, head: str, rel: str | None) -> list[str]:
    """The changed lines of the findings file between ``base`` and ``head``, each as ``-old`` or ``+new`` (empty when unchanged or not named)."""
    if not rel:
        return []
    new = _show(root, head, rel)
    if new is None:   # the file the unit is held to cannot be read at HEAD: never read as an empty file on both sides
        raise RuntimeError(f"cannot read the findings file {rel} at {head[:9]}")
    old = (_show(root, base, rel) or "").splitlines()   # absent at the branch point: a newly added file, every line is an addition
    a, b = old, new.splitlines()
    out: list[str] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            out += [f"-{x}" for x in a[i1:i2]] + [f"+{x}" for x in b[j1:j2]]
    return out


def _entry_ids(definition: dict | None, view) -> set[str]:
    return {e["id"] for e in entries_for(definition, view)} if definition else set()


def collect(root: Path | str, base: str, head: str, unit: str, golden_dir: str, run_id: str | None = None, removals_file: str | None = None,
            definition: dict | None = None, base_view=None, now_view=None) -> dict:
    """The ``change`` of ``unit`` (see the module text). ``base`` and ``head`` are commit ids; ``golden_dir`` is the repo-relative folder of ``golden.lock.json`` and the promise lock.

    ``definition`` with the two views (at ``base`` and now) enables ``gone``; without them ``gone`` is empty (a caller that omits them says so)."""
    root = Path(root)
    changed = changes(root, base, head)
    old_g, new_g = (x.get("files", {}) for x in _lock_entries(root, base, head, f"{golden_dir}/golden.lock.json"))   # {"files": {path: sha256}, "version": 1}
    old_p, new_p = (x.get("promises", {}) for x in _lock_entries(root, base, head, f"{golden_dir}/promise.lock.json"))   # {"promises": {"path::test": ...}, ...}
    frozen_paths = {p for p in changed if p in old_g} | {k for k in set(old_g) | set(new_g) if old_g.get(k) != new_g.get(k)}
    moves = [{"scenario": p, "field": "sha256", "before": old_g.get(p), "after": _sha(root, head, p)} for p in sorted(frozen_paths)]
    moves += [{"scenario": k, "field": None} for k in sorted(set(old_p) | set(new_p)) if old_p.get(k) != new_p.get(k)]
    freeze = f"{golden_dir}/test_trace_freeze.py"
    old_r = required_paths(_show(root, base, freeze))
    new_r = required_paths(_show(root, head, freeze))
    moves += [{"scenario": f"REQUIRED:{k}", "field": None} for k in sorted(old_r ^ new_r)]
    required_dropped = sorted(old_r - new_r)   # the frozen harness set only grows inside a wave: shrinking it is a baseline removal no unit may make
    now_d = _json(_show(root, head, f"{golden_dir}/approved_deltas.json"), "approved_deltas.json at the head") or []
    old_d = _json(_show(root, base, f"{golden_dir}/approved_deltas.json"), "approved_deltas.json at the base") or []
    now_d, old_d = (d if isinstance(d, list) else [] for d in (now_d, old_d))
    removed_files = sorted(p for p, s in changed.items() if s == "D")
    rows = _json(Path(removals_file).read_text(encoding="utf-8"), removals_file) if removals_file else []
    removals = [{**r, "files": removed_files} for r in rows]
    if removed_files and not rows:
        removals = [{"row": None, "files": removed_files}]   # a deletion nobody attached to a row: the checker refuses it
    bloat_now, bloat_then = _sp.rel_at("bloat_baseline", head, root), _sp.rel_at("bloat_baseline", base, root)   # the layout module, never a root name
    lines = {p: _line_count(root, head, p) for p, s in sorted(changed.items()) if s != "D" and p.endswith(".py")}
    # the unit's AC record only counts when it is part of this diff
    return {"unit": unit, "moves": moves, "deltas": [d for d in now_d if d not in old_d], "deltas_dropped": [d for d in old_d if d not in now_d], "required_dropped": required_dropped, "required_touched": sorted(p for p in changed if p in old_r),
            "ac_items": ac_items(root, head, run_id) if f".shipwright/planning/iterate/{run_id}/ac-record.jsonl" in changed else [], "removals": removals, "gone": sorted(_entry_ids(definition, base_view) - _entry_ids(definition, now_view)),
            "bloat": {"before": (_json(_show(root, base, bloat_then), bloat_then) or {}).get("entries", []), "after": (_json(_show(root, head, bloat_now), bloat_now) or {}).get("entries", [])},
            "file_lines": lines, "findings_lines": _findings_lines(root, base, head, (definition or {}).get("findings_file")), "touched": sorted(changed), "docs_updated": changed.get(_DOCS) in ("A", "M")}
