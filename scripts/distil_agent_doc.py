#!/usr/bin/env python3
"""One-time distillation of an agent doc's dated update bullets (agent-docs B2-B4, maintainer tool).

    uv run scripts/distil_agent_doc.py <command> --ledger L

  prepass  --doc architecture.md --ledger L   find every history bullet, decide what code can decide
  open     --doc ... --ledger L [--batch N]   print the bullets a model still has to judge
  verdicts --ledger L --file V.json           merge judged verdicts (all or nothing)
  check    --doc ... --ledger L [--base REF]  exit 1 unless every bullet has exactly one disposition
  strip    --doc ... --ledger L               remove the bullets; keeps pending decision drops documented

``--section "Heading"`` (repeatable) limits prepass, open, check and strip to the bullets under
exactly those headings. ``prepass`` never overwrites judged verdicts without ``--force``.

Exit codes: 0 ok, 1 refused (problems printed), 2 usage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.architecture_doc import (  # noqa: E402
    missing_entries, read_target_texts, run_id_documented, scan_drops, target_for_impact,
)
from distil_bullets import (  # noqa: E402
    RepoIndex, adr_index, check_ledger, headings, merge_verdicts, parse_history, prepass, strip_history,
)
from lib.doc_bullets import TARGETS, noted_runs, routing_dir  # noqa: E402
from lib.git_blob import blob_at  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402


#: B2 deletes that only conventions.md still writes about (agent-docs B2, for B3)
HELD = ".shipwright/planning/iterate/iterate-2026-12-07-b2-distil-architecture/conventions-only-carriers.jsonl"


def _rows(ledger: Path) -> list[dict]:
    return [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]


def _save(ledger: Path, rows: list[dict]) -> None:
    ledger.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    ledger.write_bytes(body.encode("utf-8"))


def _text(root: Path, doc: str, base: str = "") -> str:
    rel = f".shipwright/agent_docs/{doc}"
    if base:
        text = blob_at(root, base, rel)
        if text is None:
            raise SystemExit(f"{rel} does not exist at {base}")
        return text
    return (root / rel).read_bytes().decode("utf-8")


def keep_drops_documented(root: Path, doc: str, rows: list[dict], text: str, stripped: str) -> list[str]:
    """A pending decision drop that only removed bullets documented gets an applied inbox record.

    ``noted_runs`` then still counts the run as documented, and the release's sweep removes the record
    once the drop is aggregated (``lib.doc_inbox``). Any run id a bullet names counts, not only its
    anchor. Raises ``ValueError``, writing nothing, when a drop would lose its only trace and no
    bullet accounts for it. Returns the run ids that got a record.
    """
    target = next((name for name, (filename, _) in TARGETS.items() if filename == doc), "")
    agent_docs = root / ".shipwright" / "agent_docs"
    records, _ = scan_drops(agent_docs / "decision-drops")
    mine = [r for r in records if (target_for_impact(r.impact) or ("",))[0] == doc]
    texts = read_target_texts(agent_docs)
    undocumented = {r.run_id for r in missing_entries(mine, texts)}
    texts[doc] = stripped + "".join(f"\n<!-- inbox: {run} -->" for run in sorted(noted_runs(root, target)))
    newly = sorted({r.run_id for r in missing_entries(mine, texts)} - undocumented)
    by_id = {r["id"]: r["disposition"] for r in rows}
    answers = {}
    for run in newly:
        named = [by_id[b.id] for b in parse_history(text) if b.id in by_id and run_id_documented(b.text, run)]
        if not named:
            raise ValueError(f"stripping would leave the pending drop {run} undocumented")
        answers[run] = next((d for d in named if d != "delete"), "delete")
    for run, answer in answers.items():
        digest = hashlib.sha256(run.encode("utf-8")).hexdigest()[:8]
        name = f"{target}--{run}--00000000--{digest}.md"
        path = routing_dir(root) / f"{name.removesuffix('.md')}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {"file": name, "target": target, "run_key": run, "answer": answer,
                "answered_by": "distillation", "applied": True}
        path.write_bytes((json.dumps(body, indent=2) + "\n").encode("utf-8"))
    return newly


def held_problems(root: Path, doc: str, rows: list[dict], text: str) -> list[str]:
    """A conventions.md bullet that is the only written trace of a B2 delete needs another carrier."""
    held_file = root / HELD
    if doc != "conventions.md" or not held_file.exists():
        return []
    held = {run for entry in _rows(held_file) for run in entry["runs"]}
    bullets = {b.id: b for b in parse_history(text)}
    problems = []
    for row in rows:
        bullet = bullets.get(row.get("id"))
        runs = sorted(run for run in held if bullet and run_id_documented(bullet.text, run))
        carrier = str(row.get("carrier", ""))
        if runs and row.get("disposition") == "delete" and not (
                carrier and (root / carrier).is_file() and Path(carrier).name != doc):
            problems.append(f"{row['id']}: only trace of {', '.join(runs)}; deleting it needs a carrier file")
    return problems


def rule_line_present(row: dict, lines: list[str]) -> bool:
    """A rule is its own line; a pending check or constitution change carries the release's mark after it."""
    line = f"- {row.get('rule_text')}"
    return line in lines or (row["disposition"] != "rule" and any(x.startswith(line + " (pending ") for x in lines))


