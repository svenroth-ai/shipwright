#!/usr/bin/env python3
"""One-time distillation of an agent doc's dated update bullets (agent-docs B2-B4, maintainer tool).

    uv run scripts/distil_agent_doc.py <command> --ledger L

  prepass  --doc architecture.md --ledger L   find every history bullet, decide what code can decide
  open     --doc ... --ledger L [--batch N]   print the bullets a model still has to judge
  verdicts --ledger L --file V.json           merge judged verdicts (all or nothing)
  check    --doc ... --ledger L [--base REF]  exit 1 unless every bullet has exactly one disposition
  strip    --doc ... --ledger L               remove the bullets; keeps pending decision drops documented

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
    missing_entries, read_target_texts, scan_drops, target_for_impact,
)
from distil_bullets import (  # noqa: E402
    RepoIndex, adr_index, check_ledger, merge_verdicts, parse_history, prepass, strip_history,
)
from lib.doc_bullets import TARGETS, noted_runs, routing_dir  # noqa: E402
from lib.git_blob import blob_at  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402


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
    return (root / rel).read_text(encoding="utf-8")


def keep_drops_documented(root: Path, doc: str, rows: list[dict], stripped: str) -> list[str]:
    """An unaggregated decision drop whose only trace was a removed bullet gets an applied inbox record.

    ``noted_runs`` then still counts the run as documented, and the release's sweep removes the record
    once the drop is aggregated (``lib.doc_inbox``). Returns the run ids that got one.
    """
    target = next((name for name, (filename, _) in TARGETS.items() if filename == doc), "")
    agent_docs = root / ".shipwright" / "agent_docs"
    records, _ = scan_drops(agent_docs / "decision-drops")
    dispositions = {r["anchor"]: r["disposition"] for r in rows}
    texts = read_target_texts(agent_docs)  # then judge this doc as it will read once the bullets are gone
    texts[doc] = stripped + "".join(f"\n<!-- inbox: {run} -->" for run in sorted(noted_runs(root, target)))
    done = []
    mine = [r for r in records if (target_for_impact(r.impact) or ("",))[0] == doc]
    for record in missing_entries(mine, texts):
        run = record.run_id
        if run not in dispositions:
            continue  # was never documented by a bullet of this doc: not ours to hide
        digest = hashlib.sha256(run.encode("utf-8")).hexdigest()[:8]
        name = f"{target}--{run}--00000000--{digest}.md"
        path = routing_dir(root) / f"{name.removesuffix('.md')}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {"file": name, "target": target, "run_key": run, "answer": dispositions[run],
                "answered_by": "distillation", "applied": True}
        path.write_bytes((json.dumps(body, indent=2) + "\n").encode("utf-8"))
        done.append(run)
    return done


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
    args = parser.parse_args(argv)
    root = Path(args.project_root).resolve()
    ledger = Path(args.ledger)

    if args.command == "prepass":
        tracked = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True,
                                 check=True).stdout.decode("utf-8").split("\0")
        log = root / ".shipwright" / "agent_docs" / "decision_log.md"
        rows = prepass(parse_history(_text(root, args.doc)), RepoIndex.build(root, [t for t in tracked if t]),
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
        problems = check_ledger(parse_history(_text(root, args.doc, args.base)), rows)
        if args.base:  # judged against the old doc, so the doc of today must show the result
            current = _text(root, args.doc)
            lines = current.splitlines()
            problems += [f"rule missing from {args.doc}: {r['rule_text']}" for r in rows
                         if r["disposition"] != "delete" and not rule_line_present(r, lines)]
            problems += [f"history bullet still in {args.doc}, line {b.line}" for b in parse_history(current)]
            problems += dead_adr_pointers(root, current)
        if not problems:
            counts: dict[str, int] = {}
            for r in rows:
                counts[f"{r['by']}:{r['disposition']}"] = counts.get(f"{r['by']}:{r['disposition']}", 0) + 1
            print(f"{len(rows)} bullets, one disposition each: {json.dumps(counts, sort_keys=True)}")
    else:
        text = _text(root, args.doc)
        problems = check_ledger(parse_history(text), rows)
        if not problems:
            stripped = strip_history(text)
            kept = keep_drops_documented(root, args.doc, rows, stripped)  # first: a failure leaves the doc as it was
            (root / ".shipwright" / "agent_docs" / args.doc).write_bytes(stripped.encode("utf-8"))
            print(f"removed {len(rows)} bullets; inbox records for {len(kept)} pending drops: {', '.join(kept)}")
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
