"""Git tree comparisons for reviewed content, not review and delivery bookkeeping."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

if __package__:
    from .events_log import is_event_folder_path
    from .iterate_entry import (
        MIGRATION_QUARANTINE_REPORT_KEY, MIGRATION_QUARANTINED_COUNT_KEY, MIGRATION_STATE_KEY, MIGRATION_TS_KEY,
    )
    from .requirement_impact import is_requirement_spec
    from .shipwright_paths import known_rels, rel
else:  # shared/scripts/lib on sys.path in plugin compatibility readers
    from events_log import is_event_folder_path
    from iterate_entry import (
        MIGRATION_QUARANTINE_REPORT_KEY, MIGRATION_QUARANTINED_COUNT_KEY, MIGRATION_STATE_KEY, MIGRATION_TS_KEY,
    )
    from requirement_impact import is_requirement_spec
    from shipwright_paths import known_rels, rel

_RUN_CONFIG_PATHS = known_rels("run_config")
_ITERATE_PLAN = ".shipwright/planning/iterate/"
_NON_CODE_PREFIXES = (".shipwright/", "CHANGELOG-unreleased.d/")
_EXECUTABLE_SUFFIXES = (".py", ".sh", ".ps1", ".cmd", ".bat", ".js", ".mjs", ".ts")
_GATE_INPUTS = ("bloat-exception", "test-traceability.json")


class ReviewSubjectError(ValueError):
    """The reviewed content could not be compared."""


def is_review_code(path: str) -> bool:
    """The established campaign currency filter, which does not include specs."""
    if not path.startswith(_NON_CODE_PREFIXES):
        return True
    return path.endswith(_EXECUTABLE_SUFFIXES) or any(g in path for g in _GATE_INPUTS)


def _is_unit_spec(path: str) -> bool:
    if not path.startswith(_ITERATE_PLAN):
        return False
    parts = path[len(_ITERATE_PLAN):].split("/")
    return (len(parts) == 4 and parts[0] == "campaigns" and parts[2] == "sub-iterates"
            and parts[3].endswith(".md"))


def _is_subject(path: str) -> bool:
    if path == rel("events") or is_event_folder_path(path):  # F6 writes completion evidence.
        return False
    return path in _RUN_CONFIG_PATHS or is_review_code(path) or is_requirement_spec(path) or path in {
        ".shipwright/agent_docs/spec.md", ".shipwright/planning/intent.md",
    }


def _git(root: Path | str, *args: str) -> bytes:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReviewSubjectError(f"git {args[0]} could not compare the reviewed content") from exc
    if done.returncode:
        raise ReviewSubjectError(f"git {args[0]} could not compare the reviewed content")
    return done.stdout


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate configuration key")
    return result


def _registered_spec(root: Path | str, commit: str, entry_path: str, run_id: str) -> str | None:
    entry = _git(root, "--literal-pathspecs", "ls-tree", "-z", commit, "--", entry_path)
    if not entry:
        return None
    try:
        mode, _, oid = entry.split(b"\t", 1)[0].split()
        if mode not in {b"100644", b"100755"}:
            raise ValueError("iterate entry is not a regular file")
        data = json.loads(_git(root, "cat-file", "blob", oid.decode("ascii")), object_pairs_hook=_unique_object)
        if data.get("run_id") != run_id:
            raise ValueError("iterate entry names another run")
        value = data.get("spec")
        if not isinstance(value, str):
            return None
        # Match Git paths only, including older entries that kept an absolute path.
        prefix, found, relative = value.replace("\\", "/").partition(_ITERATE_PLAN)
        if not found or (prefix and not prefix.endswith("/")):
            return None
        if any(part in {"", ".", ".."} for part in relative.split("/")) or not relative.endswith(".md"):
            return None
        return _ITERATE_PLAN + relative
    except (ValueError, AttributeError, RecursionError) as exc:
        raise ReviewSubjectError("could not verify the run's committed specification path") from exc


def campaign_scope_path(run_id: str) -> str:
    return f"{_ITERATE_PLAN}{run_id}/review_scope.json"


def campaign_scope_at(root: Path | str, commit: str, run_id: str) -> str | None:
    """Read the unit's review binding from Git and verify any later registration."""
    marker = campaign_scope_path(run_id)
    if not _git(root, "--literal-pathspecs", "ls-tree", "-z", commit, "--", marker):
        return None
    bound = _registered_spec(root, commit, marker, run_id)
    if not bound or not _is_unit_spec(bound):
        raise ReviewSubjectError("invalid campaign review specification binding")
    if not _regular_spec_at(root, commit, bound):
        raise ReviewSubjectError("the bound campaign specification is missing from the reviewed commit")
    registered = _registered_spec(root, commit, f".shipwright/agent_docs/iterates/{run_id}.json", run_id)
    if registered and registered != bound:
        raise ReviewSubjectError("registered specification differs from the campaign review binding")
    return bound


def require_campaign_review_spec(root: Path | str, commit: str, run_id: str) -> str:
    """A running unit binds before review; a delegated unit can use its committed F5c spec."""
    bound = campaign_scope_at(root, commit, run_id)
    spec = bound or _registered_spec(root, commit, f".shipwright/agent_docs/iterates/{run_id}.json", run_id)
    if not spec or not _is_unit_spec(spec) or not _regular_spec_at(root, commit, spec):
        raise ReviewSubjectError("campaign review pin has no committed unit specification binding")
    return spec


