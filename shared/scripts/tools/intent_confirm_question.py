"""Print the AskUserQuestion input for confirming ``intent.md`` elements (intent pyramid U2a2, brief section 4).

    uv run shared/scripts/tools/intent_confirm_question.py all|intent|non_goals|capabilities|scenarios [--lang de|en|preview] [--de-json FILE] [--no-pick-list] [--open-only] [--call N --plan HEX]
    uv run shared/scripts/tools/intent_confirm_question.py --diff CAP-01 [--diff SCN-02 ...] \
        (--old-file OLD_INTENT.md | --old-ref GIT_REF) [--info-json info.json]

``--lang de`` (the default when the German sidecar exists, else ``en``) and ``en`` put the Stand line and the element lines in the QUESTION TEXT (a panel may not render
previews); ``de`` adds a German line above each verbatim line from ``--de-json`` (``{"CAP-03": {"name": ..., "text": ...}}``, default
``.shipwright/planning/intent.de.json`` when present); ``preview`` is the older English shape with previews: it is kept for reading and diffing only, because a preview never counts as shown, so
the recorder leaves every answer to such a question unverified (3f-bis).

stdout is exactly one dialog's input (``{"questions": [...]}``, at most four questions): the agent passes it to
AskUserQuestion unchanged. When the questions need more than one dialog, stderr says ``call 1 of 2`` and
``--call 2 --plan HEX`` prints the next (``--plan`` is required from call 2 on). ``info.json`` maps an element id to ``{"included", "excluded", "moves"}``, the
assistant-written information lines of a change question. Exit 0 ok, 1 refused (message on stderr).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.intent_parser import INTENT_RELPATH, parse_intent  # noqa: E402
from lib.intent_question import (GROUPS, OLD_NOTE_FILE, info_notes, PREVIEW_MAX_CHARS, diff_questions, group_questions, mark_oversize,  # noqa: E402
                                 open_only, split_calls)
from lib.intent_recompute import has_free_notes, notes_problem  # noqa: E402
from lib.intent_question_visible import VISIBLE_MAX_CHARS, shown_length  # noqa: E402
from lib.intent_visible_check import visible_problem  # noqa: E402
from lib.intent_stand import stand_line  # noqa: E402


def _git(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *argv], capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)


def _old_from_ref(root: Path, ref: str) -> dict | None:
    """The intent.md of ``ref``; ``None`` only when the ref is real and the file did not exist there (every element is new)."""
    if ref.startswith("-") or _git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").returncode != 0:
        raise ValueError(f"--old-ref {ref!r} is not a commit of this repository")
    listed = _git(root, "ls-tree", "--name-only", ref, "--", INTENT_RELPATH)
    if listed.returncode != 0:
        raise ValueError(f"git could not list {ref!r}")
    if not listed.stdout.strip():
        return None                      # a real commit without the file: every element is new
    done = _git(root, "show", f"{ref}:{INTENT_RELPATH}")
    if done.returncode != 0:
        raise ValueError(f"git could not read {INTENT_RELPATH} at {ref!r}")
    return parse_intent(done.stdout)


def _read_info(path: str) -> dict:
    info = json.loads(Path(path).read_text(encoding="utf-8"))
    ok = isinstance(info, dict) and all(isinstance(v, dict) and set(v) <= {"included", "excluded", "moves"} and all(isinstance(t, str) for t in v.values()) for v in info.values())
    if not ok:
        raise ValueError("--info-json must map an element id to an object of strings (only included, excluded, moves)")
    return info


DE_RELPATH = ".shipwright/planning/intent.de.json"


def plan_id(calls: list[dict]) -> str:
    """Six hex characters over every question of every call: the same file gives the same plan."""
    return hashlib.sha256(json.dumps(calls, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:6]


def _lang(root: Path, args: argparse.Namespace) -> tuple[str | None, dict | None]:
    """(lang for the builders, German sidecar): ``preview`` is the older shape (lang None)."""
    if args.lang == "preview":
        return None, None
    path = Path(args.de_json) if args.de_json else root / DE_RELPATH
    lang = args.lang or ("de" if path.is_file() else "en")      # no sidecar and no explicit choice: English, as callers before U2b got
    if lang == "de" and not path.is_file():
        raise ValueError(f"--lang de needs the German texts: {path} does not exist (--de-json FILE)")
    de = json.loads(path.read_text(encoding="utf-8")) if lang == "de" else None
    if lang == "de" and not isinstance(de, dict):
        raise ValueError(f"{path} must hold one JSON object (id -> {{name, text}})")
    return lang, de


def build_calls(root: Path, args: argparse.Namespace) -> list[dict]:
    path = root / INTENT_RELPATH
    if not path.is_file():
        raise ValueError(f"no intent declared: {INTENT_RELPATH} does not exist")
    doc = parse_intent(path.read_text(encoding="utf-8"))
    stand = stand_line(doc, root)
    if args.diff and args.group:
        raise ValueError("use a group or --diff, not both")
    if args.diff:
        old_note = None
        if args.old_file:
            old = parse_intent(Path(args.old_file).read_text(encoding="utf-8"))
            old_note = OLD_NOTE_FILE
        elif args.old_ref:
            old = _old_from_ref(root, args.old_ref)
        else:
            raise ValueError("--diff needs --old-file or --old-ref (the text before the change)")
        info = _read_info(args.info_json) if args.info_json else None
        for eid in dict.fromkeys(args.diff):      # refuse up front a note the recorder would refuse: it could never be verified
            if (why := notes_problem(info_notes((info or {}).get(eid) or {}) + ([old_note] if old_note else []))):
                raise ValueError(f"--info-json for {eid}: {why}")
        return split_calls(diff_questions(old, doc, stand, args.diff, info, old_note, *_lang(root, args)), alone=has_free_notes)
    if not args.group:
        raise ValueError("name a group (all, " + ", ".join(GROUPS) + ") or use --diff ID")
    view = open_only(doc) if args.open_only else doc      # the Stand line above stays the digest of the whole file
    groups = [g for g in GROUPS if view[GROUPS[g]]] if args.group == "all" else [args.group]
    if args.open_only and not any(view[GROUPS[g]] for g in GROUPS):
        raise ValueError("nothing is open: every element is already confirmed")
    lang, de = _lang(root, args)
    return split_calls([q for g in groups for q in group_questions(view, stand, g, False if args.no_pick_list else None, lang, de)])


def main(argv: list[str] | None = None, out=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("group", nargs="?", choices=["all", *GROUPS])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--plan", help="the plan id printed with call 1; refuses a later call when the file changed in between")
    ap.add_argument("--allow-oversize", action="store_true", help="only for --lang preview: send a preview over the limit anyway (it may be cut on screen); for de/en an oversize question is always refused")
    ap.add_argument("--no-pick-list", action="store_true", help="ask the non-goals as Accept / Reject instead of a pick-list")
    ap.add_argument("--open-only", action="store_true", help="ask only the elements still marked assumption (a group with none is skipped)")
    ap.add_argument("--diff", action="append", metavar="ID")
    ap.add_argument("--old-file")
    ap.add_argument("--old-ref")
    ap.add_argument("--info-json")
    ap.add_argument("--call", type=int, default=1)
    ap.add_argument("--lang", choices=["de", "en", "preview"], default=None)
    ap.add_argument("--de-json", help="the German reading lines (default .shipwright/planning/intent.de.json)")
    args = ap.parse_args(argv)
    try:
        calls = build_calls(Path(args.project_root), args)
        if not calls:
            raise ValueError("the file has no elements to confirm")
        if args.call > 1 and not args.plan:
            raise ValueError("--plan HEX (printed with call 1) is required from call 2 on")
        if not 1 <= args.call <= len(calls):
            raise ValueError(f"there are {len(calls)} call(s); --call {args.call} does not exist")
        plan = plan_id(calls)
        if args.plan and args.plan != plan:
            raise ValueError(f"intent.md changed since call 1 (plan {args.plan} is now {plan}): start again from call 1")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"intent_confirm_question: {exc}", file=sys.stderr)
        return 1
    limit = PREVIEW_MAX_CHARS if args.lang == "preview" else VISIBLE_MAX_CHARS
    for q in calls[args.call - 1]["questions"]:
        if (bad := visible_problem(q["question"])) is not None:       # the recorder would never verify this text: do not ask it
            print(f"intent_confirm_question: refused ({q['header']}): {bad}", file=sys.stderr)
            return 1
        if shown_length(q) > limit:
            if not args.allow_oversize:
                print(f"intent_confirm_question: a question is over the {limit} character limit ({q['header']}): one element or one change is too long to split. The panel may cut it, so a record would say verified for text not fully seen. A human must opt in to send it: tell the person to read the page first", file=sys.stderr)
                return 1
            print(f"intent_confirm_question: warning, a question is over the limit ({q['header']}): one element or one change is too long to split; it is sent uncut, tell the person to read the page first", file=sys.stderr)
    print(f"plan {plan}; call {args.call} of {len(calls)} (shown-text limit {limit} chars, a named conservative constant)", file=sys.stderr)
    call = {"questions": [mark_oversize(q) if shown_length(q) > limit else q for q in calls[args.call - 1]["questions"]]}
    text = json.dumps(call, ensure_ascii=False, indent=2) + "\n"
    (out or sys.stdout.buffer).write(text.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
