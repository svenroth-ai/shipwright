"""The lost-link pass of the test-tag gate: every (test, requirement) link a change takes away is accounted for.

``_tag_binding_core`` only saw a tag go when the test became UNTAGGED. A swap of FR-A for FR-B, one of two tags
dropped, a deleted test: silent. This pass compares the links of the two regenerated manifests and reports
every ``(test, requirement)`` pair present at the merge-base and absent at head as a LOST LINK, written
``<file>::<test>::FR-xx.yy``. Findings (all hard):

* ``lost-link``           the link is neither MOVED nor accepted. Accepted = the F5c entry carries a ``tag-misfit``
                          exemption for exactly that line AND the code-reviewer recorded ``accept`` for it
                          (``lib.misfit_records``); a missing verdict, a ``refuse`` or a conflicting record fails;
* ``lost-link-uncovered`` a requirement or criterion the lost link carried has no OTHER linked test at head and the
                          change does not record it as deliberately uncovered (operator record);
* ``lost-link-share``     lost links / all eligible merge-base links exceeds ``tag_binding.lost_link_share_max`` of
                          ``shared/config/conventions.json`` and no operator record accepts it;
* ``bad-misfit-record``   a present verdict or operator record that was not honoured (wrong commit, wrong source,
                          conflict, malformed).

Moved = the lost link has a DISTINCT head link: a test that did not exist at base, whose normalised body equals the
base test's, tagged with the same requirement and at least the same criteria. A renamed function or moved file is
matched by that body rule only; a deleted test, or a test whose body changed, has no move and counts its links as
lost. A move is one-to-one: a head link pays for one lost link, and a lost link needs its own. A link of a test the
infrastructure pass reclassified is REPORTED and counted in the share (``_tag_binding_infra_pass`` judges it under
its own correction rule, so it raises no finding here). Not counted: a link of a test file the diff did not touch,
and a link to a requirement that no longer exists at head (the removal gate owns retirements).

Coverage is checked at requirement level and at criterion level. Pure: no git, no filesystem.
"""

from __future__ import annotations

import sys
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

# ADR-045: this module's own bootstrap (same four lines as ``_keystone_criteria``), never the package ``__init__``'s side effect
_SHARED_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from lib import fr_criteria  # noqa: E402
from lib._ac_markers import AcIdentityError, parse_marker  # noqa: E402

from ._keystone_base_manifest import ReadError  # noqa: E402
from ._tag_binding_criterion_moves import bare_pairs, criterion_moves
from ._tag_binding_infra_pass import uncovered, units_by_test

__all__ = ["apply_lost_links", "lost_link_lines", "pairs"]

_MISFIT = "tag-misfit"  # == lib.misfit_records.MISFIT (not imported: this layer needs no sys.path of its own)
_UNCOVERED = "deliberately-uncovered"
_SHARE = "lost-link-share"
Pair = tuple[str, str]  # (test id, requirement id)


def pairs(manifest: dict, is_test_id: Callable[[str], bool]) -> dict[Pair, frozenset[str]]:
    """``(test, FR) -> the criterion units (FR/ACnn) that test carries under that FR``."""
    out: dict[Pair, frozenset[str]] = {}
    for test, units in units_by_test(manifest).items():
        if not test or not is_test_id(test):
            continue
        for fr in {u.split("/", 1)[0] for u in units}:
            out[(test, fr)] = frozenset(u for u in units if u.startswith(fr + "/"))
    return out


def _spec_criteria(text: str, fr: str) -> set[str]:
    """The criterion ids ``[ACnn]`` a spec writes for ``fr`` (a criterion with no test is in no manifest).

    Reads the shape ``/shipwright-project`` writes: a heading at any level OR a bold ``**FR-xx.yy: Name**`` label, a
    block ending at the next heading of its level or higher (``## AC-Move-Map``, ``## Provenance``), every block of a
    requirement named twice pooled. Raises ``ReadError`` on a marker that cannot be trusted (fail closed)."""
    target = fr_criteria.normalise_fr_id(fr)
    return {ac for anchored, block in fr_criteria.iter_anchored_blocks(text)
            if anchored == target for ac in _block_criterion_ids(fr, block)}


def _block_criterion_ids(fr: str, block: list[str]) -> set[str]:
    found: set[str] = set()
    try:
        for crit in fr_criteria.block_criteria(block, strict=False, strip_ac_marker=False):
            num, _rest = parse_marker(crit, fr_id=fr)
            if num is not None:
                found.add(f"AC{num:02d}")
    except AcIdentityError as exc:
        raise ReadError(f"the acceptance-criteria markers of {fr} are not trustworthy: {exc}") from exc
    return found


def _live_units(head: dict, read) -> set[str]:
    """Read live tags and criteria from the original specification."""
    units: set[str] = set()
    active_specs: dict[str, str] = {}
    for key, node in (head.get("requirements") or {}).items():
        fr = str(key).split("::")[-1]
        if not isinstance(node, dict) or node.get("status") == "removed":
            continue
        crits = set(node.get("acs") or {})
        if node.get("spec_path"):
            path = str(node["spec_path"])
            if path not in active_specs:
                spec = read(path, "head")
                if spec is None or not spec.strip():
                    raise ReadError(f"the head spec {path} is absent or empty, so the live criteria are unknown")
                active_specs[path] = spec
            crits |= _spec_criteria(active_specs[path], fr)
        units |= {fr, *(f"{fr}/{ac}" for ac in crits)}
    return units


