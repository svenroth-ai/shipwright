"""``release.py aggregate``: Step 4 in one call (second pass A4).

The flag rules of the prose live here and nowhere else: the preview (``dry_run``) passes ``--dry-run`` and never
``--fail-if-empty`` (it would turn "nothing pending" into a failure); the real run always passes ``--fail-if-empty`` (an
empty first release is refused, not tagged). The release date is the one ``prepare`` stored (A6; an explicit
``release_date`` overrides it), so a re-run after an interruption renders the same heading. A real run then numbers the
ADR drops (``aggregate_decisions.py``, which then routes the doc inbox: only answered notes change a doc,
the rest wait and are named in ``notices``). When notes wait, ``judge_doc_notes.py`` runs first, on a real run only:
independent reviewers answer what they agree on (agent-docs B1b). Nothing about the inbox stops a release; bullets from a cherry-pick (``fallback_entries``) are written first, as drop
files (F9: a legacy ``[Unreleased]`` bullet missed the release it was written for), and only on a real run (a preview
writes nothing, AC10). Hand-written entries under ``## [Unreleased]`` move into the release (Q5,
``--move-unreleased``, passed only while this version's section is not yet written); the preview marks them
``(hand-written)`` in ``section_preview``. A re-run after an interruption converges when the first run moved no
hand-written entry (after a finished release it always does). When it moved some and was interrupted before the
drops were consumed, the re-run refuses by design (the section on record says more than the drops; FINDINGS D92, D102)
and the operator reconciles by hand. The exit code is the aggregator's own: a refused re-run (AC08) is exit 1 with its
stderr naming the disagreement, and stays an operator action, never a retry.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Sequence

from . import release_paths, release_runstate, release_upgrade_notes
from .release_runner import Recorder, uv_script

PANEL_TIMEOUT = 400  # above the reviewers' own 330 s budget (uv startup included), well inside one 600 s shell call
FALLBACK_RUN_ID = "release-fallback"  # fixed, so a cherry-picked bullet sorts after the iterate drops of its category on every run


def _json(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _kept_drops(stdout: str) -> dict[str, Any]:
    """The decisions ``aggregate_decisions.py`` left on disk (its ``KEPT-DROPS:`` line); no key when none were kept."""
    for line in stdout.splitlines():
        if line.startswith("KEPT-DROPS: "):
            return {"kept_drops": json.loads(line.removeprefix("KEPT-DROPS: "))}
    return {}


def _judge(rec: Recorder, shared: Path, root: Path, *, preview: bool = False) -> dict[str, Any] | None:
    """Ask the reviewers about the waiting notes (a preview only asks whether they are switched on). ``None`` when no
    note waits; never fails the release."""
    if not any((root / ".shipwright/agent_docs/decision-drops/bullets").glob("*.md")):
        return None
    done = rec.run("note-panel-status" if preview else "note-panel",
                   uv_script(shared / "scripts/tools/judge_doc_notes.py", "--project-root", str(root),
                             "--status" if preview else "--json"), timeout=PANEL_TIMEOUT)
    info = _json(done.stdout.strip().splitlines()[-1] if done.stdout.strip() else "")
    return info if done.exit == 0 and "enabled" in info else {"failed": done.exit}


def _names(files: list) -> str:
    """Note file names for a notice (a name is the target and run, never note text)."""
    return ", ".join(re.sub(r"[^A-Za-z0-9._-]", "?", str(f)) for f in files) or "none"


def _panel_notices(panel: dict[str, Any] | None, cli: str, applied: list) -> list[str]:
    """What the reviewers did, by count and file name: note text never goes into a release's output."""
    if panel is None or panel.get("enabled") is False:
        return []
    if "failed" in panel:
        return [f"doc notes: the reviewers did not run (exit {panel['failed']}); the notes wait for the next release"]
    out = []
    done = {a.get("file") for a in applied if isinstance(a, dict)}  # report what routing did, not what was answered
    decided = [*(panel.get("ruled") or []), *(panel.get("removed") or [])]
    ruled = [f for f in panel.get("ruled") or [] if f in done]
    removed = [f for f in panel.get("removed") or [] if f in done]
    if len(ruled) + len(removed) < len(decided):
        out.append(f"{len(decided) - len(ruled) - len(removed)} doc note(s) the reviewers agreed on were not applied and still wait")
    if ruled or removed:
        out.append(f"doc notes: the reviewers ({', '.join(panel.get('voices') or [])}) agreed on {len(ruled)} new rule(s) "
                   f"[{_names(ruled)}] and {len(removed)} removal(s) [{_names(removed)}]; check this release's changes to "
                   "conventions.md / architecture.md. Each is recorded in .shipwright/agent_docs/decision-drops/routing/decided.jsonl")
    if panel.get("operator"):
        out.append(f"{len(panel['operator'])} doc note(s) need your decision; the release does not wait for them. "
                   f"See them: uv run \"{cli}\" --project-root . --list --needs-me")
    if panel.get("undecided"):
        why = "; ".join((panel.get("problems") or [])[:3])
        out.append(f"{len(panel['undecided'])} doc note(s) were not decided and are judged again at the next release: {why}")
    return out


