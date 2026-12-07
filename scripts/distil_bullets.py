"""One-time distillation of the dated update bullets of THIS repository's agent docs (agent-docs B2-B4).

Maintainer tooling, not part of the shipped plugins.

Everything here is deterministic. :func:`parse_history` finds every history bullet (in the closed
``…Updates`` list, in a stray ``# … Updates`` list and between the current-state sections),
:func:`prepass` decides what code can decide, and :func:`check_ledger` proves that every bullet got
exactly one disposition. A model only judges what :func:`prepass` leaves open; the committed ledger
(one JSON line per bullet) is the trace of what was dropped and why.
"""

from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "scripts"))

from lib.agent_doc_budget import entry_date  # noqa: E402

DISPOSITIONS = ("rule", "check", "delete", "constitution")
UPDATES_RE = re.compile(r"^#{1,2} .*(?:Updates|Learnings)\s*$")
_HEADING_RE = re.compile(r"^#{1,6} ")
_HISTORY_HEAD_RE = re.compile(r"^- (?:\*\*|`)(?:iterate-\d|ADR-\d|Campaign |sub_iterate-)")
_ANCHOR_RE = re.compile(r"^- (?:\*\*(.+?)\*\*|`([^`]+)`)")
_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
_PATH_EXT = (".py", ".md", ".json", ".sh", ".ps1", ".ts", ".tsx", ".yml", ".yaml", ".toml", ".jsonl")
_SOURCE_EXT = (".py", ".sh", ".ps1", ".ts", ".tsx", ".yml", ".yaml", ".md")
_SYMBOL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(?:\(\))?$")
_RETIRED = ("superseded", "deprecated")


def is_record(path: str) -> bool:
    """Shipwright's own records and run files; ``config/`` holds live settings and is not one."""
    parts = path.split("/")
    return parts[0] == ".shipwright" and parts[1:2] != ["config"]


@dataclass
class Bullet:
    id: str
    line: int
    anchor: str
    text: str
    section: str

    @property
    def date(self) -> str:
        d = entry_date(self.text)
        if d is None:
            m = re.search(r"iterate-(\d{4}-\d{2}-\d{2})-", self.anchor)
            return m.group(1) if m else ""
        return d.isoformat()


@dataclass
class RepoIndex:
    """What exists now: tracked file paths and the identifiers found in tracked source text."""

    paths: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)
    words: set[str] = field(default_factory=set)

    @classmethod
    def build(cls, root: Path, tracked: list[str]) -> "RepoIndex":
        idx = cls()
        for rel in tracked:
            idx.paths.add(rel)
            # history and generated records must not keep a removed symbol alive
            if is_record(rel) or rel.startswith("CHANGELOG"):
                continue
            parts = rel.split("/")
            idx.names.update(parts)
            idx.names.update(p.rsplit(".", 1)[0] for p in parts)
            if not rel.endswith(_PATH_EXT):
                continue
            try:
                body = (root / rel).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            idx.words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body))
        return idx

    def has_path(self, token: str) -> bool:
        """A bare file name matches anywhere; a qualified path only as a whole-component suffix."""
        token = token.removeprefix("./").rstrip("/")
        if "/" not in token:
            return token in self.names or token in self.paths
        return token in self.paths or any(
            p.endswith("/" + token) or p.startswith(token + "/") or f"/{token}/" in p for p in self.paths)

    def has_symbol(self, token: str) -> bool:
        parts = [p for p in token.removesuffix("()").split(".") if p]
        return bool(parts) and (parts[-1] in self.words or parts[-1] in self.names)


