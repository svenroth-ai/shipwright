"""Prove a split from the actual spec texts, independently of any test tags."""

from __future__ import annotations

import re
import sys
from bisect import bisect_left
from itertools import groupby
from pathlib import Path
from typing import Callable

_SHARED_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from lib._spec_markdown_proof import MoveProofError, ProofDocument, parse_proof  # noqa: E402
from lib.ac_move_map import claimed_move_sources, read_proof_map, real_moves  # noqa: E402
from lib.fr_criteria import _FR_ID, normalise_fr_id  # noqa: E402
from lib.fr_split_spec import SplitError, split_criterion_lines, taken_fr_numbers  # noqa: E402

from ._keystone_base_manifest import ReadError  # noqa: E402
from ._tag_binding_infra_pass import units_by_test  # noqa: E402


def _spec_requirements(manifest: dict) -> dict[str, set[str]]:
    specs: dict[str, set[str]] = {}
    for k, node in (manifest.get("requirements") or {}).items():
        if isinstance(node, dict) and node.get("spec_path"):
            specs.setdefault(node["spec_path"], set()).add(str(k).split("::")[-1])
    return specs


_FR_LABEL = re.compile(rf"^({_FR_ID})\b")


def _bold_fr_labels(document: ProofDocument) -> list[tuple[int, int, str]]:
    """Return alternate anchors and the line spans of their containing paragraphs."""
    labels: list[tuple[int, int, str]] = []
    quote_depth = 0
    for parent, token in zip(document.tokens, document.tokens[1:]):
        if parent.type in {"blockquote_open", "blockquote_close"}:
            quote_depth += parent.nesting
        if quote_depth or parent.type != "paragraph_open" or token.type != "inline" or not parent.map:
            continue
        for is_break, children in groupby(token.children or (), key=lambda c: c.type in {"softbreak", "hardbreak"}):
            if is_break:
                continue
            line = [child for child in children if child.type != "text" or child.content.strip()]
            if len(line) < 3:
                continue
            opening, label, closing = line[0], line[1], line[-1]
            if (opening.type != "strong_open" or opening.markup != "**" or label.type != "text"
                    or closing.type != "strong_close" or closing.level != opening.level
                    or any(child.level == opening.level for child in line[1:-1])):
                continue
            if match := _FR_LABEL.match(label.content.lstrip()):
                labels.append((*parent.map, normalise_fr_id(match[1])))
    return labels


def _sections(document: ProofDocument, frs: set[str]) -> dict[str, tuple[int, int]]:
    sections: dict[str, tuple[int, int]] = {}
    bold = _bold_fr_labels(document)
    seen = {fr for _, _, fr in bold}  # an additional definition rules out a canonical split
    bold_ends = {start: stop for start, stop, _ in bold}
    bold_starts = sorted(bold_ends)
    headings = list(document.headings().values())
    for i, heading in enumerate(headings):
        match = _FR_LABEL.match(heading.title)
        if not match:
            continue
        fr = normalise_fr_id(match[1])
        if fr not in frs:
            continue
        if fr in seen:
            sections.pop(fr, None)  # ambiguous sections cannot prove a move
            continue
        seen.add(fr)
        if not 2 <= heading.depth <= 4:
            continue  # not a section the split tool can write
        following = headings[i + 1] if i + 1 < len(headings) else None
        stop = following.start if following else len(document.lines)
        label_index = bisect_left(bold_starts, heading.stop)
        if label_index < len(bold_starts) and bold_starts[label_index] < stop:
            label_start = bold_starts[label_index]
            if bold_ends[label_start] != label_start + 1:
                continue  # the line of the alternate anchor is ambiguous within its paragraph
            stop = label_start
        elif following and following.depth > heading.depth:
            continue  # the split tool does not assign a subsection to a criterion
        sections[fr] = (heading.stop, stop)
    return sections


def _criteria(document: ProofDocument, visible: list[str], sections: dict[str, tuple[int, int]]) -> dict[str, dict[str, tuple[str, ...]]]:
    catalog = {}
    for fr, (start, stop) in sections.items():
        try:
            catalog[fr] = split_criterion_lines(visible, document.lines, fr, start=start, stop=stop)
        except SplitError:
            continue  # a section the split tool cannot read supplies no structural proof
    return catalog


def _recorded_path(src: str, dst: str, rows: dict[str, str],
                   intermediate_is_gone: Callable[[str], bool]) -> bool:
    """All newly recorded hops keep the criterion number and leave no live copy."""
    number = src.split("/", 1)[1]
    seen = {src}
    while (target := rows.get(src)) is not None and target not in seen:
        if target.split("/", 1)[1] != number:
            return False
        if target == dst:
            return True
        if not intermediate_is_gone(target):
            return False
        seen.add(target)
        src = target
    return False


