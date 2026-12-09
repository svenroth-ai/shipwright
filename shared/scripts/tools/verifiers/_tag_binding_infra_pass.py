"""The declared-class pass of the test-tag gate: which tests of a diff are legitimately classed "proves no requirement".

A test declares a class marker - Python ``@pytest.mark.covers_none("<class>")``, TS/JS ``// @covers-none <class>``
(grammar: ``lib/test_class_marks.py``; reader: :mod:`._tag_binding_infra`); this pass decides whether the
declaration is HONOURED. It judges every test of a changed file that carries one, not only
the ones the gate would have flagged, so a tagged test, a legacy test and a new test meet one rule:

* the file is named EXACTLY in the repo catalog (``.shipwright/config/shipwright_test_classes.json``) as it stood at
  the merge-base - an entry added in the same diff grants nothing: the marker is ignored, the test keeps its
  ``untagged-added`` finding and a warning says why (a warning alone never satisfies the gate) - and the catalog
  was readable. On the one change that introduces the new path the legacy ``shared/config/infra_test_paths.json``
  of the merge-base is the base; afterwards that file is not consulted;
* every class is SHIPPED (``shared/config/test_classes.json``, read from the plugin root), its rule can be
  evaluated for the test's language, and the catalog allows it for that file;
* every same-named declaration carries the same single valid class and no requirement tag anywhere in reach;
* a test that was requirement-tagged at base (same id, or moved with the same normalised body) is a stand-in
  CORRECTION: both its paths are in the catalog and every requirement / criterion it carried keeps another
  linked test at head - a correction never quietly drops the last proof of anything. It WARNs naming the tag.

No git; the caller hands in ``read`` and the two manifests' links (the only file read here is the shipped
vocabulary, when the caller passes none).
"""

from __future__ import annotations

from typing import Callable, NamedTuple

from lib.test_class_marks import language_of, load_vocabulary, refusal, rule_failure

from ._tag_binding_catalog import (  # noqa: F401 - re-exported: the gate and tests import the catalog from here
    CATALOG_PATH, LEGACY_CATALOG_PATH, Catalog, CatalogError, parse_catalog, select_catalog_text)
from ._tag_binding_infra import class_marks
from ._tag_binding_ts import unattached_markers

__all__ = ["CATALOG_PATH", "LEGACY_CATALOG_PATH", "Catalog", "CatalogError", "InfraResult", "apply_infra", "classify",
           "parse_catalog", "select_catalog_text", "uncovered", "units_by_test"]

Reader = Callable[[str, str], "str | None"]
Digests = Callable[[str, str], "tuple | None"]  # (test id, side) -> body digests
#: Findings a judged ``covers_none`` declaration supersedes (valid: the test is infrastructure; invalid: ``bad-infra-class``).
_SUPERSEDED = frozenset({"untagged-added", "untagged-modified", "tag-removed", "ambiguous-name"})
_NEXT_STEP = f"add its exact path to {CATALOG_PATH} in its own earlier merge"


class InfraResult(NamedTuple):
    classed: set[str]
    bad: list[tuple[str, str]]  # (test id, why)
    warnings: list[str]
    origins: dict[str, str]     # classed test id -> the tagged base id it was reclassified from
    refused: set[str]           # tagged base ids whose reclassification was refused (a bad-infra-class finding exists)


def units_by_test(manifest: dict) -> dict[str, set[str]]:
    """Test id -> the requirement (``FR``) and criterion (``FR/AC``) units a manifest links it to."""
    out: dict[str, set[str]] = {}
    for key, node in (manifest.get("requirements") or {}).items():
        if not isinstance(node, dict):
            continue
        fr = str(key).split("::")[-1]
        groups = [(fr, list((node.get("tests") or {}).values()))]
        for ac, ac_node in (node.get("acs") or {}).items():
            if isinstance(ac_node, dict):
                groups.append((f"{fr}/{ac}", list((ac_node.get("tests") or {}).values())))
        for unit, lists in groups:
            for links in lists:
                for link in links or []:
                    if isinstance(link, dict):
                        out.setdefault(str(link.get("id") or link.get("path") or ""), set()).add(unit)
    return out


def uncovered(units, live: dict[str, set[str]], exclude=frozenset()) -> list[str]:
    """Of ``units`` (requirement ``FR`` / criterion ``FR/AC``), those no test of ``live`` (test id -> units) outside
    ``exclude`` is linked to: the ONE 'no other linked test' rule of the correction, the quiet-loss refusal and the
    lost-link coverage check."""
    others = {u for t, us in live.items() if t not in exclude for u in us}
    return sorted(u for u in units if u not in others)


