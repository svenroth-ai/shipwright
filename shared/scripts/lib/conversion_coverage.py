"""Coverage of a plugin's promises by tests (campaign dfp-generator, unit G5; restored from the retired ``coverage.py``).

The retired file was keyed on the inventory's headings and on pinned line numbers (P8a, P8b, FINDINGS D27, D60). What
survives is the part that needs neither: every acceptance criterion of the definition's ``scope_frs`` and every named
scenario is asserted by some test under the definition's ``test_roots``. An AC is covered by a test carrying
``covers("FR-xx.yy/ACnn")`` (or the dotted form ``FR-xx.yy.ACnn``; a comment that names the id does not count); a scenario by a test that names its id as a word.
Reads only; a customer repository without a spec reports no ACs and says so.
"""

from __future__ import annotations

import re

__all__ = ["coverage", "spec_ac_texts", "spec_acs"]

_PLANNING = ".shipwright/planning"
_ANY_HEAD = re.compile(r"^#{1,4}" + chr(92) + "s", re.M)   # any heading of FR level or higher ends an FR section
_AC = re.compile(r"\[(AC\d+)\]")
_AC_LINE = re.compile(r"^\s*[-*]\s+(?:\([A-Z]\)\s+)?\[(AC\d+)\]\s*")
_FR_HEAD = re.compile(r"^#{2,4}\s+(FR-\d+\.\d+)\b", re.M)


def _ac_sections(view, frs: list[str]):
    """Yield ``(FR id, section text)`` of every requested FR section of every split spec (an FR may sit in several splits)."""
    for split in view.list_dir(_PLANNING):
        text = view.read(f"{_PLANNING}/{split}/spec.md") if split != "iterate" else None
        if not text:
            continue
        for h in _FR_HEAD.finditer(text):
            if h.group(1) in frs:
                nxt = _ANY_HEAD.search(text, h.end())
                yield h.group(1), text[h.end():nxt.start() if nxt else len(text)]


def spec_acs(view, frs: list[str]) -> dict[str, list[str]]:
    """``{FR id: [AC ids in the spec]}`` for the requested FRs (an FR the spec does not hold maps to ``[]``)."""
    out: dict[str, list[str]] = {fr: [] for fr in frs}
    for fr, body in _ac_sections(view, frs):
        out[fr] = sorted(set(out[fr]) | set(_AC.findall(body)))   # merge over splits
    return out


def spec_ac_texts(view, frs: list[str]) -> dict[str, str]:
    """``{"FR-xx.yy/ACnn": the criterion's own words}`` (the rest of its line), for the gate-1 document (G7)."""
    out: dict[str, str] = {}
    for fr, body in _ac_sections(view, frs):
        for line in body.splitlines():
            m = _AC_LINE.search(line)
            if m:
                out.setdefault(f"{fr}/{m.group(1)}", re.sub(r"\s+", " ", line[m.end():]).strip())
    return out


def _spec_seen(view) -> bool:
    return any((view.read(f"{_PLANNING}/{s}/spec.md") or "").strip() for s in view.list_dir(_PLANNING) if s != "iterate")


def coverage(definition: dict, view) -> dict:
    """``{"acs": {"FR/ACnn": [files]}, "no_acs_found": [scope FRs whose spec section holds no AC, only when a spec exists], "uncovered_acs": [...], "scenarios": {id: [files]}, "uncovered_scenarios": [...]}``."""
    roots, acs, scen = definition["test_roots"], {}, {}
    specs = spec_acs(view, definition["scope_frs"])
    for fr, ids in specs.items():
        for ac in ids:
            # the marker form only: a comment line that names the id is not an assertion; a docstring line still counts
            acs[f"{fr}/{ac}"] = view.grep_files(rf"(?m)^[^#\n]*covers\(\s*[\"']{re.escape(fr)}[/.]{ac}[\"']", roots, literals=["covers"])
    for sc in definition["scenarios"]:   # a scenario id named in code (not in a comment line); weaker than the AC marker, said so in the docs
        scen[sc["id"]] = view.grep_files(rf"(?m)^[^#\n]*(?<![A-Za-z0-9_.-]){re.escape(sc['id'])}(?![A-Za-z0-9_-])", roots, literals=[sc["id"]])
    return {"acs": acs, "no_acs_found": sorted(fr for fr, ids in specs.items() if not ids) if _spec_seen(view) else [],
            "uncovered_acs": sorted(k for k, v in acs.items() if not v),
            "scenarios": scen, "uncovered_scenarios": sorted(k for k, v in scen.items() if not v)}