def _routing(stdout: str, shared: Path, panel: dict[str, Any] | None = None, *, preview: bool = False) -> dict[str, Any]:
    """The doc inbox part of ``aggregate_decisions.py``'s output (its ``ROUTING:`` line); no key when the inbox is empty."""
    for line in stdout.splitlines():
        if line.startswith("ROUTING: "):
            try:
                info = json.loads(line.removeprefix("ROUTING: "))
                out: dict[str, Any] = {"inbox": {"applied": info["applied"], "pending": len(info["pending"]),
                                                 "commit_paths": info["commit_paths"]}}
            except (ValueError, KeyError, TypeError):  # nothing about the inbox stops a release
                return {"notices": ["the doc inbox summary of this release could not be read; see route_bullets.py --list"]}
            notices = [f"doc inbox: {warning}" for warning in info.get("warnings") or []]
            cli = (shared / "scripts/tools/route_bullets.py").as_posix()
            judged = [] if preview else _panel_notices(panel, cli, info["applied"])
            notices += judged
            if info["pending"] and not judged:
                judged_later = "the real run asks reviewers about them; " if preview and (panel or {}).get("enabled") else ""
                notices.append(f"{len(info['pending'])} note(s) wait in the doc inbox; {judged_later}the release does not wait for them. "
                               f"See them: uv run \"{cli}\" --project-root . --list")
            if notices:
                out["notices"] = notices
            return out
    return {}


