"""What finalizing a run may really do to the records it shares with other runs (campaign dfp-binding, unit G13). Pure: files are read through callbacks.

* ``retired``: the iterate-history deletions that retention (``tools/append_iterate_entry._apply_retention``) explains: a top-level entry (and its
  ``.test-results.json``), not pinned or protected, older than every unpinned entry left, with at least the retention cap of entries left. Quarantine
  reports, the backfill manifest and other runs' recent entries are never explained.
* ``record_problems``: the shared logs and curated docs only gain lines (no existing line is removed or changed, and the architecture-rules block stays as
  it was); the pipeline reference changes only the numbers of a line; the bloat baseline changes its ``entries`` only (those are judged elsewhere).
"""

from __future__ import annotations

import json
import re

from lib.iterate_entry import sort_key

__all__ = ["COUNTED_DOC", "CURATED", "INSERT_ONLY", "record_problems", "retired"]

ITERATES = ".shipwright/agent_docs/iterates/"
_EVIDENCE = ".test-results.json"
CURATED = (".shipwright/agent_docs/architecture.md", ".shipwright/agent_docs/conventions.md")
INSERT_ONLY = (*CURATED, ".shipwright/planning/adr/INDEX.md", ".shipwright/triage.jsonl")
COUNTED_DOC = "docs/hooks-and-pipeline.md"
_RULES = re.compile(r"<!-- shipwright:architecture-rules:begin.*?<!-- shipwright:architecture-rules:end -->", re.S)


def _is_entry(name: str) -> bool:
    return "/" not in name and name.startswith("iterate-") and name.endswith(".json") and not name.endswith(_EVIDENCE)


def _entry(text: str | None) -> dict | None:
    try:
        data = json.loads((text or "").lstrip("﻿"))
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("run_id"), str) else None


def retired(changed: dict[str, str], *, base_read, head_read, head_files, pins: set[str], cap: int, protected: set[str]) -> set[str]:
    """The deleted paths under the iterate history that retention explains."""
    deleted = {p for p, status in changed.items() if status == "D" and p.startswith(ITERATES)}
    if not deleted:
        return set()
    left = [e for f in head_files if f.startswith(ITERATES) and _is_entry(f[len(ITERATES):]) and (e := _entry(head_read(f))) is not None]
    unpinned = [e for e in left if e["run_id"] not in pins]
    if len(unpinned) < cap or not unpinned:
        return set()
    oldest_left = min(sort_key(e) for e in unpinned)
    out: set[str] = set()
    for path in deleted - protected:
        if not _is_entry(path[len(ITERATES):]):
            continue
        entry = _entry(base_read(path))
        if entry is None or entry["run_id"] in pins or not sort_key(entry) < oldest_left:
            continue
        out.add(path)
        evidence = path[: -len(".json")] + _EVIDENCE
        if evidence in deleted and evidence not in protected:
            out.add(evidence)
    return out


def _only_gained(before: list[str], after: list[str]) -> bool:
    rest = iter(after)
    return all(line in rest for line in before)   # `in` consumes the iterator: every old line, in its order


def _numbers_only(before: list[str], after: list[str]) -> bool:
    def shape(line: str) -> str:
        return re.sub(r"\d+", "0", line)
    return len(before) == len(after) and all(shape(a) == shape(b) for a, b in zip(before, after))


def record_problems(changed: dict[str, str], *, base_read, head_read, logs: set[str], bloat: tuple[str, str]) -> list[str]:
    """Problems with what the change does to shared records; ``logs``: further append-only logs, ``bloat``: the baseline's path at the base and at HEAD."""
    out: list[str] = []
    for path in sorted(set(changed) & {*INSERT_ONLY, *logs, COUNTED_DOC}):
        before, after = base_read(path), head_read(path)
        if after is None:
            out.append(f"{path}: a test-removal unit may not delete this file")
            continue
        if path == COUNTED_DOC:
            if before is None or not _numbers_only(before.splitlines(), after.splitlines()):
                out.append(f"{path}: a test-removal unit may only change the numbers of existing lines here (a test count)")
            continue
        old = (before or "").splitlines()
        if path.endswith(".jsonl"):
            old = list(dict.fromkeys(old))   # the merge resolver drops exact duplicate lines of a log
        if not _only_gained(old, after.splitlines()):
            out.append(f"{path}: finalizing only adds lines here, an existing line was removed or changed")
        if path in CURATED and _RULES.findall(before or "") != _RULES.findall(after):
            out.append(f"{path}: the architecture-rules block is not a unit's to change")
    base_rel, head_rel = bloat
    if head_rel in changed or base_rel in changed:
        rest = []
        for text in (base_read(base_rel), head_read(head_rel)):
            try:
                data = json.loads((text or "{}").lstrip("﻿"))
                rest.append({k: v for k, v in data.items() if k != "entries"})
            except (ValueError, AttributeError):
                rest.append(None)
        if base_read(base_rel) is not None and rest[0] != rest[1]:
            out.append(f"{head_rel}: a removal unit changes only the bloat entry of its own test file")
    return out
