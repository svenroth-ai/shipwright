"""The anti-ratchet's second block rule: a change may not newly push a file over its limit unlisted.

Part of ``anti_ratchet_check.py`` (``anti_ratchet.py`` holds the growth rule). Only files the change
touches are judged, plus files whose baseline entry the change drops, so a repository with unlisted
debt is never blocked for debt it already had.

A candidate is refused when it is over its limit, the new baseline does not list it, and no parent
already carried it over the limit unlisted. Parents: ``HEAD`` and ``MERGE_HEAD`` for a staged
change, the merge-base of ``--base`` and ``HEAD`` for a worktree check.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from . import anti_ratchet as _ar
from . import bloat_baseline as _bb


class DiffError(Exception):
    """git could not answer, or ``--base`` does not resolve."""


def _git(root: Path, *args: str, stdin: bytes | None = None, ok: tuple[int, ...] = (0,)) -> tuple[int, bytes]:
    try:
        res = subprocess.run(["git", *args], cwd=str(root), input=stdin, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        raise DiffError(f"git {args[0]} did not run: {exc}") from exc
    if res.returncode not in ok:
        raise DiffError(f"git {args[0]} failed: {res.stderr.decode('utf-8', 'replace').strip()}")
    return res.returncode, res.stdout


def _rev(root: Path, name: str) -> str | None:
    code, out = _git(root, "rev-parse", "--verify", "-q", f"{name}^{{commit}}", ok=(0, 1))
    return out.decode().strip() if code == 0 else None


def _parents(root: Path, base: str | None) -> list[str]:
    if base is not None:
        if base.startswith("-") or _rev(root, base) is None:
            raise DiffError(f"--base {base!r} does not resolve to a commit")
        return [_git(root, "merge-base", base, "HEAD")[1].decode().split()[0]]
    _git(root, "rev-parse", "--git-dir")   # outside a repository is an error, an unborn HEAD is not
    head = _rev(root, "HEAD")
    merge_file = root / _git(root, "rev-parse", "--git-path", "MERGE_HEAD")[1].decode("utf-8", "surrogateescape").strip()
    merging = merge_file.read_text(encoding="ascii").split() if merge_file.is_file() else []   # octopus: one per line
    return [rev for rev in (head, *merging) if rev]


def _changes(root: Path, parent: str | None, staged: bool) -> dict[str, str]:
    """``{new path: path it had in parent}`` for every file the new state adds, modifies or renames."""
    args = ["diff", "--name-status", "-z", "-M", "-l0", "--relative", "--no-ext-diff"]
    if staged:
        args.append("--cached")
    if parent:
        args.append(parent)
    fields = iter(_git(root, *args, "--")[1].decode("utf-8", "surrogateescape").split("\0"))
    changes: dict[str, str] = {}
    for status in fields:
        if not status:
            continue
        old = next(fields)
        new = next(fields) if status[0] in "RC" else old
        if status[0] != "D":
            changes[new] = old if status[0] == "R" else new
    return changes


def _blobs(root: Path, specs: list[str]) -> list[bytes | None]:
    """Contents of ``<rev>:./<path>`` specs through one ``cat-file --batch``; ``None`` when there is no blob."""
    if not specs:
        return []
    if any("\n" in spec for spec in specs):   # a line feed in a file name would split the batch input
        reads = [_git(root, "cat-file", "blob", spec, ok=(0, 128)) for spec in specs]
        return [out if code == 0 else None for code, out in reads]
    out = _git(root, "cat-file", "--batch", stdin="".join(f"{s}\n" for s in specs).encode("utf-8", "surrogateescape"))[1]
    found: list[bytes | None] = []
    pos = 0
    for _ in specs:
        end = out.index(b"\n", pos)
        header, pos = out[pos:end].split(), end + 1
        if len(header) < 3 or not header[-1].isdigit():
            found.append(None)
            continue
        size = int(header[-1])
        found.append(out[pos:pos + size] if header[-2] == b"blob" else None)
        pos += size + 1
    return found


def _listed(entries: list) -> set[str]:
    return {_bb.normalize_path(e["path"]) for e in entries if isinstance(e, dict) and isinstance(e.get("path"), str)}


def _parent_listed(root: Path, parent: str) -> set[str]:
    """Paths the parent's baseline lists (both places united). A broken one counts as empty, with a
    warning: failing here would block the very commit that repairs it."""
    listed: set[str] = set()
    for blob in _blobs(root, [f"{parent}:./{rel}" for rel in _ar._sp.known_rels("bloat_baseline")]):
        if blob is None:
            continue
        try:
            listed |= _listed(json.loads(blob.decode("utf-8-sig"))["entries"])
        except (ValueError, KeyError, TypeError):
            print(f"anti_ratchet_check: the baseline at {parent[:12]} is malformed; read as empty", file=sys.stderr)
    return listed


def _limit(path: str) -> int | None:
    return None if _bb.should_skip(path) else _bb.limit_for(path)


def _lines(blob: bytes | None) -> int:   # newline count, as the baseline scan and the growth rule count
    return 0 if blob is None else blob.count(b"\n")


def scan_unlisted(project_root: Path, entries: list, mode: str, base: str | None = None) -> list[dict]:
    """The files this change newly leaves over their limit without an entry in ``entries``."""
    staged = mode == "staged"
    parents = _parents(project_root, base)
    listed = _listed(entries)
    before = {p: _parent_listed(project_root, p) for p in parents}
    changes = {p: _changes(project_root, p, staged) for p in parents}
    touched = set(changes[parents[0]] if parents else _changes(project_root, None, staged))
    listed_before = set().union(*before.values())   # minus `listed`: the entries this change drops
    candidates = sorted(path for path in (touched | listed_before) - listed if _limit(path) is not None)

    if staged:
        sizes = [None if b is None else _lines(b) for b in _blobs(project_root, [f":./{p}" for p in candidates])]
    else:
        sizes = [_ar.measure_worktree(project_root, p) for p in candidates]
    over = [(path, n) for path, n in zip(candidates, sizes) if n is not None and n > _limit(path)]

    for parent in parents:
        olds = [changes[parent].get(path, path) for path, _ in over]
        blobs = _blobs(project_root, [f"{parent}:./{old}" for old in olds])
        over = [
            (path, n) for (path, n), old, blob in zip(over, olds, blobs)
            if not (_limit(old) is not None and _lines(blob) > _limit(old) and old not in before[parent])
        ]
    return [{"path": path, "limit": _limit(path), "measured": n} for path, n in over]


def emit_unlisted_block(unlisted: list[dict], stream) -> None:
    print("=" * 72, file=stream)
    print("ANTI-RATCHET BLOCK — file newly over its size limit, not in the baseline", file=stream)
    print("=" * 72, file=stream)
    for row in unlisted:
        print(f"  {row['path']}: {row['measured']} lines (limit {row['limit']})", file=stream)
    print("", file=stream)
    print("Remediations (pick one):", file=stream)
    print("  1. Split or shrink the file to the limit (preferred).", file=stream)
    print("  2. Write a bloat-exception ADR (.shipwright/planning/adr/_template-bloat-exception.md)", file=stream)
    print("     and add a baseline entry for the file in the same commit.", file=stream)
    print("A renamed or moved file that was listed needs its entry moved to the new path.", file=stream)
    print("=" * 72, file=stream)
