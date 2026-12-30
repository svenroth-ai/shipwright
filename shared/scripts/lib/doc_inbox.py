"""Doc inbox routing: waiting notes are answered one by one, never copied in wholesale (agent-docs B1).

The inbox is ``decision-drops/bullets/*.md`` (``lib.doc_bullets``). At release, :func:`route`
(called by ``aggregate_decisions``) gives every waiting note a record of its own with a proposal,
``decision-drops/routing/<note name>.json`` (one file per note, so two branches never edit the same
file), and applies ONLY answered records (answered by the operator, or at a release by the reviewers of
``lib.note_panel``, agent-docs B1b):

* ``rule``          one line under ``## Rules`` of conventions.md / architecture.md;
* ``check``         the same line marked ``(pending check: card X)`` plus a backlog card;
* ``constitution``  the same line marked ``(pending constitution change: card X)`` plus a card (a
                    release never edits a constitution file);
* ``delete``        the note is removed.

Routing itself never fills ``answer``, and no note is lost. Nothing here raises into the release: what cannot be applied stays in the inbox, with
a warning. An answer is bound to the note text it was given for, and its record is not overwritten
by a release when the note changed. A record is kept after applying only
while an ADR drop of the same run is still unaggregated (so the run still reads as documented). What was
applied stays traceable in ``routing/decided.jsonl`` (``lib.doc_inbox_ledger``).
"""

from __future__ import annotations

import json
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path

from .atomic_write import durable_atomic_write
from .doc_bullets import Bullet, TARGETS, bullets_dir, has_control, pending, record_run, routing_dir, visible
from .doc_inbox_ledger import record_applied
from .doc_inbox_text import RULES_HEADING, InboxError, add_rule_line, check_rule_text, check_section, propose, rule_text, undated
from .file_lock import file_lock
from .git_blob import GitReadError, blob_at

ANSWERS = ("rule", "check", "delete", "constitution")
TRIAGE_REL = ".shipwright/triage.jsonl"
_MARK = {"check": "pending check", "constitution": "pending constitution change"}
__all__ = ["ANSWERS", "RULES_HEADING", "InboxError", "add_note", "answer_note", "record_of", "record_path", "route"]


def record_path(project_root: Path | str, bullet_name: str) -> Path:
    return routing_dir(project_root) / f"{bullet_name.removesuffix('.md')}.json"


def _read(path: Path) -> dict | None:
    """The record, ``None`` when there is none. A damaged one raises :class:`InboxError` (never rewritten)."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as exc:
        raise InboxError(f"routing/{path.name} is unreadable ({exc}); it was not rewritten") from exc
    return data


def _write(path: Path, record: dict) -> None:
    # ``run_key`` (written up to 0.39.0) trips gitleaks' generic-api-key rule (#1363).
    record = {("run_id" if name == "run_key" else name): value for name, value in record.items()}
    path.parent.mkdir(parents=True, exist_ok=True)
    durable_atomic_write(path, (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


read_record, write_record = _read, _write  # used by lib.note_panel


def record_of(project_root: Path | str, bullet: Bullet, warnings: list[str] | None = None) -> tuple[dict, bool]:
    """``(record, may_store)`` of a waiting note: the stored one, or a fresh proposal when there is none
    or the note changed since. An answered record of other text is neither applied nor overwritten."""
    stored = _read(record_path(project_root, bullet.path.name))
    if stored is not None and stored.get("text") == bullet.text:
        return stored, "run_key" in stored  # an old field name is rewritten once
    held = bool(stored and stored.get("answer"))
    if held and warnings is not None:
        warnings.append(f"bullets/{bullet.path.name}: the note changed after it was answered "
                        f"{stored['answer']!r}; the answer stays on file and is not applied, answer it again")
    proposal, why = propose(Path(project_root), bullet)
    return {"file": bullet.path.name, "target": bullet.target, "run_id": bullet.key, "text": bullet.text,
            "proposal": proposal, "why": why, "answer": "", "rule_text": "", "section": ""}, not held


def _only_own_cards(root: Path, warnings: list[str]) -> bool:
    """True when the tracked backlog file differs from HEAD only by appended doc-inbox cards: the release
    then commits it. Read from git on every run, so a release re-run after a crash still ships its card;
    somebody else's uncommitted change is never swept in. Unreadable HEAD: not committed, with a warning."""
    if not (root / TRIAGE_REL).is_file():
        return False
    try:
        head = blob_at(root, "HEAD", TRIAGE_REL)
        if head is None and subprocess.run(["git", "-C", str(root), "check-ignore", "-q", TRIAGE_REL],
                                           capture_output=True, timeout=30).returncode == 0:
            return False  # an ignored file cannot be part of a commit
        old = (head or "").splitlines()
        now = (root / TRIAGE_REL).read_text(encoding="utf-8").splitlines()
        added = [json.loads(line) for line in now[len(old):] if line.strip()]
        cards = [a for a in added if a.get("source") == "doc-inbox"]
        return bool(cards) and now[: len(old)] == old and all(a in cards or a.get("schema") == "triage" for a in added)
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError, GitReadError) as exc:
        warnings.append(f"{TRIAGE_REL} could not be compared with HEAD, so it is not part of the release commit: {exc}")
        return False


