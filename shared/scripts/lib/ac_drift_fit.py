"""D2 - does one acceptance criterion fit its own requirement, or another one? (intent pyramid U3a; sweep-only.)

Brief section 5, layer D2. For every criterion: TF-IDF fit to its own FR (name + description + the OTHER criteria; the criterion
itself never counts toward its own profile) against every other FR, against the capability (CAP) sentences, plus hits on the
non-goal sentences. Kinds, each with its evidence, never a verdict:

* ``other_fr``  - another FR's profile is at least ``other_fr_margin`` times closer and at least ``other_fr_min`` close;
* ``other_cap`` - the nearest CAP sentence is not the criterion's own CAP (``fr_caps``), at least ``other_cap_min`` close and
  ``other_cap_margin`` times closer than the own CAP. Needs ``caps`` and ``fr_caps``; without them it is "not applicable";
* ``non_goal``  - the criterion shares at least ``non_goal_min_terms`` content words with a non-goal sentence.

CAP sentences and non-goals come from ``intent.md`` (or a fixture); a repo without one passes none and gets the ``other_fr`` part
only. Thresholds: ``config/ac_drift.json`` (``d2``). **Sweep-only until U3a's held-out per-criterion precision is accepted** (U3c
wires it into iterate); :func:`precision_recall` is the measure. Stdlib only; shares ``ac_drift``'s TF-IDF.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

__all__ = ["fit_report", "precision_recall"]

_NAME = "_shipwright_ac_drift_text"


def _text():
    """``ac_drift`` loaded by path (the audit's sentinel loader gives a module no sibling imports)."""
    mod = sys.modules.get(_NAME)
    if mod is None:
        spec = importlib.util.spec_from_file_location(_NAME, Path(__file__).with_name("ac_drift.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[_NAME] = mod
        try:
            spec.loader.exec_module(mod)
        except BaseException:
            sys.modules.pop(_NAME, None)
            raise
    return mod


def _profiles(by_fr, vecs, anchors):
    sums = {}
    for fr, ids in by_fr.items():
        total = dict(anchors[fr])
        for i in ids:
            for t, x in vecs[i].items():
                total[t] = total.get(t, 0.0) + x
        sums[fr] = total
    return sums


def fit_report(acs, titles, fr_text=None, caps=None, fr_caps=None, non_goals=None, config=None) -> list[dict]:
    """The criteria that fit another FR or CAP better than their own, or touch a non-goal; one dict per flagged criterion."""
    text = _text()
    cfg = (config or text.load_config())["d2"]
    doc_terms = {i: text.terms(t) for i, t in acs.items()}
    corpus = text.Corpus(doc_terms)
    vecs = {i: corpus.vec(d) for i, d in doc_terms.items()}
    by_fr: dict[str, list[str]] = {}
    for i in acs:
        by_fr.setdefault(text.fr_of(i), []).append(i)
    anchors = {fr: corpus.vec(text.terms(f"{titles.get(fr, '')} {(fr_text or {}).get(fr, '')}")) for fr in by_fr}
    sums = _profiles(by_fr, vecs, anchors)
    others = {fr: text.unit(s) for fr, s in sums.items()}
    cap_vecs = {c: corpus.vec(text.terms(s)) for c, s in (caps or {}).items()}
    ng_terms = [(n, set(text.terms(n))) for n in (non_goals or [])]
    out = []
    for fr, ids in by_fr.items():
        for i in ids:
            own = text.cosine(vecs[i], text.unit({t: x - vecs[i].get(t, 0.0) for t, x in sums[fr].items()}))
            kinds: dict[str, dict] = {}
            best_fr, best = max(((g, text.cosine(vecs[i], v)) for g, v in others.items() if g != fr), key=lambda p: p[1], default=("", 0.0))
            if best >= cfg["other_fr_min"] and best >= own * cfg["other_fr_margin"]:
                kinds["other_fr"] = {"fr": best_fr, "fit": round(best, 3), "own_fit": round(own, 3)}
            if cap_vecs and fr_caps and fr in fr_caps:
                sims = {c: text.cosine(vecs[i], v) for c, v in cap_vecs.items()}
                best_cap = max(sims, key=lambda c: (sims[c], c))
                mine = sims.get(fr_caps[fr], 0.0)
                if best_cap != fr_caps[fr] and sims[best_cap] >= cfg["other_cap_min"] and sims[best_cap] >= mine * cfg["other_cap_margin"]:
                    kinds["other_cap"] = {"cap": best_cap, "fit": round(sims[best_cap], 3), "own_cap_fit": round(mine, 3)}
            mine_terms = set(doc_terms[i])
            for name, words in ng_terms:
                shared = sorted(mine_terms & words)
                if len(shared) >= cfg["non_goal_min_terms"]:
                    kinds["non_goal"] = {"non_goal": name[:80], "terms": shared[:5]}
                    break
            if kinds:
                out.append({"ac": i, "fr": fr, "kinds": sorted(kinds), "evidence": kinds})
    return out


def precision_recall(flagged: set[str], positives: set[str]) -> dict:
    """Per-criterion precision and recall of ``flagged`` against the labelled ``positives`` (None when the denominator is 0)."""
    hit = len(flagged & positives)
    return {
        "flagged": len(flagged), "positives": len(positives), "true_positives": hit,
        "precision": round(hit / len(flagged), 3) if flagged else None,
        "recall": round(hit / len(positives), 3) if positives else None,
    }
