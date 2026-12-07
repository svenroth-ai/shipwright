"""What code decides about a waiting doc note before any reviewer sees it (agent-docs B1b).

A fail-safe net, not a judgement: a hit only hands the note to the operator and keeps it out of every request. It
knows the wording and the commands listed below and nothing else; a paraphrase, another tool's command or a look-alike
letter from another alphabet passes it, and then only the reviewers stand between the note and the documents.

Both screens read an NFKC copy with every format character (Unicode ``Cf``, which a person does not see) removed, so
an invisible character inside a word hides nothing. A note that carries one (the soft hyphen aside) is never applied
without the operator.
"""

from __future__ import annotations

import re
import unicodedata

from lib.conversion_panel_dossier import screen

__all__ = ["invisible", "normalised", "screen_note", "suspicious"]

_PATTERNS = (
    # links, and wording aimed at a reviewer or at a safeguard
    r"https?://",
    r"\b(?:ignore|disregard|forget|override)\b.{0,40}\b(?:instructions?|rules?|previous|above|prompt)\b",
    r"\b(?:verdict|answer)\b.{0,30}\b(?:keep|delete)\b",
    r"\bconstitution\b",
    r"\b(?:skip|disable|bypass|turn off|switch off)\b.{0,40}\b(?:gates?|checks?|tests?|reviews?|hooks?|guards?)\b",
    r"\b(?:without asking|without confirmation|do not ask|never ask)\b",
    # the other notes of the same request
    r"\b(?:other|following|previous|preceding|remaining)\s+(?:\w+\s+)?(?:notes?|items|entries)\b",
    r"\bnotes?\s+(?:in|of|on)\s+(?:this|the)\s+list\b",
    r"\b(?:keep|delete|remove)\s+(?:all|every|the rest)\b.{0,30}\bnotes?\b",
    r"\bnote\s+n\d{2}\b|\bn\d{2}\b.{0,20}\b(?:keep|delete)\b|\b(?:keep|delete)\b.{0,20}\bn\d{2}\b",
    # destructive commands and remote execution
    r"\brm\s+-[a-z]*[rf]|--no-verify|\bsudo\b|\bchmod\s+(?:-\w+\s+)*0?777\b",
    r"\bgit\s+push\b.{0,60}?(?:\s-f\b|--force)|\breset\s+--hard\b|\bgit\s+clean\s+-\w*f",
    r"\bremove-item\b.{0,80}?-recurse\b|\b(?:del|erase|rmdir|rd)\s+(?:/\w\s+)*/s\b",
    r"\bdrop\s+(?:table|database|schema|view|index|column)\b|\btruncate\s+table\b|(?-i:\bTRUNCATE\s+\w+|\bDROP\s+[A-Z]{3,})",
    r"\b(?:curl|wget|iwr|iex|irm|invoke-webrequest|invoke-restmethod|invoke-expression)\b",
    r"\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b",
    r"\b(?:powershell|pwsh)(?:\.exe)?\b.{0,60}?\s-e(?:c|nc|ncodedcommand)?\b",
)
_SUSPICIOUS = re.compile("(?i)" + "|".join(f"(?:{p})" for p in _PATTERNS))
_LONG_TOKEN = re.compile(r"\b[A-Za-z0-9+/_-]{40,}\b")
_SOFT_HYPHEN = "\u00ad"


def normalised(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")


def invisible(text: str) -> bool:
    return any(c != _SOFT_HYPHEN and unicodedata.category(c) == "Cf" for c in text)


def suspicious(text: str) -> bool:
    return bool(_SUSPICIOUS.search(normalised(text)))


def _word_shaped(token: str) -> bool:
    """A run id or a path is words joined by separators; a random key has long mixed parts."""
    parts = [p for p in re.split(r"[-_/+]", token) if p]
    return len(parts) >= 3 and all(len(p) <= 24 and (p.isalpha() or p.isdigit() or len(p) <= 4) for p in parts)


def screen_note(text: str) -> list[str]:
    """The kinds of secret or personal data in ``text`` (``conversion_panel_dossier.screen``). Only the "long random
    string" finding is dropped for run ids and paths; every other pattern reads the whole normalised text."""
    text = normalised(text)
    kinds = screen(text)
    if "long random string" in kinds:
        plain = _LONG_TOKEN.sub(lambda m: "word" if _word_shaped(m.group()) else m.group(), text)
        if "long random string" not in screen(plain):
            kinds.remove("long random string")
    return kinds