def _card(root: Path, bullet: Bullet, answer: str, text: str) -> str:
    """The id of this note's one backlog card (found again on a re-run)."""
    from triage import append_triage_item_idempotent, read_all_items, should_route_to_outbox

    key = f"doc-inbox:{bullet.path.name}"
    what = "Write a code check for a rule" if answer == "check" else "Move a rule into the constitution"
    new_id = append_triage_item_idempotent(
        root, source="doc-inbox", severity="low", kind="improvement", title=f"{what}: {text[:80]}",
        detail=f"Rule from the doc inbox ({bullet.path.name}): {text}\n\nWhen done, remove the "
               f"'({_MARK[answer]}: card ...)' mark from the rule line.",
        dedup_key=key, match_commit=False, window_seconds=None, to_outbox=should_route_to_outbox(root))
    if new_id:
        return new_id
    same = [i for i in read_all_items(root) if i.get("dedupKey") == key]
    # A card closed as fixed does not suppress, so one key can hold several: the newest is the one in force.
    found = same[-1] if same else None
    if found is None:
        raise InboxError("the backlog card could not be written or found")
    return str(found["id"])


def _apply(root: Path, bullet: Bullet, record: dict, warnings: list[str]) -> dict:
    """Doc, then the ledger and the record, then the note file: a re-run after a crash finds the line and finishes."""
    answer = record["answer"]
    entry: dict = {"file": bullet.path.name, "answer": answer}
    if answer != "delete":
        text = check_rule_text(undated(str(record.get("rule_text") or "").strip() or rule_text(bullet)))
        if not text:
            raise InboxError("the note holds nothing but a date")
        heading = check_section(str(record.get("section") or ""))
        filename = TARGETS[bullet.target][0]
        line = f"- {text}"
        doc = root / ".shipwright" / "agent_docs" / filename
        old = doc.read_bytes().decode("utf-8") if doc.exists() else f"# {filename[:-3].title()}\n"  # bytes: keep CRLF
        if answer in _MARK:  # only now: no card for a rule that has nowhere to go
            entry["card"] = _card(root, bullet, answer, text)
            line += f" ({_MARK[answer]}: card {entry['card']})"
        new = add_rule_line(old, heading, line)
        if new != old or not doc.exists():
            durable_atomic_write(doc, new.encode("utf-8"))
        entry["doc"] = filename
    try:
        record_applied(root, bullet, record)  # before the note goes: no deletion without its trace
        _write(record_path(root, bullet.path.name), {**record, "applied": True})
    except OSError as exc:
        if answer == "delete":
            raise  # nothing happened yet
        warnings.append(f"bullets/{bullet.path.name}: applied, record not updated; the next release finishes it: {exc}")
        return entry  # the note stays, so that release finds the line and only completes the rest
    bullet.path.unlink()
    return entry


def _open_runs(root: Path) -> set[str]:
    """Run ids that still have an unaggregated ADR drop."""
    runs = set()
    for path in (root / ".shipwright" / "agent_docs" / "decision-drops").glob("*.json"):
        try:
            runs.add(str(json.loads(path.read_text(encoding="utf-8")).get("run_id", "")))
        except (OSError, ValueError, AttributeError):
            continue
    return runs


def _sweep(root: Path, waiting: set[str], result: dict) -> None:
    """Remove records whose note is gone (unless the run's ADR drop is still open) and crash leftovers."""
    folder = routing_dir(root)
    runs = _open_runs(root)
    for tmp in folder.glob("*.tmp"):  # the release stages this folder
        tmp.unlink(missing_ok=True)
    for path in folder.glob("*.json"):
        if f"{path.stem}.md" in waiting:
            continue
        try:
            record = _read(path) or {}
        except InboxError as exc:
            result["warnings"].append(str(exc))
            continue
        if record.get("applied") and record_run(record) in runs:
            continue
        if record.get("answer") and not record.get("applied"):
            result["warnings"].append(f"{path.stem}.md: answered {record['answer']!r} but the note is gone; nothing applied")
        path.unlink(missing_ok=True)


def _locked(project_root: Path | str):
    """One lock for releases and the answer CLI. Under ``.shipwright/locks/``, which every project
    ignores: a lock file beside a doc would be an unrelated change that stops the release."""
    return file_lock(str(Path(project_root) / ".shipwright" / "locks" / "doc-inbox.lock"), timeout_seconds=10.0)