def aggregate(rec: Recorder, plugin_root: Path, *, version: str, dry_run: bool = False, release_date: str | None = None,
              fallback_entries: Sequence[tuple[str, str]] = (),
              clock: release_runstate.Clock = release_runstate.utc_now) -> tuple[int, dict[str, Any]]:
    shared, root = release_paths.shared_root(plugin_root), rec.cwd
    tag_exists = rec.run("tag-check", ["git", "rev-parse", "-q", "--verify", f"refs/tags/v{version}"]).exit == 0
    already = release_upgrade_notes.released(root, version)
    state = release_runstate.resolve(root, version, tag_exists=tag_exists, release_date=release_date, clock=clock,
                                     require_fresh=False, released=already)  # only `prepare` starts a release; aggregate consumes what it stored
    tools = shared / "scripts/tools"
    pending = [f"{category}: {entry}" for category, entry in fallback_entries]  # a preview names them; it writes nothing
    skip_fallbacks = dry_run or already  # a rendered section means an earlier run already took them: a re-run must not append twice (D31)
    fallbacks = [] if skip_fallbacks else [rec.run("fallback-append", uv_script(  # one drop per bullet, idempotent per run id
        tools / "write_changelog_drop.py", "--project-root", str(root), "--run-id", FALLBACK_RUN_ID,
        "--category", category, "--bullet", entry)) for category, entry in fallback_entries]
    if any(r.exit != 0 for r in fallbacks):  # a lost cherry-picked bullet must stop the release, not vanish
        return 1, {"status": "failed", "reason": "fallback_entry_failed", "dry_run": dry_run, "fallback_entries": [r.exit for r in fallbacks],
                   "commands": rec.as_json()}
    pending_notes = state.get("upgrade_pending") or []
    if pending_notes and not dry_run and not already:  # prepare held them back while a question was open (D-P3 review 1)
        drops = release_upgrade_notes.write_pending(rec, shared, pending_notes)
        if "failed" in drops:
            return 1, {"status": "failed", "reason": "upgrade_note_drop_failed", "dry_run": dry_run, "commands": rec.as_json()}
        state["upgrade_pending"] = []
    flags = ["--dry-run"] if dry_run else ["--fail-if-empty"]
    done = rec.run("aggregate-dry" if dry_run else "aggregate", uv_script(
        tools / "aggregate_changelog.py", "--project-root", str(root), "--version", version,
        "--release-date", state["release_date"], *([] if already else ["--move-unreleased"]), *flags))  # a finished section never takes newer hand-written entries (fix round 1)
    info = _json(done.stdout)
    out: dict[str, Any] = {
        "status": "ok" if done.exit == 0 else "failed", "version": info.get("version"), "dry_run": dry_run,
        "section_action": info.get("section_action"), "changelog_updated": info.get("changelog_updated"),
        "legacy_unreleased_bullets": info.get("legacy_unreleased_bullets"),
        "legacy_unreleased_bullet_texts": info.get("legacy_unreleased_bullet_texts") or [],
        "section_written": info.get("section_written", ""),
        "hand_written": info.get("hand_written_entries") or [],
        **({"section_preview": info.get("section_preview", "")} if dry_run else {}),
        "release": {"date": state["release_date"], "run_id": state["run_id"], "state_file": str(release_runstate.state_path(root))},
        "fallback_entries": [r.exit for r in fallbacks],
        "fallback_pending": pending if dry_run else [], "upgrade_notes_pending": [p["note"] for p in pending_notes] if dry_run else [], "fallback_skipped": "release_written" if already and pending and not dry_run else None}
    if done.exit != 0:
        out["reason"] = "aggregator_refused"  # reconcile by hand: references/rerunning-a-release.md, never a retry
    elif not dry_run:
        consumed = [p.replace("\\", "/") for p in info.get("processed_files") or []]  # D22: Step 6 commits the deletion of a tracked one
        state["consumed_drops"] = sorted({*(state.get("consumed_drops") or []), *consumed})  # a converging re-run consumes nothing new
        release_runstate.save(root, state)
        panel = _judge(rec, shared, root)
        decisions = rec.run("decisions", uv_script(tools / "aggregate_decisions.py", "--project-root", str(root)))
        out["decisions"] = {"exit": decisions.exit, **_kept_drops(decisions.stdout)}
        out.update(_routing(decisions.stdout, shared, panel))
        written = (out.get("inbox") or {}).get("commit_paths") or []
        if written:  # a backlog card the routing wrote into a tracked file goes into the release commit
            state["routing_paths"] = sorted({*(state.get("routing_paths") or []), *written})
            release_runstate.save(root, state)
        if decisions.exit != 0:
            out["status"], out["reason"] = "failed", "decisions_numbering_failed"
            out["commands"] = rec.as_json()
            return decisions.exit, out
    if dry_run and done.exit == 0:  # the preview names the ADR numbers the real run will give (it writes nothing)
        preview = rec.run("decisions-dry", uv_script(
            tools / "aggregate_decisions.py", "--project-root", str(root), "--dry-run")).stdout.strip()
        out["decisions_preview"] = {"summary": preview, **_kept_drops(preview)}
        out.update(_routing(preview, shared, _judge(rec, shared, root, preview=True), preview=True))
    out["commands"] = rec.as_json()
    return done.exit, out
