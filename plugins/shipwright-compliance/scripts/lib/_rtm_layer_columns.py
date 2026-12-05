"""Per-FR layer-coverage lookup behind the RTM status (traceability TT2; the glyph columns are gone, U6a1).

``rtm_generator.py`` is a grandfathered file at its anti-ratchet cap, so the manifest-
driven layer-coverage logic lives here (Spec §5 / AC1). Reads the committed
test-traceability manifest (TT1 — derived / RTM-visibility only, R3) and renders a
coverage-at-layer glyph (``ok`` / ``MISSING`` / ``n/a`` / ``?`` / ``—``) per FR.

Rows are matched to a manifest **node** by the namespaced key ``namespace::FR-id``, where
the namespace derives from the FR id itself (manifest v3) — the row's split DIRECTORY is no
longer part of the lookup, so renaming a split cannot make every RTM row miss. That
resolves the correct *node*, but the node's coverage VALUE may itself be fanned: the frozen
un-namespaced ``@FR-XX.YY`` grammar carries no namespace, so a bare tag is filed into every
node sharing that display id (incl. a ``removed`` occurrence). A display id shared across
namespaces is therefore **ambiguous**, and its ``ok`` is rendered ``?`` (not credited) —
mirroring the ``D-layer`` detective, which fail-closes the identical value as
``ambiguous_fanout``. The two must never disagree (RTM green while the gate flags it). The
false-red remedy (namespaced / per-split tags) is deferred to TT5; here we only avoid the
false-green.

Under v3 two specs cannot both reach the manifest with one display id: the collector
fails closed on a duplicate FR id rather than dropping a node (see
``_test_links_requirements``). Node-counting therefore still sees every share that can
legally appear here, plus a hand-edited node whose ``id`` disagrees with its key.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_MANIFEST_REL = ".shipwright/compliance/test-traceability.json"
_SCHEMA_VERSION = 4
_LAYERS = ("unit", "integration", "e2e")
# Canonical id shape, used to slice the key namespace out of the id (v3).
_CANONICAL_FR_RE = re.compile(r"^FR-\d{2}\.\d{2}$")
_WORST = ("MISSING", "n/a", "ok")


class LayerIndex:
    """Namespaced + display-id lookup of per-layer coverage glyphs, plus collision ids."""

    __slots__ = ("by_key", "collisions", "tagged", "failing", "unknown")

    def __init__(self, by_key: dict, collisions: set, tagged: dict | None = None,
                 failing: dict | None = None, unknown: dict | None = None) -> None:
        self.by_key = by_key            # "split::FR-id" -> {layer: glyph}
        self.collisions = collisions    # display ids shared by >=2 nodes (active or removed)
        self.tagged = tagged or {}      # node key -> layers that have at least one tagged test link
        self.failing = failing or {}    # node key -> layers with a link whose recorded run FAILED
        self.unknown = unknown or {}    # node key -> layers whose coverage value is present but unrecognised


def _key_for_id(fr_id: str) -> str:
    """The v3 manifest key for ``fr_id`` — ``<group digits>::<id>``.

    A deliberate local copy of ``requirement_model.key_for_id``: this module is kept
    dependency-light (json + re + pathlib) because it is imported by ``rtm_generator``,
    and reaching the shared lib from ``scripts.lib`` needs the ADR-045 loader dance.
    ``test_rtm_layer_columns`` drift-pins the copy against the shared original, so the
    two cannot diverge silently. Returns "" for a non-canonical id (no derivable key)
    -- the caller then falls through to the by-id lookup rather than inventing one."""
    if not _CANONICAL_FR_RE.match(fr_id):
        return ""
    return f"{fr_id[3:5]}::{fr_id}"


def load_layer_index(project_root: Path) -> LayerIndex:
    """Build the layer index from the committed v4 manifest (empty on absence)."""
    by_key: dict[str, dict[str, str]] = {}
    seen: dict[str, int] = {}
    tagged: dict[str, set] = {}
    failing: dict[str, set] = {}
    unknown: dict[str, set] = {}
    path = Path(project_root) / _MANIFEST_REL
    if not path.exists():
        return LayerIndex(by_key, set())
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return LayerIndex(by_key, set())
    # Exactly-v4, mirroring the previous exactly-v3 strictness: a stale v3 manifest
    # renders "—" (absent) until the next regen rather than being read with v3 key
    # semantics against v4 lookups. v4's own key form is unchanged from v3 (only the
    # `acs` addition this module never reads), so this guard is version-hygiene, not
    # a real semantic mismatch risk today — kept exact anyway per the v2->v3 precedent.
    if not isinstance(data, dict) or data.get("schema_version") != _SCHEMA_VERSION:
        return LayerIndex(by_key, set())
    reqs = data.get("requirements")
    if not isinstance(reqs, dict):
        return LayerIndex(by_key, set())
    for key, node in reqs.items():
        if not isinstance(node, dict):
            continue
        disp = node.get("id")
        if isinstance(disp, str):
            seen[disp] = seen.get(disp, 0) + 1  # count active AND removed (ambiguity)
        coverage = node.get("coverage") or {}
        by_key[key] = {l: coverage[l] for l in _LAYERS if coverage.get(l) in _WORST}
        unknown[key] = {l for l in _LAYERS if l in coverage and coverage[l] not in _WORST}
        links = node.get("tests") if isinstance(node.get("tests"), dict) else {}
        tagged[key] = {l for l in _LAYERS if links.get(l)}
        failing[key] = {l for l in _LAYERS for t in links.get(l) or []
                        if isinstance(t, dict) and t.get("executed") == "fail"}
    collisions = {i for i, n in seen.items() if n > 1}
    return LayerIndex(by_key, collisions, tagged, failing, unknown)


def layer_problems(index: LayerIndex, fr_id: str) -> tuple[list[str], list[str]]:
    """``(layers with no tagged test, layers whose recorded run failed)`` for a REQUIRED layer.

    A layer reads ``MISSING`` both when no test is tagged to the FR at it and when tagged
    tests exist but no executed-passing result was recorded (the committed manifest is
    generated without a test run). Only the first is a gap in the traceability itself, so
    the RTM status names it; a recorded failure is named separately. Empty for an FR the
    manifest does not know, and for an ambiguous (colliding) id: nothing is claimed about
    either, the same rule as ``layer_states``.
    """
    key = _key_for_id(fr_id)
    cells = index.by_key.get(key)
    if cells is None or fr_id in index.collisions:
        return [], []
    untagged = [l for l in _LAYERS if cells.get(l) == "MISSING" and l not in index.tagged.get(key, ())]
    failed = [l for l in _LAYERS if cells.get(l) == "MISSING" and l in index.failing.get(key, ())]
    return untagged, failed


def layer_states(index: LayerIndex, fr_id: str) -> dict[str, str]:
    """``{layer: plain word}`` per layer, consistent with the RTM status (``layer_problems``).

    ``ok`` a passing test is recorded; ``failed`` a recorded run failed; ``tagged, not run`` tests are
    tagged but no result is recorded (NOT a gap, exactly as the RTM reads it); ``none tagged`` a required
    layer without a tagged test; ``n/a`` the layer is not required. A layer whose coverage value is present
    but unrecognised is left out (unknown). ``{}`` when the manifest does not know the FR or the id is
    ambiguous (callers render an em dash)."""
    key = _key_for_id(fr_id)
    cells = index.by_key.get(key)
    if cells is None or fr_id in index.collisions:
        return {}
    out = {}
    for layer in _LAYERS:
        glyph = cells.get(layer)
        if layer in index.unknown.get(key, ()):
            continue
        if glyph is None or glyph == "n/a":
            out[layer] = "n/a"
        elif glyph == "ok":
            out[layer] = "ok"
        elif layer in index.failing.get(key, ()):
            out[layer] = "failed"
        elif layer in index.tagged.get(key, ()):
            out[layer] = "tagged, not run"
        else:
            out[layer] = "none tagged"
    return out


__all__ = ["LayerIndex", "layer_states", "layer_problems", "load_layer_index"]
