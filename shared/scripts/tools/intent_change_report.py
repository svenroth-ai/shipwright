"""Classify the level of a change and print the "what changed for you" block (intent pyramid U2c, brief sections 4 and 6a).

    uv run shared/scripts/tools/intent_change_report.py level --base-ref REF [--event-json FILE]
    uv run shared/scripts/tools/intent_change_report.py block --base-ref REF --event-json FILE [--page-link URL]

``REF`` is the merge-base the change started from (the diff runs to the working tree). ``level`` prints JSON: the level
(none / fr_ac / cap_scn / intent), the changed intent.md elements, the ids that need a question (build it with
``intent_confirm_question.py --diff ID --old-ref REF``) and the ids removed. ``block`` prints one to three lines for F12 from
the spec-impact record (``--event-json``: the F5b extras with ``spec_impact``, ``affected_frs``, ``new_frs``). Without
``intent.md`` on either side the answer says so ("not applicable") and nothing fails. When a human element changed and no ``--page-link`` is given, ``block`` renders the read page to
``.shipwright/runtime/intent-page.md`` and prints that path as the link. Exit 0 ok, 1 refused (stderr).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.intent_change_level import RefUnresolved, changed_paths, classify, old_intent_from_ref, spec_changed  # noqa: E402
from lib.intent_page import load_context, render_page  # noqa: E402
from lib.intent_parser import read_intent  # noqa: E402
from lib.intent_stand import stand_line  # noqa: E402
from lib.intent_summary import PAGE_RELPATH  # noqa: E402     # generated, never committed: rendered again on every call
from lib.intent_what_changed import build_block, load_fr_index  # noqa: E402


def _event(path: str | None) -> dict:
    if not path:
        return {}
    data = json.loads(path if path.lstrip().startswith("{") else Path(path).read_text(encoding="utf-8"))      # a file, or the inline JSON itself
    if not isinstance(data, dict):
        raise ValueError("--event-json must hold a JSON object")
    return data


def analyse(root: Path, ref: str, event: dict) -> tuple[dict, dict | None]:
    doc = read_intent(root)
    unresolved = False
    try:
        old = old_intent_from_ref(root, ref)
    except (RefUnresolved, OSError):
        if doc is not None:
            raise
        old, unresolved = None, True    # no intent.md and no base to compare with (a repo without a remote): not applicable, never a failure
    paths = [] if unresolved else changed_paths(root, ref)
    level = classify(old, doc, spec_touched=spec_changed(paths),
                     fr_ids=() if event.get("spec_impact") == "none" else
                     tuple(f for k in ("affected_frs", "new_frs") if isinstance(event.get(k), list) for f in event[k] if isinstance(f, str)))
    if unresolved:
        level["base"] = "unresolved"
    return level, doc


def main(argv: list[str] | None = None, out=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=["level", "block"])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--base-ref", required=True)
    ap.add_argument("--event-json")
    ap.add_argument("--page-link")
    args = ap.parse_args(argv)
    root = Path(args.project_root)
    try:
        if args.mode == "block" and not args.event_json:
            raise ValueError("block needs --event-json (the spec-impact record)")
        event = _event(args.event_json)
        level, doc = analyse(root, args.base_ref, event)
        if args.mode == "level":
            text = json.dumps(level, ensure_ascii=False, indent=2) + "\n"
        else:
            caps = {c["id"]: c.get("name", "") for c in doc["capabilities"]} if doc else None
            link = args.page_link
            if not link and doc and level["needs_question"] + level["removed"] + level["demoted"]:       # a human element changed: the link is the rendered page
                page = root / PAGE_RELPATH
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_bytes(render_page(doc, stand_line(doc, root), load_context(root)).encode("utf-8"))
                link = str(page.resolve())
            text = "\n".join(build_block(event, level, load_fr_index(root), caps, link)) + "\n"
    except (ValueError, OSError) as exc:
        print(f"intent_change_report: {exc}", file=sys.stderr)
        return 1
    (out or sys.stdout.buffer).write(text.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