locked = _locked  # used by lib.note_panel


def _route_one(root: Path, bullet: Bullet, result: dict, dry_run: bool) -> None:
    name = bullet.path.name
    try:
        record, may_store = record_of(root, bullet, result["warnings"])
        answer = record.get("answer")
        if answer and answer not in ANSWERS:
            result["warnings"].append(f"bullets/{name}: unknown answer {answer!r}; use one of {', '.join(ANSWERS)}")
        if answer in ANSWERS:
            if dry_run:
                result["applied"].append({"file": name, "answer": answer})
                return
            result["applied"].append(_apply(root, bullet, record, result["warnings"]))
            return
        if may_store and not dry_run:
            _write(record_path(root, name), record)
    except Exception as exc:  # noqa: BLE001 - a note that cannot be applied stays; a release never stops for it
        result["warnings"].append(f"bullets/{name}: not applied, still waiting: {exc}")
    result["pending"].append(name)


def route(project_root: Path | str, *, dry_run: bool = False) -> dict:
    """Propose for every waiting note, apply the answered ones, keep the rest. Never raises.

    ``dry_run`` writes nothing. ``commit_paths`` names files outside the inbox and the two docs
    that the release must commit.
    """
    root = Path(project_root)
    result: dict = {"applied": [], "pending": [], "warnings": [], "commit_paths": [], "dry_run": dry_run}
    try:
        bullets, skipped = pending(root)
        if not bullets and not skipped and not routing_dir(root).is_dir():
            return result  # no inbox: nothing is created, not even the lock
        result["warnings"] += [f"bullets/{n}: ignored, not a parseable bullet file (BOM or control characters, wrapped or misnamed?)"
                               for n in skipped]
        with nullcontext() if dry_run else _locked(root):
            for bullet in pending(root)[0]:
                _route_one(root, bullet, result, dry_run)
            if not dry_run:
                # every note file still there, parseable or not: its answer must survive
                _sweep(root, {p.name for p in bullets_dir(root).glob("*.md")}, result)
                if _only_own_cards(root, result["warnings"]):
                    result["commit_paths"].append(TRIAGE_REL)
    except Exception as exc:  # noqa: BLE001
        result["warnings"].append(f"doc inbox routing failed, every note not listed as applied is still waiting: {exc}")
    result["warnings"] = [visible(w) for w in result["warnings"]]
    return result


def answer_note(project_root: Path | str, selector: str, answer: str, *, text: str = "", section: str = "") -> dict:
    """Record one answer (the CLI). ``selector`` is a note's file name or a unique part of it."""
    root = Path(project_root)
    if answer not in ANSWERS:
        raise InboxError(f"unknown answer {answer!r}; use one of {', '.join(ANSWERS)}")
    bullets, _ = pending(root)
    hits = [b for b in bullets if b.path.name == selector] or [b for b in bullets if selector in b.path.name]
    if len(hits) != 1:
        raise InboxError(f"{selector!r} matches {len(hits)} waiting notes; give one file name (see --list)")
    if text.strip():
        check_rule_text(text)
    if section.strip():
        check_section(section)
    with _locked(root):
        earlier = (_read(record_path(root, hits[0].path.name)) or {}).get("answer")
        record, _store = record_of(root, hits[0])
        record.update(answer=answer, rule_text=text.strip(), section=section.strip(), answered_by="operator")
        _write(record_path(root, hits[0].path.name), record)
    return {**record, "replaced": earlier or ""}


def add_note(project_root: Path | str, impact: str, anchor: str, summary: str, entry_date: str | None = None) -> str | None:
    """Put a decision's structure or convention note into the inbox; ``None`` when there is nothing to
    note. Used where a release or a phase used to append to the doc. Never raises."""
    target = {"component": "architecture", "data-flow": "architecture", "convention": "conventions"}.get(impact)
    if target is None or not (Path(project_root) / ".shipwright" / "agent_docs" / TARGETS[target][0]).exists():
        return None
    summary = "".join(c for c in summary if c.isspace() or not has_control(c))  # a note is never lost to one
    writer = Path(__file__).resolve().parents[1] / "tools" / "write_doc_bullet.py"
    argv = [sys.executable, str(writer), "--project-root", str(project_root), "--target", target,
            "--run-id", anchor, "--impact", impact, "--summary", " ".join(summary.split())[:300],
            "--pointer", f"decision_log ({anchor})", *(["--date", entry_date] if entry_date else [])]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", timeout=60)
        if done.returncode == 0:
            return done.stdout.strip()
        problem = done.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        problem = str(exc)
    print(f"WARNING: {anchor} IS recorded, do not record it again; only its {impact} note was not added "
          f"to the doc inbox ({problem})", file=sys.stderr)
    return None
