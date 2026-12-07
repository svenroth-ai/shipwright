#!/usr/bin/env python3
"""See and answer the waiting notes of the doc inbox. A release applies what was answered.

    route_bullets.py --project-root . --list                 # waiting notes with a proposal each
    route_bullets.py --project-root . --list --needs-me       # only the notes the reviewers left to the operator
    route_bullets.py --project-root . --answer FILE rule      # rule | check | delete | constitution
    route_bullets.py --project-root . --answer FILE rule --text "one line" --section "## Naming"
    route_bullets.py --project-root . --summary               # context load: 20 newest + "N more pending"

At a release independent reviewers answer what they agree on (``judge_doc_notes.py``). An answer given here is
the operator's: an agent records one only when the operator gave it, and ``--answer``
refuses inside an unattended campaign unit. This tool never
edits conventions.md / architecture.md; ``/shipwright-changelog`` applies answered notes in the
release commit (``lib/doc_inbox.py``). Exit 0 ok, 1 refused (nothing written), 2 usage.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import doc_inbox  # noqa: E402
from lib.doc_bullets import pending, render_pending_summary, visible  # noqa: E402
from lib.doc_inbox_text import rule_text  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402


def _reviewers(panel: object) -> str:
    """What each reviewer said, from the record's ``panel`` block (a hand-editable file)."""
    if not isinstance(panel, dict) or not isinstance(panel.get("voices"), dict):
        return ""
    said = []
    for name, vote in panel["voices"].items():
        vote = vote if isinstance(vote, dict) else {}
        flag = " (constitution)" if vote.get("constitution") else ""
        said.append(f"{name}: {vote.get('verdict', 'no answer')}{flag}")
    return ", ".join(said)


def listing(project_root: Path | str) -> list[dict]:
    """The waiting notes with their proposal and answer; writes nothing."""
    out = []
    for b in pending(project_root)[0]:
        try:
            record, _new = doc_inbox.record_of(project_root, b)
        except doc_inbox.InboxError as exc:
            record = {"proposal": "", "why": str(exc), "answer": "(unreadable)"}
        panel = record.get("panel") if isinstance(record.get("panel"), dict) else {}
        needs = panel.get("outcome") == "operator" and not record.get("answer")
        out.append({"file": b.path.name, "target": b.target, "proposal": record.get("proposal", ""),
                    "needs_operator": needs, "panel_why": str(panel.get("why", "")), "reviewers": _reviewers(panel),
                    "why": record.get("why", ""), "answer": record.get("answer", ""), "text": b.text,
                    "rule_text": record.get("rule_text") or rule_text(b)})
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--project-root", default=".")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="waiting notes with a proposal each")
    mode.add_argument("--answer", nargs=2, metavar=("FILE", "ANSWER"), help="|".join(doc_inbox.ANSWERS))
    mode.add_argument("--summary", action="store_true", help="print the context-load view and exit")
    p.add_argument("--text", default="", help="the rule wording (default: the note without date and pointer)")
    p.add_argument("--section", default="", help=f"heading the rule goes under (default: {doc_inbox.RULES_HEADING})")
    p.add_argument("--json", action="store_true", help="--list as JSON")
    p.add_argument("--needs-me", action="store_true", help="--list only the notes left to the operator")
    a = p.parse_args(argv)
    ensure_utf8_stdout()  # notes carry '—' / '→'; a piped cp1252 stdout would crash
    try:
        if a.summary:
            text = render_pending_summary(a.project_root)
            if text:
                print("Pending notes (doc inbox, not yet routed into architecture.md / conventions.md):")
                print(text)
        elif a.answer:
            if os.environ.get("SHIPWRIGHT_LOOP_UNIT_ID", "").strip():
                raise doc_inbox.InboxError("an unattended campaign unit cannot answer a note; the operator does")
            record = doc_inbox.answer_note(a.project_root, *a.answer, text=a.text, section=a.section)
            earlier = f" (replaces the earlier answer {record['replaced']})" if record["replaced"] else ""
            print(visible(f"recorded {record['answer']} for {record['file']}{earlier}; the next release applies it"))
        else:
            rows = [r for r in listing(a.project_root) if r["needs_operator"] or not a.needs_me]
            if a.json:
                print(json.dumps(rows, indent=2))  # ASCII only: no raw escape can reach a terminal
            else:
                print(f"{len(rows)} waiting note(s)")
                for r in rows:
                    v = {k: visible(x) for k, x in r.items()}  # a record is hand-editable text
                    left = (f"\n  reviewers: {v['panel_why']}" + (f" [{v['reviewers']}]" if r["reviewers"] else "")
                            if r["panel_why"] else "")
                    print(f"- {v['file']}\n  note: {v['text'][2:]}\n  proposal: {v['proposal']} ({v['why']}){left}"
                          f"\n  answer: {v['answer'] or '(open)'}")
    except doc_inbox.InboxError as exc:
        print(f"ERROR: {visible(exc)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
