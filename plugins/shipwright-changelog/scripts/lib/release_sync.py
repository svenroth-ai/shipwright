"""``release.py sync``: Steps 5.3 to 5.5 in one call (unit P4).

The event fold (never blocks, always exit 0), then the published-package manifests (Step 5.4), then the compliance evidence
documents (Step 5.5). Each is the tool the prose ran, with the same flags. Manifests and evidence stop the release when their
status is not ``ok`` (the prose said "anything else - stop, do not tag"); the pathspecs they return are kept in the run state,
so ``commit-and-tag`` reads them there and the model never copies them (the same fact decided once, A6).

Stop 3 (FINDINGS D23): the compliance run of Step 5.5 records a ``grade_snapshot`` event (an untracked drop file under the
``drops`` layout, a change to a tracked ``shipwright_events.jsonl`` under ``legacy``). The event files it wrote are found by
comparing their bytes before and after the call and are kept as ``events_pathspec``, so Step 6 commits them with the release
instead of leaving them for the release audit to refuse. The window is the call itself: any event file written while it runs
(a concurrent hook's drop included) is the release's; under ``drops`` one written before or after it is not, and Step 6 names
it as unrelated. Under ``legacy`` the unit is the whole log, so lines appended to it around the call go with the release.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from . import release_event, release_paths, release_runstate
from .release_runner import Recorder, uv_script

MANIFEST_RESULT = ".shipwright/runtime/manifest_sync_result.json"
AUDIT_REPORT = ".shipwright/compliance/audit-report.md"  # the detective audit's own file: a release leaves it as it found it


def event_files(root: Path) -> dict[str, str]:
    """Every event file by content hash (the legacy log and each drop file), relative posix paths."""
    log, drops = release_event.record_paths()  # the two event homes, named once
    found = [root / log, *sorted((root / drops).glob("*.jsonl"))]
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in found if p.is_file()}


def written_events(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """The event files that are new or changed: what the call in between wrote (D23)."""
    return sorted(path for path, digest in after.items() if before.get(path) != digest)


def _put_back(path: Path, found: bytes | None) -> None:
    """``path`` holds ``found`` again (``None``: it was absent, and a file the call created stays: the call made it, not a stamp)."""
    if found is None:
        return
    try:
        if not path.is_file() or path.read_bytes() != found:
            path.write_bytes(found)
    except OSError:
        pass  # best effort: a file that cannot be put back is named by Step 6's unrelated-changes stop, as before


def _json(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _release_paths(root: Path, version: str, manifests: list[str]) -> list[str]:
    """What the release commit will carry as far as Step 5.5 can know it: the audit before the commit refuses a dirty path outside
    these. The evidence documents and the audit record are added by the tool itself; the event homes are named here, because the evidence run writes an event into them; the audit's own report is
    stamped by the evidence run and put back below."""
    from .release_commit import commit_pathspec  # noqa: PLC0415 - release_commit imports this module
    stored = release_runstate.stored(root, version) or {}
    state = {"manifest_pathspec": manifests, "consumed_drops": stored.get("consumed_drops", []),
             "routing_paths": stored.get("routing_paths", [])}
    return [*commit_pathspec(root, state)[2], AUDIT_REPORT, *release_event.record_paths()]


def _contents(root: Path, paths: list[str]) -> dict[str, bytes | None]:
    return {p: (root / p).read_bytes() if (root / p).is_file() else None for p in paths}


def _restore_manifests(rec: Recorder, staged: dict[str, bytes | None]) -> tuple[bool, list[str]]:
    """The manifests as they were before this call (its preflight required them clean), so that ``sync`` can be run again.
    A file that no longer holds what the manifest sync left was edited meanwhile: it is left alone and named."""
    now = _contents(rec.cwd, list(staged))
    edited = sorted(p for p in staged if now[p] != staged[p])
    ours = [p for p in staged if p not in edited]
    done = not ours or rec.run("restore-manifests", ["git", "restore", "--source=HEAD", "--staged", "--worktree", "--", *ours]).exit == 0
    return done and not edited, edited


def sync(rec: Recorder, plugin_root: Path, *, version: str, allow_shrink: tuple[str, ...] = ()) -> tuple[int, dict[str, Any]]:
    shared, root = release_paths.shared_root(plugin_root), rec.cwd
    tools = shared / "scripts/tools"
    fold = rec.run("fold-events", uv_script(tools / "fold_events_for_release.py", "--project-root", str(root)))
    out: dict[str, Any] = {"version": version, "fold": {"status": _json(fold.stdout).get("status", "failed"), "exit": fold.exit}}
    manifests = rec.run("sync", uv_script(tools / "sync_release_manifests.py", "--project-root", ".", "--version", version, "--stage",
                                          "--result-file", MANIFEST_RESULT))
    info = _json(manifests.stdout)
    out["manifests"] = {"status": info.get("status", "failed"), "version": info.get("version"), "pathspec": info.get("manifest_pathspec", [])}
    if manifests.exit != 0 or info.get("status") != "ok":
        return manifests.exit or 1, {**out, "status": "failed", "reason": "manifest_sync_failed", "commands": rec.as_json()}
    staged = _contents(root, out["manifests"]["pathspec"])
    events_before = event_files(root)
    mine = _release_paths(root, version, out["manifests"]["pathspec"])
    audit_path = root / AUDIT_REPORT
    audit_before = audit_path.read_bytes() if audit_path.is_file() else None  # U11: the audit's own report, which the evidence run stamps
    try:
        evidence = rec.run("evidence", uv_script(tools / "refresh_compliance_docs.py", "--project-root", str(root), "--stage",
                                                 "--release", f"v{version}", *[a for p in mine for a in ("--release-path", p)],
                                                 *[a for d in allow_shrink for a in ("--allow-shrink-only", d)]))
    finally:
        _put_back(audit_path, audit_before)  # whatever the call did, the audit's file is as it was
    written = written_events(events_before, event_files(root))
    info = _json(evidence.stdout)
    out["evidence"] = {"status": info.get("status", "failed"), "pathspec": info.get("evidence_pathspec", [])}
    if info.get("violations"):  # content_floor: which documents and why, so the operator can be asked about exactly these
        out["evidence"]["violations"] = info["violations"]
    if info.get("allow_shrink"):
        out["evidence"]["waived"] = info["allow_shrink"].get("waived", [])
        out["evidence"]["waived_reasons"] = info["allow_shrink"].get("reasons", {})  # the sizes, to compare with what was approved
    if info.get("dashboard_problem"):  # the release goes on with the committed dashboard: say so
        out["evidence"]["dashboard_problem"] = info["dashboard_problem"]
    kept = (release_runstate.stored(root, version) or {}).get("events_pathspec", [])  # a second sync keeps what the first one wrote
    out["events"] = {"pathspec": sorted({*kept, *written})}
    if evidence.exit != 0 or info.get("status") != "ok":
        if written:  # the refresh never takes an event back: the next sync has to know this one is the release's
            release_runstate.patch(root, version, events_pathspec=out["events"]["pathspec"])
        out["manifests"]["restored"], edited = _restore_manifests(rec, staged)
        if edited:
            out["manifests"]["edited_meanwhile"] = edited
        return evidence.exit or 1, {**out, "status": "failed", "reason": "evidence_refresh_failed", "commands": rec.as_json()}
    release_runstate.patch(root, version, manifest_pathspec=out["manifests"]["pathspec"], evidence_pathspec=out["evidence"]["pathspec"],
                           events_pathspec=out["events"]["pathspec"])
    return 0, {**out, "status": "ok", "commands": rec.as_json()}
