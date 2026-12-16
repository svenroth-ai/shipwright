"""Read the ``uv run`` command lines out of markdown: code fences, inline code, ``\\`` continuations, ``>`` quotes.

Half of ``skill_command_contract``; see there for what is checked and what is not.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_UV_OPTS_WITH_VALUE = {"--project", "--with", "--python", "--extra", "--directory", "--script"}
_STOP_TOKENS = {"||", "&&", ";", "|", ")", "))"}


@dataclass(frozen=True)
class Command:
    file: str
    line: int
    script: str  # raw path token as written, quotes removed
    args: tuple[str, ...]
    fenced: bool = True  # in a code fence; running-text mentions without any flag are checked for script and sub-command only


def _tokens(text: str) -> list[str]:
    """Split a shell fragment into tokens; quotes keep a token whole, ``$(...)`` is one token."""
    out: list[str] = []
    cur, quote, depth = "", "", 0
    for ch in text:
        if quote:
            cur += ch
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote, cur = ch, cur + ch
        elif ch == "(" and cur.endswith("$"):
            depth, cur = depth + 1, cur + ch
        elif ch == ")" and depth:
            depth, cur = depth - 1, cur + ch
        elif ch.isspace() and not depth:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def _clean(tok: str) -> str:
    return tok.strip().strip("`").replace('"', "").replace("'", "")


def extract_commands(path: Path, rel: str) -> list[Command]:
    lines = path.read_text(encoding="utf-8").splitlines()
    found: list[Command] = []
    fence = False
    for i, line in enumerate(lines):
        if re.match(r"^[\s>]*```", line):
            fence = not fence
            continue
        for m in re.finditer(r"\buv run\b", line):
            frag = line[m.end():]
            tick = line.count("`", 0, m.start()) % 2 == 1  # inside inline code: ends at the next backtick
            j = i
            while tick and "`" not in frag and j + 1 < len(lines) and j - i < 3:  # inline code wrapped over lines
                j += 1
                frag += " " + re.sub(r"^[\s>]+", "", lines[j])
            if tick and "`" in frag:
                frag = frag.split("`", 1)[0]
            while frag.rstrip().endswith("\\") and j + 1 < len(lines):
                frag = frag.rstrip()[:-1] + " " + re.sub(r"^[\s>]+", "", lines[j + 1])
                j += 1
            raw = _tokens(frag)
            toks: list[str] = []
            for t in raw:
                if t in _STOP_TOKENS or t.startswith("#") or t.startswith("2>") or t.startswith(">"):
                    break
                toks.append(t)
            cmd = _parse(toks, rel, i + 1, fence)
            if cmd:
                found.append(cmd)
    return found


def _unclose(tok: str) -> str:
    """Drop the ')' that closes an enclosing ``$(...)`` and sticks to the last token (``show)`` -> ``show``)."""
    extra = tok.count(")") - tok.count("(")
    while extra > 0 and re.search(r"\)[\"']?$", tok):
        tok = re.sub(r"\)([\"']?)$", r"\1", tok)
        extra -= 1
    return tok


def _parse(toks: list[str], rel: str, line: int, fenced: bool) -> Command | None:
    k = 0
    while k < len(toks) and toks[k].startswith("-"):
        k += 2 if toks[k] in _UV_OPTS_WITH_VALUE else 1
    if k >= len(toks):
        return None
    script = _clean(toks[k])
    if not script.endswith(".py"):
        return None  # `uv run pytest`, `uv run ...`: not a Shipwright script line
    if toks:
        toks[-1] = _unclose(toks[-1])
    rest = tuple(_clean(t) for t in toks[k + 1:])
    if any(t in ("...", "…") for t in rest):
        return None  # an abbreviation, not a runnable line
    return Command(rel, line, script, rest, fenced)