def criterion_moves(base: dict, head: dict, changed: set[str], read, *, proof_frs: set[str],
                    source_still_live: Callable[[str, tuple[str, ...]], bool]) -> tuple[dict[str, str], set[str]]:
    """Return proven moves and source units that must not be mistaken for ordinary retirements.

    Split bullet bodies prove wording; the caller's broader live inventory must also agree that the source is gone.
    The split tool appends each hop in the same spec. Historical rows cannot supply today's proof.
    A source named by a new row or copied verbatim to a new requirement still has a binding to account
    for, even when the proof is incomplete. Mere removal without either signal follows the retirement rule.
    """
    base_frs = {str(k).split("::")[-1] for k in (base.get("requirements") or {})}
    confirmed: dict[str, str] = {}
    candidates: set[str] = set()
    base_specs, head_specs = _spec_requirements(base), _spec_requirements(head)
    for path in sorted(changed & base_specs.keys() & head_specs.keys()):
        if not proof_frs & base_specs[path]:
            continue  # only a dropped binding can need proof from this document
        before, after = read(path, "base"), read(path, "head")
        if not before or not after:
            raise ReadError(f"cannot read both spec texts at {path} to compare criterion moves")
        if before == after:
            continue
        try:
            before_doc, after_doc = parse_proof(before), parse_proof(after)
        except MoveProofError as exc:
            raise ReadError(f"{path}: {exc}") from exc
        before_view, after_view = before_doc.structural_lines(), after_doc.structural_lines()
        new_sections = _sections(after_doc, head_specs[path])
        old = _criteria(before_doc, before_view, _sections(before_doc, base_specs[path]))
        new = _criteria(after_doc, after_view, new_sections)
        visible_base = "\n".join(before_view)
        old_keys = {(fr, ac) for fr, items in old.items() for ac in items}
        new_keys = {(fr, ac) for fr, items in new.items() for ac in items}
        new_bodies = {(ac, new[fr][ac]) for fr, ac in new_keys if fr not in base_frs}
        candidates.update(claimed_move_sources(after_doc) - claimed_move_sources(before_doc))
        candidates.update(f"{fr}/{ac}" for fr, ac in old_keys - new_keys if (ac, old[fr][ac]) in new_bodies)
        try:
            rows, old_rows = read_proof_map(after_doc), read_proof_map(before_doc)
        except ValueError:
            continue  # malformed or ambiguous evidence never keeps a link
        if list(rows.items())[:len(old_rows)] != list(old_rows.items()):
            continue  # not an append to the map
        proven_rows = {src: dst for src, dst in rows.items() if src not in old_rows}
        if not proven_rows:
            continue
        source_lines = after_doc.structural_lines(retain_indented=True)
        source_blocks = {fr: tuple(source_lines[start:stop]) for fr, (start, stop) in new_sections.items()}

        def intermediate_is_gone(unit: str) -> bool:
            fr, _ = unit.split("/", 1)
            return fr not in base_frs and fr in new and not source_still_live(unit, source_blocks[fr])

        for dest, source in real_moves(old_keys, new_keys, proven_rows).items():
            fr, ac = dest
            src, dst = "/".join(source), "/".join(dest)
            if (source[0] in new and fr not in base_frs
                    and int(fr[6:]) not in taken_fr_numbers(visible_base, fr[3:5])
                    and old[source[0]][source[1]] == new[fr][ac]
                    and _recorded_path(src, dst, proven_rows, intermediate_is_gone)
                    and not source_still_live(src, source_blocks[source[0]])):
                confirmed[src] = dst
    return confirmed, candidates


def bare_pairs(manifest: dict, side: str) -> set[tuple[str, str]]:
    """Distinguish an explicitly declared mark from a link implied by a criterion."""
    rows = manifest.get("bare_fr_bindings")
    if not isinstance(rows, list):
        raise ReadError(f"regenerated {side} test tags lack valid bare requirement binding evidence")
    linked = units_by_test(manifest)
    pairs = set()
    for row in rows:
        if (not isinstance(row, (list, tuple)) or len(row) != 2
                or not all(isinstance(value, str) and value.strip() for value in row)):
            raise ReadError(f"regenerated {side} test tags contain malformed bare requirement binding evidence")
        test, fr = row
        if not any(unit.split('/', 1)[0] == fr for unit in linked.get(test, ())):
            raise ReadError(f"regenerated {side} test tags contain bare requirement binding evidence "
                            "that does not match a manifest link")
        pairs.add((test, fr))
    return pairs
