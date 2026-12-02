"""Drift of acceptance criteria away from their requirement, found by code (intent pyramid U3a, layers D1 and D3).

Brief ``2026-11-27-intent-pyramid`` section 5. An FR is a promise; an AC that talks about something else is drift. The
existing clusterer (``fr_clusters``) cannot see it: all criteria share tests, so the FR "stays whole". This reads WORDING.

D1 (per FR), both of these must hold for a criterion to be flagged:

* **term burst (S2)** - it holds at least ``burst_terms_min`` terms that this FR's criteria use far more than the rest of the
  catalog (>= ``burst_min_acs`` criteria, ``burst_lift`` times the catalog rate) and that the FR's own name and description
  never use;
* **an order-free second signal** - ``loo_centroid``: the criterion sits in a tight group of other criteria (cosine to the
  leave-one-out centroid >= ``centroid_min``) that does NOT match the FR's name and description (cosine <= ``anchor_fit_max``).
  Position in the list never enters. ``change_point`` (S5) is the order-bound alternative: the criteria on the low-fit side of
  the best single split of the fit sequence. It needs the drift to be one contiguous block; the shuffled fixture shows it
  fails otherwise, which is why ``loo_centroid`` is the shipped choice (``config/ac_drift.json``, ``second_signal``).

Each result carries ``anchor_terms``, the number of terms in the FR's own name and description (a thin anchor makes a coherent
FR look like drift; the audit says so from ``thin_anchor_max_terms``).

An FR is routed when it has ``route_min_flagged`` flagged criteria and ``route_min_share`` of its criteria.

D3 (:func:`merge_evidence`): one finding per FR, with every evidence attached (D1, I10, D2). Information, never a verdict.
D2 (per criterion) lives in ``ac_drift_fit``. Float sums are exact (``math.fsum``), so no result depends on the order of the criteria
(except ``change_point``, which reads position by design). Stdlib only (loadable by the audit's sentinel loader, ADR-045); TF-IDF is plain
log-tf times smoothed idf over the catalog's criteria.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

__all__ = ["Corpus", "analyse_frs", "cosine", "fr_of", "load_config", "merge_evidence", "routed", "terms", "vsum"]

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "ac_drift.json"
_STOP = frozenset(
    "the and for are but not you all any can had her was one our out has have been will into than their there which what where "
    "while must does each also only more some such over under after before about other without within should them they being "
    "again same both given when then this that with from its is of to in on or as an be by at so if no may per via".split()
)
_NOTE = re.compile(r"\(iterate-[^)]*\)")  # the run-id note a criterion carries, in both of its placements
_SUFFIXES = ("ing", "ed", "es", "s")
_TOP_THEMES = 5


def load_config(path: Path | None = None) -> dict:
    return json.loads((path or CONFIG_PATH).read_text(encoding="utf-8"))


def fr_of(ac_id: str) -> str:
    """``FR-01.03.AC05`` -> ``FR-01.03``."""
    return ac_id.rsplit(".AC", 1)[0]


def _stem(word: str) -> str:
    """Strip one inflection, then a trailing ``e``, so profile/profiles and change/changes/changed meet in one term."""
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[: -len(suffix)]
            break
    return word[:-1] if word.endswith("e") and len(word) > 4 else word


def terms(text: object) -> list[str]:
    """Content words of a criterion (list markup and the run-id note dropped, lower-cased, crudely stemmed)."""
    return [_stem(w) for w in re.findall(r"[a-z]{3,}", _NOTE.sub(" ", str(text or "")).lower()) if w not in _STOP]


class Corpus:
    """Document frequencies over a set of term lists; ``vec`` is an L2-normalised TF-IDF vector."""

    def __init__(self, docs: dict[str, list[str]]):
        self.n = len(docs)
        self.df: dict[str, int] = {}
        for doc in docs.values():
            for t in set(doc):
                self.df[t] = self.df.get(t, 0) + 1

    def vec(self, doc: list[str]) -> dict[str, float]:
        tf: dict[str, int] = {}
        for t in doc:
            tf[t] = tf.get(t, 0) + 1
        raw = {t: (1 + math.log(c)) * (math.log((self.n + 1) / (self.df.get(t, 0) + 1)) + 1) for t, c in tf.items()}
        return unit(raw)


def vsum(vectors) -> dict[str, float]:
    """Term-wise sum of vectors, exactly rounded (``math.fsum``), so the result does not depend on the order of the vectors."""
    parts: dict[str, list[float]] = {}
    for v in vectors:
        for t, x in v.items():
            parts.setdefault(t, []).append(x)
    return {t: math.fsum(xs) for t, xs in parts.items()}


def unit(v: dict[str, float]) -> dict[str, float]:
    norm = math.sqrt(math.fsum(x * x for x in v.values()))
    return {t: x / norm for t, x in v.items()} if norm else {}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(b) < len(a):
        a, b = b, a
    return math.fsum(x * b.get(t, 0.0) for t, x in a.items())


def _best_split(fits: list[float], cfg: dict) -> set[int]:
    """Indexes on the low-fit side of the best single split of the fit sequence (S5); empty when no split is clear."""
    seg, best, pick = cfg["change_point_min_segment"], 0.0, set()
    for k in range(seg, len(fits) - seg + 1):
        left, right = math.fsum(fits[:k]) / k, math.fsum(fits[k:]) / (len(fits) - k)
        if abs(left - right) > best and abs(left - right) >= cfg["change_point_gap_min"]:
            best = abs(left - right)
            pick = set(range(k)) if left < right else set(range(k, len(fits)))
    return pick


def _analyse_fr(fr, ids, doc_terms, vecs, anchor, corpus, cfg):
    n = len(ids)
    anchor_terms = set(anchor["terms"])
    in_fr: dict[str, int] = {}
    for i in ids:
        for t in set(doc_terms[i]):
            in_fr[t] = in_fr.get(t, 0) + 1
    total = vsum(vecs[i] for i in ids)
    fits = [cosine(vecs[i], anchor["vec"]) for i in ids]
    split = _best_split(fits, cfg) if cfg["second_signal"] == "change_point" else set()
    flagged, evidence, themes = [], {}, {}
    for pos, i in enumerate(ids):
        burst = sorted(
            t for t in set(doc_terms[i])
            if t not in anchor_terms and in_fr[t] >= cfg["burst_min_acs"]
            and (in_fr[t] / n) / ((corpus.df[t] - in_fr[t] + 0.5) / (corpus.n - n + 1)) >= cfg["burst_lift"]
        )
        centroid = cosine(vecs[i], unit({t: x - vecs[i].get(t, 0.0) for t, x in total.items()}))
        if cfg["second_signal"] == "change_point":
            second = pos in split
        else:
            second = centroid >= cfg["centroid_min"] and fits[pos] <= cfg["anchor_fit_max"]
        if len(burst) >= cfg["burst_terms_min"] and second:
            flagged.append(i)
            evidence[i] = {"burst_terms": burst[:_TOP_THEMES], "anchor_fit": round(fits[pos], 3), "centroid": round(centroid, 3)}
            for t in burst:
                themes[t] = themes.get(t, 0) + 1
    top = sorted(themes, key=lambda t: (-themes[t], t))[:_TOP_THEMES]
    share = len(flagged) / n
    return {
        "fr": fr, "ac_count": n, "anchor_terms": len(anchor["terms"]), "flagged": flagged, "share": round(share, 3), "themes": top, "evidence": evidence,
        "signal": cfg["second_signal"],
        "routed": len(flagged) >= cfg["route_min_flagged"] and share >= cfg["route_min_share"],
    }


def analyse_frs(acs: dict[str, str], titles: dict[str, str], fr_text: dict[str, str] | None = None, config: dict | None = None) -> list[dict]:
    """D1 for every FR with at least ``min_acs`` criteria. ``acs`` is in document order (that order matters only to ``change_point``)."""
    cfg = (config or load_config())["d1"]
    doc_terms = {i: terms(text) for i, text in acs.items()}
    corpus = Corpus(doc_terms)
    vecs = {i: corpus.vec(d) for i, d in doc_terms.items()}
    by_fr: dict[str, list[str]] = {}
    for i in acs:
        by_fr.setdefault(fr_of(i), []).append(i)
    out = []
    for fr, ids in by_fr.items():
        if len(ids) < cfg["min_acs"]:
            continue
        anchor_terms = terms(f"{titles.get(fr, '')} {(fr_text or {}).get(fr, '')}")
        if not anchor_terms:
            continue  # no name and no description: nothing to drift from, so it is not assessed (never routed on a blank anchor)
        out.append(_analyse_fr(fr, ids, doc_terms, vecs, {"terms": anchor_terms, "vec": corpus.vec(anchor_terms)}, corpus, cfg))
    return out


def routed(results: list[dict]) -> list[dict]:
    return [r for r in results if r["routed"]]


def merge_evidence(**evidence: dict[str, str]) -> list[dict]:
    """D3: ``merge_evidence(D1={fr: text}, I10={fr: text}, D2={fr: text})`` -> one ``{"fr", "evidence": {name: text}}`` per FR.

    An FR that D1 and I10 both name is ONE finding carrying both texts, never two findings.
    """
    frs = sorted({fr for per_fr in evidence.values() for fr in per_fr})
    return [{"fr": fr, "evidence": {name: per_fr[fr] for name, per_fr in evidence.items() if fr in per_fr}} for fr in frs]
