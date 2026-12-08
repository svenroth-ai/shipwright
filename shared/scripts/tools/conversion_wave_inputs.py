"""Inputs of the wave command that are read, checked and shaped before a rule sees them (campaign dfp-generator, unit G9)."""

from __future__ import annotations

import json
from pathlib import Path

from check_plugin_conversion import ConversionError, check_export
from conversion_report import Unusable, _no_duplicate_keys, _read_json as read_json
from lib.conversion_definition import REGISTRY_REL
from lib.conversion_ids import is_test_row

__all__ = ["parse_json", "entries_with_aliases", "fresh_export", "opt", "orphans", "rel_in", "same_as_head", "savings"]


def fresh_export(repo_root: Path, plugin: str, base_view, head_view) -> str | None:
    """The registered export of ``plugin`` when, at the commit under review, it is what ``check_export`` expects from the promise list, else ``None``.

    The registry is read at the branch point, so a unit cannot register another file or promise list for itself."""
    registry = parse_json(base_view.read(REGISTRY_REL), REGISTRY_REL) or {}
    entry = next((e for e in registry.get("plugins", []) if e.get("plugin") == plugin), None)
    if entry is None:
        return None

    def committed(_root: Path, rel: str) -> str:
        text = head_view.read(rel)
        if text is None:
            raise ConversionError(f"{rel} is not in the commit under review")
        return text

    try:
        return None if check_export(repo_root, entry, committed) else entry["export"]
    except (ConversionError, ValueError, KeyError, TypeError):   # nothing to compare with: the write stays refused
        return None


def parse_json(text: str | None, what: str) -> dict | None:
    """The JSON object in ``text`` read by the same rules as ``read_json`` (BOM stripped, a repeated key is an error); ``None`` for a file that is not there."""
    if text is None:
        return None
    try:
        data = json.loads(text.lstrip("\ufeff"), object_pairs_hook=_no_duplicate_keys)
    except ValueError as exc:
        raise Unusable(f"cannot read {what}: {exc}") from exc
    if not isinstance(data, dict):
        raise Unusable(f"{what} is not a JSON object")
    return data


def opt(path: Path) -> dict | None:
    return read_json(path) if path.is_file() else None


def rel_in(repo_root: Path, given: str) -> str | None:
    try:
        return Path(given).resolve().relative_to(repo_root).as_posix()
    except ValueError:
        return None


def entries_with_aliases(weight_text: str, base_entries: list[dict]) -> dict:
    """T0's weight entries by id, each with the reported check names (``aliases``) of the same entry read from the enforcement source, so a
    ``--required-check`` given as the name GitHub shows matches an entry that T0's file does not carry the alias for."""
    aliases = {e["id"]: e.get("aliases", []) for e in base_entries}
    return {e["id"]: {**e, "aliases": aliases.get(e["id"], e.get("aliases", []))} for e in json.loads(weight_text.lstrip("\ufeff"))["entries"]}


def same_as_head(repo_root: Path, head_view, path: Path, what: str) -> None:
    """Refuse an input whose file on disk differs from its blob at HEAD: the pull request carries the commit, so an uncommitted edit (a narrowed
    definition, a findings file with its open lines removed) would be read by the checker and by nobody else."""
    rel = rel_in(repo_root, str(path))
    if rel is None:
        raise Unusable(f"{what} {path} is not inside {repo_root}: the checker reads it from the commit under review")
    committed = head_view.read(rel)
    on_disk = path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8", errors="replace") if path.is_file() else None
    if committed is None or on_disk is None or committed.replace("\r\n", "\n") != on_disk:
        raise Unusable(f"{what} {rel} differs from its committed version (or is not committed): commit it first, the checker reads the commit under review")


def savings(t0: Path) -> dict | None:
    """``savings.json`` (``tz``, ``after_wave``) plus the removal rows, one file ``removed/W-nn.json`` per removing wave unit (so two units never write one file).
    ``removed/T-nn.json`` is a test-removal row (``Wt``, G13): the report's test section reads it, it is no gate saving."""
    data = opt(t0 / "savings.json")
    if data is None:
        return None
    if data.get("removed"):
        raise Unusable("savings.json holds removal rows: they belong in removed/W-nn.json, one file per wave unit")
    rows = []
    for f in sorted((t0 / "removed").glob("*.json")) if (t0 / "removed").is_dir() else []:
        if is_test_row(f.stem):
            continue
        row = read_json(f)
        if not isinstance(row, dict) or row.get("row") != f.stem:
            raise Unusable(f"{f}: a removal file holds one object whose `row` is the file's name {f.stem!r}")
        rows.append(row)
    return {**data, "removed": rows}


def orphans(t0: Path) -> list | None:
    """The orphan list; a missing file is ``None`` (an open point of the report, never "no orphans"), a file of any other shape is unusable."""
    raw = opt(t0 / "orphans.json")
    if raw is None:
        return None
    names = raw.get("orphans") if isinstance(raw, dict) else None
    if not isinstance(names, list) or any(not isinstance(n, str) for n in names):
        raise Unusable('orphans.json must be {"orphans": [<test names>]}')
    return names