def parse_history(text: str) -> list[Bullet]:
    """Every history bullet of ``text`` in file order, with its indented continuation lines."""
    lines = text.splitlines()
    out: list[Bullet] = []
    section, in_updates, seen = "", False, {}
    i = 0
    while i < len(lines):
        line = lines[i]
        if _HEADING_RE.match(line):
            section, in_updates = line.lstrip("# ").strip(), bool(UPDATES_RE.match(line))
        elif line.startswith("- ") and (in_updates or _HISTORY_HEAD_RE.match(line)):
            end = i + 1
            while end < len(lines) and lines[end].startswith((" ", "\t")) and lines[end].strip():
                end += 1
            body = "\n".join(lines[i:end]).rstrip()
            m = _ANCHOR_RE.match(body)
            anchor = (m.group(1) or m.group(2)) if m else body[2:50]
            digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
            seen[digest] = seen.get(digest, 0) + 1
            ident = digest if seen[digest] == 1 else f"{digest}-{seen[digest]}"
            out.append(Bullet(ident, i + 1, anchor, body, section))
            i = end
            continue
        i += 1
    return out


def references(text: str) -> tuple[list[str], list[str]]:
    """``(paths, symbols)`` named in backticks that a checkout can confirm or deny.

    Not checkable, so left out: templates (``{x}``, ``<x>``, ``*``), generated project artifacts
    (``.shipwright/``, JSON files), git refs, and anything that is neither a source file nor a name.
    """
    paths: list[str] = []
    symbols: list[str] = []
    for raw in _BACKTICK_RE.findall(text):
        token = raw.strip().split("::")[0].split(":")[0]
        if not token or any(c in token for c in "{}<>*$ …=|\"'"):
            continue
        if is_record(token) or token.startswith(("~", "/", "-", "#", "origin/")) or re.match(r"^iterate-\d", token):
            continue
        last = token.rstrip("/").rsplit("/", 1)[-1]
        if token.endswith(_SOURCE_EXT) or (token.endswith("/") and "/" in token):
            paths.append(token)
        elif last.endswith(_PATH_EXT):
            continue
        elif "/" in token:  # ``lib/module.function``: the function is what can be confirmed
            if "." in last:
                symbols.append(last)
        elif _SYMBOL_RE.match(token) and ("_" in token or "." in token or token.endswith("()")
                                           or re.search(r"[a-z][A-Z]", token)):
            symbols.append(token)
    return paths, symbols


def adr_index(decision_log: str) -> tuple[dict[str, str], dict[str, list[str]]]:
    """``(ADR id -> status, run id -> ADR ids)`` from the decision log."""
    status: dict[str, str] = {}
    runs: dict[str, list[str]] = {}
    for chunk in re.split(r"(?m)^(?=### )", decision_log):
        head = re.match(r"### (ADR-\d+)", chunk)
        if not head:
            continue
        adr = head.group(1)
        st = re.search(r"\*\*Status:?\*\*:?\s*(\w+)", chunk)
        status[adr] = st.group(1).lower() if st else ""
        for run in re.findall(r"\*\*Run-ID:?\*\*:?\s*`?([A-Za-z0-9._-]+)", chunk):
            runs.setdefault(run, []).append(adr)
    return status, runs


def covering_adrs(bullet: Bullet, status: dict[str, str], runs: dict[str, list[str]]) -> list[str]:
    if bullet.anchor.startswith("ADR-"):
        adr = bullet.anchor.split()[0]
        return [adr] if adr in status else []
    return runs.get(bullet.anchor, [])


def _body_key(bullet: Bullet) -> str:
    body = _ANCHOR_RE.sub("", bullet.text, count=1)
    body = re.sub(r"^\s*(?:\(\d{4}-\d{2}-\d{2}\))?\s*:?", "", body)
    body = body.split("→")[0]
    return " ".join(body.split()).rstrip(". ").lower()


