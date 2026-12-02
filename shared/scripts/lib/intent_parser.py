"""Parser for ``.shipwright/planning/intent.md``, the human-owned top of the intent pyramid.

Produces exactly the shape fixed by ``shared/schemas/intent.schema.json``
(campaign intent-pyramid, U0 fixed the format, U1b ships the parser)::

    {"intent_version": 1, "product": str,
     "intent": [{"id", "text", "status"}], "non_goals": [...],
     "capabilities": [{"id", "name", "text", "status"}], "scenarios": [...]}

File format: YAML-like front matter (``intent_version``, ``product``), then up to
four ``##`` sections in the fixed order Intent, Non-goals, Capabilities, Key
scenarios. Each element is ONE line ``- <ID>: <text> [<status>]``; a capability
adds its short name, ``- CAP-nn <name>: <text> [<status>]``. The status is LAST.

The parser is structural, not semantic. It never drops a line silently, and it
raises ``ValueError`` (naming the line) on:

* a missing or malformed front matter, an unknown or repeated front-matter key,
  an unsupported ``intent_version``;
* an unknown section, a section out of order, a repeated section;
* any non-blank line that is not a well-formed element (this includes a status
  in front of the text, a stray heading and text outside every section);
* an id whose kind does not belong to its section (``SCN-01`` under
  Capabilities), and a repeated id. Zero-padding is part of the id: ``CAP-1``
  and ``CAP-01`` are two different ids.

What the schema owns stays with the schema: the status vocabulary, the id padding
rule (two digits or more), no FR id inside a text, a capability needing its name.
A file that parses but breaks those is therefore still returned, so the schema
(and gate P) can report the exact rule instead of a parse error. There is
deliberately NO limit on counts or length: size is information, never a rule.

Pure and stdlib-only: ``parse_intent`` takes text; ``read_intent`` is the one place
that touches the disk (a missing file is "no intent declared", never an error).
"""

from __future__ import annotations

import re
from pathlib import Path

from lib.intent_markup import element_text_problem

INTENT_RELPATH = ".shipwright/planning/intent.md"
SUPPORTED_VERSION = 1

#: Heading text -> (key in the parsed shape, id kind its elements carry), in the
#: only order the sections may appear.
SECTIONS: dict[str, tuple[str, str]] = {
    "Intent": ("intent", "INT"),
    "Non-goals": ("non_goals", "NG"),
    "Capabilities": ("capabilities", "CAP"),
    "Key scenarios": ("scenarios", "SCN"),
}

#: ``- ID[ name]: text [status]`` with the status last. The text is greedy, so a
#: bracketed token earlier in the text stays text and only the final one is the status.
ELEMENT_RE = re.compile(r"^- ([A-Z]+-[0-9]+)(?: ([^:]+))?: (.*) \[([^\]]*)\]$")
_FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)(.*)", re.S)
_SECTION_RE = re.compile(r"^##\s+(.*?)\s*$")


def _front_matter(head: str) -> dict:
    meta: dict[str, str] = {}
    for line in head.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(": ")
        key, value = key.strip(), value.strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()      # YAML-style quoted scalar
        if not sep or not key or not value:
            raise ValueError(f"malformed front-matter line: {line!r}")
        if key in meta:
            raise ValueError(f"repeated front-matter key: {key!r}")
        meta[key] = value
    unknown = sorted(set(meta) - {"intent_version", "product"})
    missing = [k for k in ("intent_version", "product") if k not in meta]
    if unknown or missing:
        raise ValueError(f"front matter needs exactly intent_version and product (unknown: {unknown}, missing: {missing})")
    if meta["intent_version"] != str(SUPPORTED_VERSION):
        raise ValueError(f"unsupported intent_version {meta['intent_version']!r} (this parser reads {SUPPORTED_VERSION})")
    return {"intent_version": SUPPORTED_VERSION, "product": meta["product"]}


def parse_intent(text: str) -> dict:
    """Parse the text of an ``intent.md``; ``ValueError`` on anything the format forbids."""
    normalised = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    found = _FRONT_MATTER_RE.match(normalised)
    if not found:
        raise ValueError("missing or empty front matter (the file must start with a --- block holding intent_version and product)")
    doc: dict = _front_matter(found.group(1))
    doc.update({key: [] for key, _kind in SECTIONS.values()})

    order = list(SECTIONS)
    last = -1
    section: str | None = None
    seen_ids: set[str] = set()
    for line in found.group(2).split("\n"):
        line = line.rstrip()
        if not line:
            continue
        heading = _SECTION_RE.match(line)
        if heading:
            name = heading.group(1)
            if name not in SECTIONS:
                raise ValueError(f"unknown section: {line!r}")
            if order.index(name) <= last:
                raise ValueError(f"section repeated or out of order: {line!r}")
            last, section = order.index(name), name
            continue
        match = ELEMENT_RE.match(line)
        if section is None or not match:
            raise ValueError(f"unparseable line (never dropped silently): {line!r}")
        key, kind = SECTIONS[section]
        eid, name, body, status = match.groups()
        if not eid.startswith(kind + "-"):
            raise ValueError(f"id of the wrong kind for section {section!r} (expects {kind}-nn): {line!r}")
        if (hidden := element_text_problem((name or "") + " " + body)) is not None:
            raise ValueError(f"{hidden} in an element line (it could hide text from the person who confirms it): {line!r}")
        if name and kind != "CAP":
            raise ValueError(f"only a capability carries a name: {line!r}")
        if eid in seen_ids:
            raise ValueError(f"duplicate id {eid}: {line!r}")
        seen_ids.add(eid)
        element = {"id": eid, "text": body, "status": status}
        if name:
            element["name"] = name
        doc[key].append(element)
    return doc


def format_element(element: dict) -> str:
    """The one-line canonical form of an element: ``- ID[ name]: text [status]``."""
    name = f" {element['name']}" if element.get("name") else ""
    return f"- {element['id']}{name}: {element['text']} [{element['status']}]"


def format_intent(doc: dict) -> str:
    """The canonical text of a parsed intent document, the inverse of :func:`parse_intent`.

    Canonical form: front matter with the product unquoted (quoted only when the product itself starts and
    ends with the same quote mark, which the parser would otherwise strip), a blank line before every
    heading and every section's elements, empty sections left out, one trailing newline. Every writer of
    ``intent.md`` goes through this, so none hand-rolls the strict grammar. The result is re-parsed and a
    document that does not survive the round trip raises ``ValueError`` instead of producing a file the
    parser would read differently (a multi-line text, a status word inside a text, ...).
    """
    product = doc["product"]
    if len(product) > 1 and product[0] == product[-1] and product[0] in "\"'":
        product = f'"{product}"'
    out = [f"---\nintent_version: {doc['intent_version']}\nproduct: {product}\n---\n"]
    for heading, (key, _kind) in SECTIONS.items():
        if doc[key]:
            out.append(f"\n## {heading}\n\n" + "\n".join(format_element(el) for el in doc[key]) + "\n")
    text = "".join(out)
    if parse_intent(text) != doc:
        raise ValueError("this document does not survive format -> parse unchanged (check texts for newlines or status words)")
    return text


def read_intent(project_root: Path | str) -> dict | None:
    """The parsed ``intent.md`` of a project, or ``None`` when it has none (no intent declared)."""
    path = Path(project_root) / INTENT_RELPATH
    if not path.is_file():
        return None
    return parse_intent(path.read_text(encoding="utf-8"))


__all__ = ["ELEMENT_RE", "INTENT_RELPATH", "SECTIONS", "format_element", "format_intent", "parse_intent", "read_intent"]
