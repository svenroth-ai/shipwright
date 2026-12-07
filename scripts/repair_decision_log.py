#!/usr/bin/env python3
"""Repair THIS repository's decision log from a reviewed plan (maintainer tool).

    uv run scripts/repair_decision_log.py --plan plan.json [--project-root .] [--apply] [--json]

Not part of the shipped plugins. ``write_decision_log.py --supersedes`` marks a
replaced entry only while it records the successor; this tool does what is left:

* ``close_fences``: ``[{"after": line, "count": n}]`` adds the missing closing
  fence below every line equal to ``line`` (an import cut a code block open, so
  the entries after it were read as code);
* ``duplicates``: ``[{"stub": "ADR-9", "of": "ADR-1", "evidence": "..."}]`` cuts
  the second copy down to ``### ADR-9: duplicate of ADR-1``; the number stays.
  A line only the copy has refuses the item, unless ``"keep": [line]`` carries it
  into the stub or ``"paraphrase": "why"`` names the copy as a rewording;
* ``links``: ``[{"old": "ADR-1", "new": "ADR-2", "evidence": "..."}]`` marks an
  existing pair on both sides;
* ``stubs``: ``[{"entry": "ADR-1", "class": "split", "evidence": "..."}]`` cuts an
  entry down to its heading and the fields its readers use
  (``decision_log_stubs``). Class
  ``superseded`` takes an entry the log already marks as replaced; the classes in
  ``FINISHED_WORK`` take a record of finished work and mark it ``deprecated``
  (``lib/adr_retention``). The removed text stays in git history only.

Which entry duplicates or replaces which is a judgement made in the plan; code
only checks that it can be applied. Without ``--apply`` nothing is written. A
second run changes nothing while the named entries are unchanged. Exit codes:
0 done or nothing to do (a failed index refresh prints a warning), 1 refused and
nothing written.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from decision_log_stubs import PlanError, eol_of, is_stub, one, stub_entry  # noqa: E402,F401
# _FENCE_RE is the parser's own fence rule, imported although private: this tool
# must agree with adr_entries on what is code. A change there applies here too.
from lib.adr_entries import _FENCE_RE, Entry, id_key  # noqa: E402
from lib.adr_supersede import (  # noqa: E402
    SupersedeError, log_lock_path, mark_superseded, resolve_targets, write_log,
)
from lib.decision_log_index import DECISION_LOG_PATH, refresh_best_effort  # noqa: E402
from lib.file_lock import LockTimeout, file_lock  # noqa: E402

_SHAPE = {"close_fences": ("after", "count"), "duplicates": ("stub", "of", "evidence"),
          "links": ("old", "new", "evidence"), "stubs": ("entry", "class", "evidence")}

_ENTRY_HEAD = re.compile(r"^ {0,3}##+ (?:ADR|DR)-\d")


def check_plan(plan: object) -> dict:
    if not isinstance(plan, dict) or set(plan) - set(_SHAPE):
        got = sorted(plan) if isinstance(plan, dict) else type(plan).__name__
        raise PlanError(f"a plan is an object with the keys {sorted(_SHAPE)}, got {got!r}")
    for section, keys in _SHAPE.items():
        items = plan.get(section, [])
        if not isinstance(items, list):
            raise PlanError(f"{section}: expected a list")
        for item in items:
            missing = [k for k in keys if not isinstance(item, dict) or not str(item.get(k, "")).strip()]
            if missing:
                raise PlanError(f"{section}: {item!r} has no {', '.join(missing)}")
            keep = item.get("keep", [])
            if not isinstance(keep, list) or not all(isinstance(line, str) for line in keep):
                raise PlanError(f"{section}: keep must be a list of lines, got {keep!r}")
            if "count" in keys and (type(item["count"]) is not int or item["count"] < 1):
                raise PlanError(f"{section}: count must be a whole number from 1, got {item['count']!r}")
    return plan


def _unclosed_fence(lines: list[str], at: int) -> str:
    """The fence open at line ``at`` that no line closes before the next entry heading, else ""."""
    fence = ""
    for line in lines[: at + 1]:
        mark = _FENCE_RE.match(line)
        run = mark.group("fence") if mark else ""
        if not fence:
            fence = run
        elif run and run[0] == fence[0] and len(run) >= len(fence):
            fence = ""
    for line in lines[at + 1:] if fence else []:
        text = line.strip()
        if text.startswith(fence) and set(text) == {fence[0]}:
            return ""
        if _ENTRY_HEAD.match(line):
            break
    return fence


def close_fence(content: str, after: str, count: int) -> str:
    lines = content.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.rstrip("\r\n") == after]
    if len(hits) != count:
        raise PlanError(f"close_fences: {after!r} is on {len(hits)} lines, expected {count}")
    added = 0
    for hit in hits:  # in file order: closing one block changes what the next line is part of
        i = hit + added
        if fence := _unclosed_fence(lines, i):
            eol = eol_of(lines[i] if lines[i].endswith("\n") else lines[0])
            if not lines[i].endswith("\n"):
                lines[i] += eol
            lines.insert(i + 1, fence + eol)
            added += 1
    return "".join(lines)


def _text(lines: list[str], entry: Entry) -> list[str]:
    body = (line.strip() for line in lines[entry.start + 1:entry.end])
    return [line for line in body if line not in ("", "---")]


def stub_duplicate(content: str, stub: str, original: str, keep: tuple[str, ...] = (),
                   paraphrase: str = "") -> str:
    _, copy = one(content, stub)
    _, kept = one(content, original)
    title = f"duplicate of {kept.ref}"
    lines = content.splitlines(keepends=True)
    own = _text(lines, copy)
    if absent := [line for line in keep if line not in own]:
        raise PlanError(f"duplicates: {copy.ref} has no line to keep: {absent}")
    if copy.title == title and copy.superseded_by == (kept.ref,):
        return content
    if copy.title.casefold() != kept.title.casefold():
        raise PlanError(f"duplicates: {copy.ref} and {kept.ref} are not copies, their titles differ")
    if {id_key(r) for r in copy.supersedes} - {id_key(r) for r in kept.supersedes}:
        raise PlanError(f"duplicates: {copy.ref} supersedes decisions {kept.ref} does not; a stub would drop that")
    resolve_targets(content, [copy.ref], kept.ref)
    resolve_targets(content, [kept.ref])
    carried = {*_text(lines, kept), *keep}
    if copy.date:
        carried |= {line for line in own if line.startswith("- **Date") and copy.date in line}
    if (lost := [line for line in own if line not in carried]) and not paraphrase.strip():
        raise PlanError(f"duplicates: {copy.ref} has lines {kept.ref} lacks; keep them or name a paraphrase: {lost}")
    eol = eol_of(lines[copy.start])
    end = copy.end
    while end > copy.start + 1 and lines[end - 1].strip() in ("", "---"):
        end -= 1
    block = [f"### {copy.ref}: {title}", "", "- **Status:** superseded", f"- **Superseded-by:** {kept.ref}"]
    if copy.date:
        block.append(f"- **Date:** {copy.date}")
    block += keep
    return "".join(lines[:copy.start] + [line + eol for line in block] + lines[end:])


def link(content: str, old: str, new: str) -> str:
    at_old, target = one(content, old)
    at_new, successor = one(content, new)
    if at_new <= at_old:
        raise PlanError(f"links: {successor.ref} stands above {target.ref}; a successor is recorded later")
    if successor.status in ("rejected", "proposed"):
        raise PlanError(f"links: {successor.ref} is {successor.status} and replaces nothing")
    if target.status not in ("", "accepted", "superseded"):
        raise PlanError(f"links: {target.ref} is {target.status}, not a decision in force")
    resolve_targets(content, [target.ref], successor.ref)
    if target.status != "superseded" or id_key(successor.ref) not in [id_key(r) for r in target.superseded_by]:
        content = mark_superseded(content, [target.ref], successor.ref)
    _, successor = one(content, new)
    if target.key not in [id_key(r) for r in successor.supersedes]:
        lines = content.splitlines(keepends=True)
        at = next((i for i, text in successor.body if text.startswith("- **Context")), successor.start + 1)
        lines.insert(at, f"- **Supersedes:** {target.ref}{eol_of(lines[successor.start])}")
        content = "".join(lines)
    return content


def apply_plan(content: str, plan: dict) -> tuple[str, list[str]]:
    """The repaired log and one line per change made."""
    steps = [(f"close the code block below {f['after']!r}",
              lambda c, f=f: close_fence(c, f["after"], f["count"])) for f in plan.get("close_fences", [])]
    steps += [(f"{d['stub']} becomes a stub of {d['of']}",
               lambda c, d=d: stub_duplicate(c, d["stub"], d["of"], tuple(d.get("keep", ())),
                                             str(d.get("paraphrase", "")))) for d in plan.get("duplicates", [])]
    steps += [(f"{p['old']} superseded by {p['new']}: {p['evidence']}",
               lambda c, p=p: link(c, p["old"], p["new"])) for p in plan.get("links", [])]
    steps += [(f"{s['entry']} becomes a stub ({s['class']}): {s['evidence']}",
               lambda c, s=s: stub_entry(c, s["entry"], s["class"])) for s in plan.get("stubs", [])]
    changes: list[str] = []
    for label, step in steps:
        after = step(content)
        if after != content:
            changes.append(label)
        content = after
    return content, changes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--apply", action="store_true", help="write the log and refresh the indexes")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.project_root)
    log_path = root / DECISION_LOG_PATH
    try:
        plan = check_plan(json.loads(Path(args.plan).read_text(encoding="utf-8")))
        if not log_path.is_file():
            raise PlanError(f"no {DECISION_LOG_PATH} under {root}")
        with file_lock(log_lock_path(log_path), timeout_seconds=10.0):
            before = log_path.read_bytes().decode("utf-8")
            after, changes = apply_plan(before, plan)
            if args.apply and after != before:
                write_log(log_path, after)
    except (PlanError, SupersedeError, LockTimeout, OSError, ValueError) as exc:
        print(f"refused, nothing written: {exc}", file=sys.stderr)
        return 1
    applied = args.apply and bool(changes)
    if args.apply and (warning := refresh_best_effort(root)):
        print(f"warning: {warning}", file=sys.stderr)
    if args.json:
        print(json.dumps({"applied": applied, "changes": changes}))
    else:
        verb = "changed" if applied else "would change"
        print("\n".join([f"{len(changes)} {verb}", *changes]))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