def campaign_review_spec_bytes(root: Path | str, commit: str, spec: str) -> bytes:
    """Read the exact Git blob at an already validated campaign review pin."""
    oid = _regular_spec_at(root, commit, spec)
    if oid is None:
        raise ReviewSubjectError("the campaign specification is not a regular blob at the pin")
    return _git(root, "cat-file", "blob", oid)


def _regular_spec_at(root: Path | str, commit: str, spec: str) -> str | None:
    entry = _git(root, "--literal-pathspecs", "ls-tree", "-z", commit, "--", spec)
    if not entry.startswith((b"100644 blob ", b"100755 blob ")):
        return None
    return entry.split(b"\t", 1)[0].split()[2].decode("ascii")


def check_campaign_spec_input(root: Path, spec: str, *, commit: str = "HEAD") -> None:
    """The reviewer input must be the same specification as the pinned blob."""
    if not _is_unit_spec(spec):
        raise ReviewSubjectError("expected a campaign sub-iterate specification")
    if not _regular_spec_at(root, commit, spec):
        raise ReviewSubjectError("commit the unit specification before binding it")
    path = root / spec
    if path.resolve() != path or not path.is_file():
        raise ReviewSubjectError("the unit specification is missing or redirected in the worktree")
    try:
        _git(root, "--literal-pathspecs", "diff", "--no-ext-diff", "--quiet", commit, "--", spec)
    except ReviewSubjectError as exc:
        raise ReviewSubjectError("the worktree specification does not match the reviewed commit") from exc


def _only_history_migration(root: Path | str, old_id: str, new_id: str) -> bool:
    """F5c's legacy history migration is bookkeeping, not a new reviewed subject."""
    blobs = [_git(root, "cat-file", "blob", oid) for oid in (old_id, new_id)]
    try:
        old, new = (json.loads(blob.decode("utf-8"), object_pairs_hook=_unique_object) for blob in blobs)
        if not isinstance(old, dict) or not isinstance(new, dict):
            return False
        count = new.get(MIGRATION_QUARANTINED_COUNT_KEY)
        if (old.get(MIGRATION_STATE_KEY) not in (None, "in_progress")
                or new.get(MIGRATION_STATE_KEY) != "complete" or new.get("iterate_history") != []
                or type(count) is not int or count < 0 or MIGRATION_TS_KEY in new):
            return False
        for key in ("iterate_history", MIGRATION_STATE_KEY, MIGRATION_TS_KEY,
                    MIGRATION_QUARANTINED_COUNT_KEY, MIGRATION_QUARANTINE_REPORT_KEY):
            old.pop(key, None)
            new.pop(key, None)
        return json.dumps(old, sort_keys=True, allow_nan=False) == json.dumps(new, sort_keys=True, allow_nan=False)
    except (ValueError, RecursionError):
        return False  # unreadable or ambiguous config is still part of the subject


def subject_changes(root: Path | str, before: str, after: str, *, run_id: str = "",
                    protected_paths: set[str] | None = None) -> set[str]:
    """Return paths whose reviewed content or mode differs, including adds and deletes."""
    raw = _git(root, "diff", "--raw", "-z", "--no-abbrev", "--no-renames", "--no-ext-diff",
               "--no-textconv", "--no-color", "--ignore-submodules=none", before, after, "--")
    fields = raw.decode("utf-8", errors="surrogateescape").split("\0")[:-1]
    paths = fields[1::2]
    entry = f".shipwright/agent_docs/iterates/{run_id}.json"
    old_spec = new_spec = None
    changed: set[str] = set()
    scope = campaign_scope_path(run_id)
    if run_id and protected_paths is None and (scope in paths or entry in paths
            or any(p.startswith(_ITERATE_PLAN) and p.endswith(".md") for p in paths)):
        old_bound, new_bound = (campaign_scope_at(root, commit, run_id) for commit in (before, after))
        if old_bound and old_bound != new_bound:
            raise ReviewSubjectError("the campaign review specification binding changed or disappeared")
        old_spec = old_bound or _registered_spec(root, before, entry, run_id)
        new_spec = new_bound or _registered_spec(root, after, entry, run_id)
        if old_spec and old_spec != new_spec:
            if _is_unit_spec(old_spec):
                raise ReviewSubjectError("the campaign review specification binding changed or disappeared")
            changed.add(entry)  # A binding change is not a file-content change in either spec.
    elif run_id and protected_paths is not None and entry in protected_paths and entry in paths:
        old_spec, new_spec = (_registered_spec(root, commit, entry, run_id) for commit in (before, after))
        if old_spec and old_spec != new_spec:
            changed.add(entry)
    conventional = {_ITERATE_PLAN + stem + ".md" for stem in (run_id, run_id.removeprefix("iterate-"))}
    conventional.add(f"{_ITERATE_PLAN}{run_id}/plan.md")  # the run's own plan, before F5c registers a spec
    for header, path in zip(fields[::2], paths, strict=True):
        if path == entry:
            continue  # Other iterate-entry fields are bookkeeping.
        if protected_paths is not None:
            if path not in protected_paths:
                continue  # Compare the original fix path regardless of the current scope.
        else:
            # First registration may not hide a contract changed since an unregistered pin.
            iterate_spec = bool(run_id and (path in {old_spec, new_spec} or
                                (old_spec is None and (path in conventional or _is_unit_spec(path)))))
            if not iterate_spec and not _is_subject(path):
                continue
        old_mode, new_mode, old_id, new_id, status = header.lstrip(":").split()
        if (path in _RUN_CONFIG_PATHS and old_mode == new_mode == "100644" and status == "M"
                and _only_history_migration(root, old_id, new_id)):
            continue
        changed.add(path)
    return changed
