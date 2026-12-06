"""The agreement rule of the drift reviewer: a card needs two independent readings that name the same theme (intent pyramid U3b).

One reading (``ac_drift_review.review_fr``) is two isolated model calls. The model's answers vary between runs (a clean requirement
flagged once in three), so ONE reading never writes a card: a second reading, a fresh pair of calls that has not seen the first, must
also say ``drift`` and name the same theme. A theme that only one reading names is dropped. The model judges (does this fit, what is
the foreign subject); code decides whether the two answers are "the same theme" (:func:`same_theme`) and whether a card follows.

Order and cost: the second reading runs only when the first says ``drift`` (a first ``consistent`` can never become a card), so a
clean requirement costs two calls and a flagged one four. ``verdict`` of the result: ``drift`` (agreed: a card), ``consistent`` (the
first reading found nothing), ``disputed`` (the second reading found nothing, or another theme: no card, evidence kept).
A reading that could not be completed makes the requirement ``not_checked``: with half the evidence nothing is written. Stdlib only.
"""

from __future__ import annotations

import re
from typing import Any

try:
    from lib.ac_drift_review import Reply, review_fr
except ModuleNotFoundError as exc:  # shared/scripts/lib itself is on sys.path (the audit's loader)
    if exc.name not in ("lib", "lib.ac_drift_review"):
        raise
    from ac_drift_review import Reply, review_fr  # type: ignore[no-redef]

__all__ = ["THEME_OVERLAP_MIN", "review_fr_agreed", "same_theme", "theme_stems"]

THEME_OVERLAP_MIN = 0.5  # share of the shorter theme's content stems that the other theme also has; set before the fresh-sample measurement, not tuned on it
_STOP = frozenset("the and for with from that this into over their about also plus its are was not use used using related behaviour behavior feature features "
                  "of on in to an at is it by as or be so no requirement requirements criteria criterion separate other another when then each both after before while which they them has have".split())
_SUFFIXES = (("ations", "at"), ("ation", "at"), ("ings", ""), ("ing", ""), ("ions", ""), ("ion", ""), ("ies", "y"), ("ied", "y"), ("ed", ""), ("es", ""), ("s", ""))


def _stem(word: str) -> str:
    """One plain suffix cut and a trailing ``e`` dropped, so word families agree: gate, gates, gating (``gat``); validate, validation (``validat``); capability, capabilities; process, processes."""
    for suffix, replacement in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3 and not (suffix == "s" and word.endswith("ss")):
            word = word[:-len(suffix)] + replacement
            break
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def theme_stems(theme: str) -> frozenset[str]:
    """The content stems of a theme text: lower case, words of 2+ letters, no filler word, a plain suffix cut off (``holds`` and ``hold`` agree)."""
    return frozenset(_stem(w) for w in re.findall(r"[a-z0-9]{2,}", theme.lower()) if w not in _STOP)


def same_theme(a: dict, b: dict) -> bool:
    """Do two validated call-2 answers (both ``drift``) name the same foreign subject? The same capability or non-goal id, or enough shared stems."""
    if a.get("cap") and a.get("cap") == b.get("cap"):
        return True
    if a.get("non_goal") and a.get("non_goal") == b.get("non_goal"):
        return True
    sa, sb = theme_stems(a.get("theme", "")), theme_stems(b.get("theme", ""))
    shared, shorter = len(sa & sb), min(len(sa), len(sb))
    return bool(shorter) and shared / shorter >= THEME_OVERLAP_MIN and (shared >= 2 or shorter < 3)   # one shared word is enough only for a very short theme


def review_fr_agreed(fr: str, catalog: dict, intent: dict, run_model: Reply, flagged: list[str] | None = None) -> dict:
    """The reading(s) of ``fr`` and what code makes of them. Never raises. Shape of ``review_fr`` plus ``passes`` (every reading, in order),
    ``agreement`` (``agreed``, ``first_pass_consistent``, ``second_pass_consistent``, ``themes_differ``, ``not_checked``) and, when agreed,
    ``second_theme`` (the other reading's wording; ``theme``, ``kind``, ``cap`` and ``reason`` are the first reading's)."""
    first = review_fr(fr, catalog, intent, run_model, flagged)
    passes: list[dict[str, Any]] = [first]
    out: dict[str, Any] = {**first, "passes": passes}
    if first["status"] != "checked":
        return {**out, "agreement": "not_checked"}
    if first["verdict"] != "drift":
        return {**out, "agreement": "first_pass_consistent"}
    second = review_fr(fr, catalog, intent, run_model, flagged)
    passes.append(second)
    out["calls"] = first["calls"] + second["calls"]
    if second["status"] != "checked":
        return {**out, "status": "not_checked", "verdict": None, "agreement": "not_checked", "reason": f"second reading: {second['reason']}"}
    if second["verdict"] != "drift":
        return {**out, "verdict": "disputed", "agreement": "second_pass_consistent"}
    if not same_theme(first, second):
        return {**out, "verdict": "disputed", "agreement": "themes_differ", "second_theme": second["theme"]}
    return {**out, "agreement": "agreed", "second_theme": second["theme"]}