def dead_adr_pointers(root: Path, text: str) -> list[str]:
    """ADR ids the doc names that lead nowhere useful: unknown, or only a superseded/deprecated stub."""
    log = root / ".shipwright" / "agent_docs" / "decision_log.md"
    status, _ = adr_index(log.read_text(encoding="utf-8") if log.exists() else "")
    return [f"{adr} leads nowhere useful ({status.get(adr, 'unknown')})"
            for adr in sorted(set(re.findall(r"ADR-\d+", text)))
            if status.get(adr, "unknown") in ("unknown", "superseded", "deprecated")]


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("prepass", "open", "verdicts", "check", "strip"))
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--doc", default="architecture.md", choices=("architecture.md", "conventions.md"))
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--file", default="", help="verdicts: JSON list of {id, disposition, reason, ...}")
    parser.add_argument("--base", default="", help="check: read the doc at this git ref")
    parser.add_argument("--batch", type=int, default=0, help="open: print the Nth batch of 40 (1-based)")
    parser.add_argument("--section", action="append", default=[], help="only bullets under this exact heading")
    parser.add_argument("--force", action="store_true", help="prepass: overwrite judged verdicts")
    args = parser.parse_args(argv)
    root = Path(args.project_root).resolve()
    ledger = Path(args.ledger)
    sections = tuple(args.section)
    unknown = [h for h in sections if h not in headings(_text(root, args.doc, args.base))]
    if unknown:
        print(f"no heading {', '.join(unknown)} in {args.doc}")
        return 1

    if args.command == "prepass":
        if ledger.exists() and not args.force and any(r["by"] not in ("", "prepass") for r in _rows(ledger)):
            print(f"{ledger} holds judged verdicts; --force overwrites them")
            return 1
        tracked = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True,
                                 check=True).stdout.decode("utf-8").split("\0")
        log = root / ".shipwright" / "agent_docs" / "decision_log.md"
        rows = prepass(parse_history(_text(root, args.doc), sections), RepoIndex.build(root, [t for t in tracked if t]),
                       log.read_text(encoding="utf-8") if log.exists() else "")
        _save(ledger, rows)
        decided = sum(1 for r in rows if r["disposition"])
        print(f"{len(rows)} bullets: {decided} decided by the pre-pass, {len(rows) - decided} left to judge")
        return 0

    rows = _rows(ledger)
    if args.command == "open":
        by_id = {b.id: b for b in parse_history(_text(root, args.doc, args.base))}
        todo = [r for r in rows if not r["disposition"]]
        if args.batch:
            todo = todo[(args.batch - 1) * 40:args.batch * 40]
        for r in todo:
            gone = f" | gone: {', '.join(r['missing'])}" if r["missing"] else ""
            print(f"[{r['id']}] adr={','.join(r['adr']) or '-'}{gone}\n{by_id[r['id']].text}")
        return 0
    if args.command == "verdicts":
        problems = merge_verdicts(rows, json.loads(Path(args.file).read_text(encoding="utf-8")))
        if not problems:
            _save(ledger, rows)
    elif args.command == "check":
        judged = _text(root, args.doc, args.base)
        problems = check_ledger(parse_history(judged, sections), rows) + held_problems(root, args.doc, rows, judged)
        if args.base:  # judged against the old doc, so the doc of today must show the result
            current = _text(root, args.doc)
            lines = current.splitlines()
            problems += [f"rule missing from {args.doc}: {r['rule_text']}" for r in rows
                         if r["disposition"] != "delete" and not rule_line_present(r, lines)]
            problems += [f"history bullet still in {args.doc}, line {b.line}"
                         for b in parse_history(current, sections)]
            problems += dead_adr_pointers(root, current)
        if not problems:
            counts: dict[str, int] = {}
            for r in rows:
                counts[f"{r['by']}:{r['disposition']}"] = counts.get(f"{r['by']}:{r['disposition']}", 0) + 1
            print(f"{len(rows)} bullets, one disposition each: {json.dumps(counts, sort_keys=True)}")
    else:
        text = _text(root, args.doc)
        problems = check_ledger(parse_history(text, sections), rows) + held_problems(root, args.doc, rows, text)
        if not problems:
            stripped = strip_history(text, sections)
            try:  # records first: a failure leaves the doc as it was
                kept = keep_drops_documented(root, args.doc, rows, text, stripped)
            except ValueError as exc:
                problems = [str(exc)]
            else:
                (root / ".shipwright" / "agent_docs" / args.doc).write_bytes(stripped.encode("utf-8"))
                print(f"removed {len(rows)} bullets; inbox records for {len(kept)} pending drops: {', '.join(kept)}")
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