def _norm(path: str) -> str:
    return path.replace("\\", "/")


def _not_granted(path: str, head_catalog) -> str:
    if _norm(path) in (head_catalog or frozenset()):
        return (f"{path}: its catalog entry is new in this change and grants nothing (only the catalog as it stood "
                f"at the merge-base counts) - its tests stay unclassed; {_NEXT_STEP}, then declare the class")
    return (f"{path}: declares a class but is not in {CATALOG_PATH} at the merge-base - its tests stay unclassed; "
            f"{_NEXT_STEP}")


def _class_refusal(infos, path: str, catalog, vocab) -> str | None:
    allowed = getattr(catalog, "allowed", {}).get(_norm(path))
    for info in infos:
        for label in sorted(info.labels):
            why = refusal(label, vocab)
            if why is None and allowed is not None and label not in allowed:
                why = f"class {label!r} is not allowed for {path} in {CATALOG_PATH} (allowed: {', '.join(sorted(allowed))})"
            why = why or rule_failure(label, vocab, info)
            if why:
                return why
    return None


def _verdict(path: str, name: str, read: Reader, catalog: frozenset[str] | None, vocab: dict[str, str],
             is_new: bool = False, linked: set[str] | None = None, head_catalog=frozenset(),
             warnings: list[str] | None = None) -> tuple[str | None, bool]:
    """``(why not, declared)`` for one test: ``None`` = the declaration is valid at head. A WELL-FORMED declaration of
    a shipped class in a file the merge-base catalog does not name is IGNORED (``declared`` False, a warning says why):
    the test keeps whatever finding it had. A requirement tag beside it, a malformed marker and an unknown or
    unevaluable class are refused either way."""
    text = read(path, "head")
    infos = class_marks(text, path, name) if text else None
    if not infos or not any(i.declared for i in infos):
        return None, False
    if catalog is None:
        return "the declared-class catalog could not be read at the merge-base, so nothing can be granted", True
    if linked or any(i.has_covers for i in infos):
        shown = f"the manifest links it to {', '.join(sorted(linked))}: " if linked else "carries a requirement tag as well as a class marker: "
        return shown + "a test proves a requirement or none, not both", True
    for info in infos:  # grammar and class vocabulary are judged whether or not the file is catalogued
        if info.bad:
            return "; ".join(info.bad), True
    why = next((refusal(label, vocab) for info in infos for label in sorted(info.labels) if refusal(label, vocab)), None)
    if why:
        return why, True
    if _norm(path) not in catalog:
        note = _not_granted(path, head_catalog)
        if warnings is not None and note not in warnings:
            warnings.append(note)
        return None, False
    why = _class_refusal(infos, path, catalog, vocab)
    if why:
        return why, True
    if is_new and not all(i.direct for i in infos):
        return ("a test added after the file's module-level covers_none needs its own @pytest.mark.covers_none - "
                "the module-level declaration only classes the tests already there"), True
    if not all(i.declared and len(i.labels) == 1 for i in infos) or len({i.labels for i in infos}) != 1:
        return f"{len(infos)} tests share this name and not all carry the same single valid class marker", True
    return None, True


def _claim_origin(vanished: dict[str, list[str]], digests: tuple, name: str) -> str | None:
    """The tagged base test this one moved from: same body digest, a same-named one preferred, each used once."""
    for digest in digests:
        pool = vanished.get(digest) or []
        if pool:
            pick = next((o for o in pool if o.partition("::")[2] == name), pool[0])
            pool.remove(pick)
            return pick
    return None


def classify(
    ids: list[str], read: Reader, digests: Digests, catalog: frozenset[str] | None,
    base_units: dict[str, set[str]], head_units: dict[str, set[str]],
    head_ids: set[str], changed: set[str], is_test_id: Callable[[str], bool],
    vocab: dict[str, str] | None = None, head_catalog=frozenset(),
) -> InfraResult:
    vocab = vocab if vocab is not None else load_vocabulary()
    res = InfraResult(set(), [], [], {}, set())
    gone = [o for o in sorted(base_units) if o not in head_ids and is_test_id(o) and o.split("::", 1)[0] in changed]
    vanished: dict[str, list[str]] = {}  # digest -> tagged base ids gone at head, to find a move
    for old in gone:
        for d in digests(old, "base") or ():
            vanished.setdefault(d, []).append(old)
    live = {t: u for t, u in head_units.items() if is_test_id(t)}  # a fixture tree never keeps a requirement
    for test in ids:
        path, _, name = test.partition("::")
        why, declared = _verdict(path, name, read, catalog, vocab, not (digests(test, "base") or ()),
                                 head_units.get(test), head_catalog, res.warnings)
        if not declared:
            continue
        # only a test of a changed file can be a moved one: a test in an untouched file cannot take a deleted test's origin
        origin = test if test in base_units else (
            _claim_origin(vanished, digests(test, "head") or (), name) if path in changed else None)
        if why is None and origin is not None:
            why = _correction(test, origin, catalog, base_units, live, res.warnings)
        if why is None:
            res.classed.add(test)
            if origin is not None:
                res.origins[test] = origin
        else:
            res.bad.append((test, why))
            res.refused.add(origin or "")
    _refuse_quiet_loss(res, gone, base_units, live,
                       lambda t: _declared_at_base(read, t) and _norm(t.split("::", 1)[0]) in (catalog or frozenset()))
    return res