def _moved(lost: Pair, crits: frozenset[str], head_pairs: dict[Pair, frozenset[str]], base_ids: set[str],
           digests: Callable[[str, str], "tuple | None"], claimed: set[Pair], retired: set[str],
           *, bare_targets: set[Pair] | None = None) -> bool:
    """One lost link pairs with ONE distinct head link, and a head link pays for one move only. A criterion the head
    spec no longer writes (``retired``) need not be kept: it is no loss, as in the criterion-drop rule."""
    crits = crits - retired
    before = set(digests(lost[0], "base") or ())
    if not before:
        return False
    for (test, fr), head_crits in head_pairs.items():
        if fr != lost[1] or test == lost[0] or test in base_ids or (test, fr) in claimed or not crits <= head_crits:
            continue
        if bare_targets is not None and (test, fr) not in bare_targets:
            continue  # a criterion-implied pair cannot replace an independently declared link
        if before & set(digests(test, "head") or ()):
            claimed.add((test, fr))
            return True
    return False


def lost_link_lines(lost: list[tuple[str, str]]) -> list[str]:
    return [f"{t}::{fr}" for t, fr in lost]


def apply_lost_links(v, base: dict, head: dict, base_ids: set[str], changed: set[str], read, digests,
                     is_test_id: Callable[[str], bool], split, exemptions: list[dict], records,
                     share_max: float) -> None:
    """Fold the lost-link verdict into ``v`` (a ``TagVerdict``): findings, warnings and ``v.lost``."""
    base_pairs, head_pairs = pairs(base, is_test_id), pairs(head, is_test_id)
    live = _live_units(head, read)

    tagged_criteria = {f"{key.split('::')[-1]}/{ac}" for key, node in (head.get("requirements") or {}).items()
                       if isinstance(node, dict) and node.get("status") != "removed" for ac in (node.get("acs") or {})}

    @cache
    def criteria_in_source(fr: str, block: tuple[str, ...]) -> set[str]:
        return _block_criterion_ids(fr, list(block))

    def source_still_live(src: str, block: tuple[str, ...]) -> bool:
        fr, ac = src.split("/", 1)
        return src in tagged_criteria or ac in criteria_in_source(fr, block)

    dropped_criteria = {unit for pair, criteria in base_pairs.items() if split(pair[0])[0] in changed
                        for unit in criteria - head_pairs.get(pair, frozenset())}
    proof_frs = {unit.split("/", 1)[0] for unit in dropped_criteria}
    has_bare_evidence = "bare_fr_bindings" in base and "bare_fr_bindings" in head
    bare_before, bare_after = (bare_pairs(base), bare_pairs(head)) if has_bare_evidence else (set(), set())
    # A criterion-only rename target may also need a split check for an explicit FR loss.
    implied_rename_frs = {fr for test, fr in head_pairs.keys() - bare_after if test not in base_ids}
    proof_frs.update(fr for test, fr in bare_before - head_pairs.keys()
                     if fr in implied_rename_frs and split(test)[0] in changed)
    moves, split_sources = criterion_moves(base, head, changed, read, proof_frs=proof_frs,
                                           source_still_live=source_still_live)
    checkable = live | split_sources
    # A claim keeps a dropped criterion checkable, but only proof changes rename rules.
    split_frs = {u.split("/", 1)[0] for u in moves}
    if split_sources and not has_bare_evidence:
        bare_before, bare_after = bare_pairs(base), bare_pairs(head)  # refuses incomplete evidence
    # Retired criteria are free only if the head spec no longer writes them and they were not moved.
    spec_frs = {str(k).split("::")[-1] for k, n in (head.get("requirements") or {}).items()
                if isinstance(n, dict) and n.get("spec_path")}
    retired = {u for crits in base_pairs.values() for u in crits if u.split("/", 1)[0] in spec_frs and u not in checkable}
    skip = v.infra | v.infra_origins
    claimed: set[Pair] = set()
    lost: list[tuple[str, str]] = []
    infra_lost: list[tuple[str, str]] = []  # judged by the infra pass; reported and counted, never a finding here
    crit_loss: list[tuple[str, str]] = []  # (test, criterion unit) dropped while the requirement link stays
    carried: dict[Pair, frozenset[str]] = {}
    weight = 0  # numerator: a lost pair is 1 plus the live criterion tags it carried (the denominator's unit)
    for (test, fr), crits in sorted(base_pairs.items()):
        if split(test)[0] not in changed:
            continue
        if test in skip and (test, fr) not in head_pairs:
            infra_lost.append((test, fr))
            weight += 1 + len(crits & checkable)
            continue
        pair = (test, fr)
        conserved = {u for u in crits if u in moves
                     and moves[u] in head_pairs.get((test, moves[u].split("/", 1)[0]), ())}
        remaining = crits - conserved
        if pair in head_pairs:
            dropped = sorted((remaining - head_pairs[pair]) & checkable)
            crit_loss += [(test, u) for u in dropped]
            weight += len(dropped)
            if pair not in bare_before or pair in bare_after:
                continue
            remaining = frozenset()  # only the independent bare FR is lost; criteria were judged above
        else:
            bare_targets = bare_after if fr in split_frs and pair in bare_before else None
            if fr not in live or _moved(pair, crits, head_pairs, base_ids, digests, claimed, retired,
                                        bare_targets=bare_targets):
                continue
            if conserved and not remaining and pair not in bare_before:
                continue  # every criterion implying this link followed its move; retirement alone does not pay for it
        lost.append(pair)
        carried[pair] = remaining
        weight += 1 + len(remaining & checkable)
    lines = lost_link_lines(lost)
    crit_lines = [f"{t}::{u}" for t, u in crit_loss]  # a dropped criterion tag is a lost link of its own
    v.lost = sorted(lines + lost_link_lines(infra_lost) + crit_lines)
    records = records or SimpleNamespace(verdicts={}, operator=frozenset(), problems=[])
    v.operator_seen = sorted(f"{code}={scope}" for code, scope in records.operator)
    for problem in records.problems:
        v.findings.append(("bad-misfit-record", "reviews.json", problem))
    misfit = {str(i.get("scope", "")).replace("\\", "/") for i in exemptions
              if i.get("kind") == "test_exemption" and i.get("reason_code") == _MISFIT}
    accepted: set[str] = set()
    muted: set[Pair] = set()
    reported = {t for k, t, _w in v.findings if k in ("bad-infra-class", "tag-removed")}  # own finding
    for test, line in [*((t, f"{t}::{fr}") for t, fr in lost), *((t, f"{t}::{u}") for t, u in crit_loss)]:
        verdict = records.verdicts.get(line)
        if line not in misfit and test in reported:
            muted.update(p for p in lost if p[0] == test)
            continue
        if line not in misfit:
            v.findings.append(("lost-link", line, "a tag this test carried at the merge-base is gone and nothing records "
                               "why: move it (same body, new id), or record a `tag-misfit` exemption for this line "
                               "plus the code-reviewer's verdict"))
        elif verdict == "accept":
            accepted.add(line)
        elif verdict == "refuse":
            v.findings.append(("lost-link", line, "the code-reviewer refused this tag-misfit: restore the tag"))
        else:
            v.findings.append(("lost-link", line, "tag-misfit has no code-reviewer verdict (record_misfit_pass.py verdict; re-recording the code row "
                               "replaces its misfit_verdicts, so take them from the reviewer's new reply)"))
    v.warnings += [f"tag-misfit for {s} matches no lost link (unused)" for s in sorted(misfit - set(lines) - set(crit_lines))]
    done = {t for t, _ in lost if all(f"{t}::{fr}" in accepted for tt, fr in lost if tt == t)}
    v.findings = [f for f in v.findings if not (f[0] == "tag-removed" and f[1] in done)]
    _coverage(v, [p for p in lost if p not in muted], carried, crit_loss, head_pairs, live, records, moves)
    # ONE unit: a link is a (test, requirement) pair OR a (test, criterion) tag. Denominator = every eligible merge-base
    # pair of a real test plus every criterion tag those pairs carried; numerator = every lost pair with the live criterion
    # tags it carried (deleted, swapped and reclassified tests included) plus every criterion drop (counted BEFORE any approval)
    eligible = len(base_pairs) + sum(len(c) for c in base_pairs.values())
    count = weight
    if count and eligible and count / eligible > share_max and (_SHARE, "change") not in records.operator:
        v.findings.append(("lost-link-share", "change", f"{count} of {eligible} merge-base links are lost "
                           f"({100 * count / eligible:.1f}% > {100 * share_max:.1f}%): the operator must record "
                           "the decision (record_misfit_pass.py operator --decision lost-link-share=change)"))


def _coverage(v, lost, carried, crit_loss, head_pairs, live: set[str], records, moves: dict[str, str]) -> None:
    """The infra pass's own ``uncovered`` rule, applied to every unit a lost link or a dropped criterion carried."""
    head_units: dict[str, set[str]] = {}
    for (test, fr), crits in head_pairs.items():
        head_units.setdefault(test, set()).update({fr, *crits})
    wanted: dict[str, set[str]] = {}  # unit -> the tests that lost it
    for (test, fr) in lost:
        for unit in (fr, *carried[(test, fr)]):
            wanted.setdefault(moves.get(unit, unit), set()).add(test)
    for test, unit in crit_loss:
        wanted.setdefault(moves.get(unit, unit), set()).add(test)
    for unit in sorted(wanted):
        if unit not in live or (_UNCOVERED, unit) in records.operator:
            continue
        if not uncovered({unit}, head_units, wanted[unit]):
            continue
        v.findings.append(("lost-link-uncovered", unit, f"no other test is linked to {unit} at head: tag a real test for "
                           "it, or the operator records it as deliberately uncovered "
                           f"(record_misfit_pass.py operator --decision {_UNCOVERED}={unit})"))
