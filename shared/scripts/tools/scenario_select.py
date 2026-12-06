#!/usr/bin/env python3
"""Pick the scenarios a change can reach (intent-pyramid U8a): the pure decision behind ``select_scenarios.py``.

Input: the changed files, the scenario bindings (``scenario_index.bind``), the reach graph
(``scenario_reach.build_graph``) and the limits. Output: a JSON-shaped dict, always the same shape.

Rules (brief section 7, "Selection"):

1. A scenario is REACHED when some changed file reaches some test bound to it (``scenario_reach``); the
   nearest hop of each changed file counts, weight ``1 / (1 + hop)``, summed over the changed files.
2. Reached scenarios are ranked by the nearest hop first (closeness), then by FR overlap (FR ids of the
   change against the FR ids named by the scenario's tests; zero when the caller gave none), then by the
   reach score (spread), then by the cheaper run,
   then by id (a total order, so the same change always picks the same scenarios).
3. Walking the ranking, a scenario is taken while fewer than ``max_scenarios`` are taken and the minutes
   stay inside ``budget_minutes``; one that does not fit is DROPPED with its reason, never silently skipped.
4. ``reached`` always lists everything the change reaches, taken or not: the cap is a decision, not a
   claim that nothing else was reached.

Minutes are the measured run time of one scenario's bound tests (config ``minutes``); a bound scenario
without a measurement takes ``default_minutes``, never zero.
ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS.parent))

from scripts.tools.scenario_index import Binding  # noqa: E402
from scripts.tools.scenario_reach import Graph, names_by_hop, reach_hop, test_closure, test_root_of  # noqa: E402,F401

SCHEMA = 1


@dataclass(frozen=True)
class Limits:
    max_scenarios: int
    budget_minutes: float
    max_hops: int
    default_minutes: float
    ignore_names: frozenset[str]
    minutes: dict[str, float]
    ignore_paths: tuple[str, ...] = ()  # path prefixes of iterate bookkeeping: never code a scenario test exercises

    def minutes_of(self, scenario: str) -> float:
        return float(self.minutes.get(scenario, self.default_minutes))


def runs_for(bindings: list[Binding]) -> list[dict]:
    """One pytest invocation per test root (the repo allows one root per process): ``{root, args}``."""
    by_root: dict[str, list[str]] = {}
    for b in bindings:
        by_root.setdefault(test_root_of(b.file), []).append(b.pytest_arg())
    return [{"root": root, "args": sorted(set(args))} for root, args in sorted(by_root.items())]


def _scenario_reach(graph: Graph, bound: dict[str, list[Binding]], changed: list[str], limits: Limits):
    """``{scenario: (score, [(changed file, hop)])}`` plus the FR ids each scenario's tests name."""
    closures: dict[str, tuple[frozenset[str], frozenset[str], frozenset[str]]] = {}
    for bindings in bound.values():
        for b in bindings:
            if b.file not in closures:
                closures[b.file] = test_closure(graph, b.file)
    layers = {c: names_by_hop(graph, c, limits.ignore_names, limits.max_hops) for c in changed}
    reached: dict[str, tuple[float, list[tuple[str, int]]]] = {}
    for scn, bindings in bound.items():
        hits: list[tuple[str, int]] = []
        for c in changed:
            hops = []
            for b in bindings:
                tokens, members, _frs = closures[b.file]
                if c in members:
                    hops.append(0)
                else:
                    hop = reach_hop(layers[c], tokens)
                    if hop is not None:
                        hops.append(hop)
            if hops:
                hits.append((c, min(hops)))
        if hits:
            reached[scn] = (sum(1.0 / (1 + h) for _c, h in hits), sorted(hits, key=lambda x: (x[1], x[0])))
    frs = {scn: frozenset().union(*(closures[b.file][2] for b in bindings)) for scn, bindings in bound.items()}
    return reached, frs


def select(changed: list[str], bound: dict[str, list[Binding]], graph: Graph, limits: Limits,
           change_frs: frozenset[str] = frozenset(), unbound: dict[str, str] | None = None) -> dict:
    """The selection for one change, as a JSON-shaped dict (see the module docstring for the rules)."""
    all_changed = sorted(set(changed))
    changed = [c for c in all_changed if not c.startswith(limits.ignore_paths)]
    skipped = [c for c in all_changed if c not in set(changed)]
    reached, scenario_frs = _scenario_reach(graph, bound, changed, limits)
    rows = []
    for scn, (score, hits) in reached.items():
        rows.append({"scenario": scn, "fr_overlap": len(scenario_frs[scn] & change_frs),
                     "score": round(score, 3), "minutes": limits.minutes_of(scn),
                     "by": [{"file": f, "hop": h} for f, h in hits[:5]], "changed_files_reaching": len(hits)})
    for row in rows:
        row["best_hop"] = row["by"][0]["hop"]  # hits are sorted nearest first: closeness decides before spread
    rows.sort(key=lambda r: (r["best_hop"], -r["fr_overlap"], -r["score"], r["minutes"], r["scenario"]))
    members = {m for bs in bound.values() for b in bs for m in test_closure(graph, b.file)[1]}

    def _is_blind(c: str) -> bool:
        """Its names are all ignored, or a python module whose stem is ignored (imports name only the stem)."""
        stem = PurePosixPath(c).stem
        return c not in members and (not names_by_hop(graph, c, limits.ignore_names, 0)[0]
                                     or (c.endswith(".py") and stem in limits.ignore_names))

    blind = sorted(c for c in set(changed) if _is_blind(c))
    reaching = {c for r in reached.values() for c, _h in r[1]}
    unreached = sorted(c for c in set(changed) if c not in reaching and c not in blind)
    selected, dropped, total = [], [], 0.0
    for row in rows:
        if len(selected) >= limits.max_scenarios:
            dropped.append({"scenario": row["scenario"], "reason": f"cap of {limits.max_scenarios} scenarios reached"})
        elif total + row["minutes"] > limits.budget_minutes:
            dropped.append({"scenario": row["scenario"],
                            "reason": f"{row['minutes']} min does not fit the {limits.budget_minutes} min budget "
                                      f"({round(total, 2)} min already taken)"})
        else:
            total += row["minutes"]
            selected.append({"scenario": row["scenario"], "minutes": row["minutes"],
                             "runs": runs_for(bound[row["scenario"]])})
    return {"schema": SCHEMA, "changed_files": len(all_changed), "bookkeeping_files_ignored": len(skipped),
            "unreached": unreached,
            "limits": {"max_scenarios": limits.max_scenarios, "budget_minutes": limits.budget_minutes},
            "blind": blind, "reached": rows, "selected": selected, "dropped": dropped,
            "minutes_total": round(total, 3), "unbound": dict(sorted((unbound or {}).items()))}