def prepass(bullets: list[Bullet], index: RepoIndex, decision_log: str) -> list[dict]:
    """One row per bullet. ``disposition`` is set where code can decide, else ``""`` (model pass)."""
    status, runs = adr_index(decision_log)
    run_anchors = {b.anchor: b.id for b in bullets if not b.anchor.startswith("ADR-")}
    bodies: dict[str, str] = {}
    rows = []
    for b in bullets:
        paths, symbols = references(b.text)
        missing = [p for p in paths if not index.has_path(p)] + [s for s in symbols if not index.has_symbol(s)]
        adrs = covering_adrs(b, status, runs)
        row = {"id": b.id, "line": b.line, "anchor": b.anchor, "date": b.date, "excerpt": b.text[:200],
               "refs": len(paths) + len(symbols), "missing": missing, "adr": adrs,
               "disposition": "", "by": "", "reason": ""}
        key = _body_key(b)
        # an ADR-numbered bullet for a run that has its own run-id bullet is the same change twice
        twin = next((run_anchors[r] for r, ids in runs.items()
                     if b.anchor in ids and r in run_anchors), None)
        if len(key) > 40 and key in bodies:
            _decide(row, "duplicate body of " + bodies[key])
        elif twin and b.anchor.startswith("ADR-"):
            _decide(row, "same change as " + twin)
        elif row["refs"] and len(missing) == row["refs"]:
            _decide(row, "every file and symbol it names is gone")
        elif adrs and all(status.get(a) in _RETIRED for a in adrs):
            _decide(row, "its ADR is retired: " + ", ".join(f"{a} {status[a]}" for a in adrs))
        bodies.setdefault(key, b.id)
        rows.append(row)
    return rows


def _decide(row: dict, reason: str) -> None:
    row.update(disposition="delete", by="prepass", reason=reason)


def merge_verdicts(rows: list[dict], verdicts: list[dict]) -> list[str]:
    """Write model/reviewer verdicts into ``rows``; returns the problems (nothing is applied on one)."""
    by_id = {r["id"]: r for r in rows}
    problems, given = [], set()
    for v in verdicts:
        ident = v.get("id")
        if ident not in by_id:
            problems.append(f"verdict for unknown bullet {ident!r}")
        elif ident in given:
            problems.append(f"two verdicts for bullet {ident}")
        elif by_id[ident]["by"] == "prepass" and not v.get("override"):
            problems.append(f"bullet {ident} was decided by the pre-pass; a change needs override: true")
        elif v.get("disposition") not in DISPOSITIONS or not str(v.get("reason", "")).strip():
            problems.append(f"bullet {ident}: needs a disposition of {DISPOSITIONS} and a reason")
        given.add(ident)
    if not problems:
        for v in verdicts:
            row = by_id[v["id"]]
            row.update(disposition=v["disposition"], reason=v["reason"].strip(), by=v.get("by", "model"))
            for key in ("absorbed_in", "rule_text"):
                if v.get(key):
                    row[key] = v[key]
    return problems


def check_ledger(bullets: list[Bullet], rows: list[dict]) -> list[str]:
    """Empty only when every bullet has exactly one row with one complete disposition."""
    problems = []
    ids = [r.get("id") for r in rows]
    for b in bullets:
        count = ids.count(b.id)
        if count != 1:
            problems.append(f"line {b.line} ({b.anchor}): {count} ledger rows, expected 1")
    known = {b.id for b in bullets}
    for r in rows:
        where = f"{r.get('anchor')} ({r.get('id')})"
        if r.get("id") not in known:
            problems.append(f"{where}: ledger row without a bullet")
        if r.get("disposition") not in DISPOSITIONS:
            problems.append(f"{where}: no disposition")
        elif not str(r.get("reason", "")).strip():
            problems.append(f"{where}: no reason")
        elif r["disposition"] != "delete" and not str(r.get("rule_text", "")).strip():
            problems.append(f"{where}: {r['disposition']} without rule_text")
    return problems


def strip_history(text: str) -> str:
    """``text`` without any history bullet and without the ``…Updates`` headings and their preamble."""
    drop: set[int] = set()
    for b in parse_history(text):
        drop.update(range(b.line - 1, b.line - 1 + len(b.text.splitlines())))
    kept: list[str] = []
    in_updates = False
    for i, line in enumerate(text.splitlines()):
        if _HEADING_RE.match(line):
            in_updates = bool(UPDATES_RE.match(line))
        # a list heading and the format note under it go; any other prose in the list stays
        if i in drop or (in_updates and (_HEADING_RE.match(line) or line.startswith(">"))):
            continue
        if not line.strip() and (not kept or not kept[-1].strip()):
            continue
        kept.append(line)
    return "\n".join(kept).rstrip() + "\n"