def _declared_at_base(read: Reader, test: str) -> bool:
    path, _, name = test.partition("::")
    text = read(path, "base")
    infos = class_marks(text, path, name) if text else None
    return bool(infos) and all(i.declared for i in infos)


def _refuse_quiet_loss(res: InfraResult, gone: list[str], base_units: dict[str, set[str]],
                       live: dict[str, set[str]], was_infra: Callable[[str], bool]) -> None:
    """Whatever the identity matching found: when a requirement-tagged test vanished and its requirement or
    criterion has no linked test left, no infrastructure class may be granted in the same change - a renamed
    stand-in must not slip the correction rule. Retire the test in a change of its own."""
    fresh = sorted(t for t in res.classed if not was_infra(t))  # an already honoured test changed nothing
    if not fresh:
        return
    lost = uncovered({u for o in gone for u in base_units[o]}, live)
    if lost:
        res.warnings[:] = [w for w in res.warnings if not any(w.startswith(f"{t} drops") for t in fresh)]
        why = (f"a requirement-tagged test vanished and {', '.join(lost)} has no linked test left; do not "
               "reclassify tests in the same change - tag a real test for it, or retire the old one in its own change")
        res.bad.extend((t, why) for t in fresh)
        res.classed.difference_update(fresh)
        for t in fresh:
            res.origins.pop(t, None)


def _correction(test: str, origin: str, catalog, base_units, live, warnings: list[str]) -> str | None:
    """Why a stand-in correction is refused, ``None`` when it holds (and WARN naming the dropped tag)."""
    if _norm(origin.split("::", 1)[0]) not in (catalog or frozenset()):
        return f"{origin} was requirement-tagged outside the infrastructure-test catalog; it cannot be reclassified"
    carried = base_units.get(origin, set())
    lost = uncovered(carried, live, {test, origin})
    if lost:
        return (f"reclassifying it would leave {', '.join(lost)} with no other linked test - tag a real "
                "test for it first, or keep the stand-in tag")
    warnings.append(f"{test} drops stand-in tag {', '.join(sorted(carried)) or '(none)'} (reclassified as infrastructure)")
    return None


def apply_infra(v, base: dict, head: dict, head_ids: set[str], changed: set[str], read: Reader, digests: Digests,
                catalog: frozenset[str] | None, is_test_id, split, vocab: dict[str, str] | None = None,
                head_catalog=frozenset()) -> None:
    """Judge every test (Python, TypeScript, JavaScript) of a changed file that declares a class and fold the
    verdict into ``v`` (a ``TagVerdict``). Runs BEFORE the exemption loop, so a classed test never needs an
    exemption. ``head_catalog`` (the catalog at head) only explains why an entry added in this change did not apply."""
    ids = sorted(t for t in head_ids if is_test_id(t) and split(t)[1] and split(t)[0] in changed
                 and language_of(split(t)[0]))
    res = classify(ids, read, digests, catalog, units_by_test(base), units_by_test(head), head_ids, changed,
                   is_test_id, vocab, head_catalog)
    for path in sorted(p for p in changed if language_of(p) not in (None, "python")):
        text = read(path, "head")
        v.warnings += [f"{path}:{n}: class marker next to no test declaration - it classes nothing"
                       for n in (unattached_markers(text) if text else [])]
    decided = res.classed | {t for t, _ in res.bad}
    v.findings = [f for f in v.findings if not (f[1] in decided and f[0] in _SUPERSEDED)]
    v.findings += [("bad-infra-class", t, why) for t, why in res.bad]
    v.infra, v.warnings = res.classed, v.warnings + res.warnings
    v.infra_origins = set(res.origins.values()) | (res.refused - {""})
    v.touched -= res.classed
