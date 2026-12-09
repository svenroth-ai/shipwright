"""The gate-1 decisions file: the one place the operator's answers go (campaign dfp-generator, unit G7).

The gate-1 document (``conversion_gate1``) asks; this file answers, and ``validate`` says whether the answers are complete and
well formed, so the generator's ``extend`` (G8) can read them without guessing. One JSON file::

    {"version": 1, "plugin": "shipwright-x", "t0_fingerprint": "<hash of T0 outputs, written by the template>",
     "approvals": {"truth_table": "yes|no", "pins": ..., "promise_list": ..., "l3_budget": ..., "canary": ...},
     "findings": {"F-01": "take along | later | no", ...},
     "weight":   {"W-01": {"entry": "<weight.json entry id>", "action": "keep | remove | remove_conditional",
                           "intent": "take along | later | no", "tp_test": "<test id, only for remove_conditional>"}, ...},
     "expectations": "free text, optional",
     "retire": ["F-nn", ...]}     (only when the findings file holds findings of severity ``retire``)

An answer is an **intent** per finding or weight id (what the operator wants done), never a delta. ``keep`` means keep the gate and
write the promise it protects; a hook, a gate shared with another plugin and anything else that is not removable (``conversion_weight``)
allows ``keep`` only. Shared gates still get a ``W-nn`` row, so every gate and hook appears with an anchor or as a row (brief, section 3).
``remove_conditional`` is "remove, conditional on Tp test <id>" (``tp_test`` is free text: the test's node id as pytest prints it, which G9
matches exactly): the wave unit removes the gate only if that test exists, is promise-locked and passes the probe (G9), otherwise the row
falls back to ``later``. ``resolve`` turns each answer into one plain outcome (``RESOLVED`` below), the only reading G8 and G9 should use.

``W-nn`` ids: numbered over the weight list in the order of the entry ids, so the same T0 output always gives the same ids. **After gate 1
the decisions file is the only place an id is resolved to an entry**: G8 and G9 read the ``entry`` of each answer and never renumber;
``weight_rows(report, known)`` keeps every id already in ``known`` and gives rows found later the next free number. Each answer repeats its
``entry`` and the file carries a ``t0_fingerprint`` (T0's outputs and the findings), so an answers file is refused for outputs it was not
written against. **The file is the operator's confirmation (P17a)**: it must be written by the operator, never by an agent; this module
cannot tell, so G8 must refuse a file an agent wrote (the template is the only thing a tool writes). ``removable`` comes from T0's weight.json and
is not permission: G9 recomputes removability and the enforcement baseline itself. Pure functions; reads nothing.
"""

from __future__ import annotations

import hashlib
import json

__all__ = ["APPROVALS", "OPTIONAL_APPROVALS", "INTENTS", "ACTIONS", "ELIGIBLE_KINDS", "fingerprint", "template", "resolve", "validate", "weight_rows"]

INTENTS = ("take along", "later", "no")
ACTIONS = ("keep", "remove", "remove_conditional")
ELIGIBLE_KINDS = frozenset({"hook", "verifier", "ci_job", "guard", "check", "other"})   # every kind conversion_weight_sources can emit   # gates, verifiers, checks and hooks only
APPROVALS = ("truth_table", "pins", "promise_list", "l3_budget", "canary")
#: Asked at gate 1 but never required, and a ``no`` is a valid answer that stops nothing: may a unit adapt golden files (never the lock files,
#: ``approved_deltas.json``, ``panel_authorization.json`` or the freeze test) when a fix deliberately changes behaviour? An answers file from before
#: the question reads as no. The answer is recorded in ``decisions.resolved.json`` under ``approvals``.
OPTIONAL_APPROVALS = ("golden_edits",)


def weight_rows(weight_report: dict, known: dict[str, str] | None = None) -> list[dict]:
    """The weight list with its stable ``W-nn`` ids: every entry without an anchor, shared ones included (they are keep-only).

    ``known`` is ``{W id: entry id}`` from an earlier decisions file: those ids are kept, new entries take the next free number."""
    entries = weight_report.get("entries", [])
    odd = sorted({str(e.get("kind")) for e in entries} - ELIGIBLE_KINDS - {"test"})
    if odd:   # ordinary tests never enter removal here (P18: only the orphan list); any other new kind needs a decision, not a silent guess
        raise ValueError(f"weight.json holds entries of kind {', '.join(odd)}; the gate-1 weight list knows only {', '.join(sorted(ELIGIBLE_KINDS))}")
    dupes = sorted({e["id"] for e in entries if sum(x["id"] == e["id"] for x in entries) > 1})
    if dupes:   # two entries under one id would share one W row and one answer
        raise ValueError(f"weight.json lists an entry id twice: {', '.join(dupes)}")
    pool = sorted((e for e in entries if e.get("weight_without_promise") and e.get("kind") in ELIGIBLE_KINDS), key=lambda e: e["id"])
    ids = {entry: wid for wid, entry in (known or {}).items()}
    used = set(ids.values())
    nxt = 1
    for e in pool:
        if e["id"] not in ids:
            while f"W-{nxt:02d}" in used:
                nxt += 1
            ids[e["id"]] = f"W-{nxt:02d}"
            used.add(ids[e["id"]])
    rows = [{"id": ids[e["id"]], "entry": e["id"], "kind": e["kind"], "name": e["name"], "source": e["source"],
             "shared": bool(e.get("shared")), "removable": bool(e.get("removable")) and not e.get("shared") and e["kind"] != "hook"} for e in pool]   # a mislabelled weight.json cannot make a hook removable
    return sorted(rows, key=lambda r: int(r["id"][2:]))


def fingerprint(t0_outputs: dict) -> str:
    """A hash of T0's four outputs (a dict of name to parsed JSON): an answers file is only valid for the outputs it was written against."""
    blob = json.dumps(t0_outputs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def template(plugin: str, finding_ids: list[str], rows: list[dict], t0_fingerprint: str = "", retire_ids: list[str] | None = None) -> dict:
    """An unanswered decisions file (every answer ``None``), the skeleton the operator fills in.

    ``retire_ids`` are the findings of severity ``retire`` (``findings_disposition.retire_findings``): the template lists them under ``retire`` so the
    hashed answers say which finding is a retirement; the key is absent when there are none (a campaign without retire findings reads as before)."""
    out = {"version": 1, "plugin": plugin, "t0_fingerprint": t0_fingerprint, "approvals": dict.fromkeys((*APPROVALS, *OPTIONAL_APPROVALS)), "findings": dict.fromkeys(finding_ids),
           "weight": {r["id"]: {"entry": r["entry"], "action": None, "intent": None} for r in rows}, "expectations": ""}
    if retire_ids:
        out["retire"] = sorted(retire_ids)
    return out


def _weight_problems(answers: dict, rows: list[dict]) -> list[str]:
    errs: list[str] = []
    by_id = {r["id"]: r for r in rows}
    for wid in sorted(set(by_id) - set(answers)):
        errs.append(f"weight {wid}: no answer")
    for wid in sorted(set(answers) - set(by_id)):
        errs.append(f"weight {wid}: not a row of the weight list")
    for wid, row in by_id.items():
        if wid not in answers:
            continue
        a = answers[wid]
        if not isinstance(a, dict):   # also a JSON null: an empty answer is a missing one
            errs.append(f"weight {wid}: the answer must be an object with entry, action and intent")
            continue
        extra = sorted(set(a) - {"entry", "action", "intent", "tp_test"})
        if extra:
            errs.append(f"weight {wid}: unknown field(s) {', '.join(extra)}")
        if a.get("entry") != row["entry"]:
            errs.append(f"weight {wid}: entry is {a.get('entry')!r} but the list now numbers {row['entry']!r} under this id (the list changed; start from a fresh template)")
        action, intent, tp = a.get("action"), a.get("intent"), a.get("tp_test")
        if action not in ACTIONS:
            errs.append(f"weight {wid}: action must be one of {', '.join(ACTIONS)}, got {action!r}")
        if intent not in INTENTS:
            errs.append(f"weight {wid}: intent must be one of {', '.join(INTENTS)}, got {intent!r}")
        if action in ("remove", "remove_conditional") and not row["removable"]:
            errs.append(f"weight {wid}: {row['kind']} {row['name']!r} can only be kept (a hook, a gate tied to one and a gate shared with another plugin are keep-only)")
        if action == "remove_conditional" and not (isinstance(tp, str) and tp.strip()):
            errs.append(f"weight {wid}: remove_conditional names the promise test it depends on in tp_test")
        if action != "remove_conditional" and "tp_test" in a:
            errs.append(f"weight {wid}: tp_test belongs to remove_conditional only")
    return errs


def validate(data: object, plugin: str, finding_ids: list[str], rows: list[dict], t0_fingerprint: str | None = None, retire_ids: list[str] | None = None) -> list[str]:
    """One line per problem; an empty list means the file is complete and well formed."""
    if not isinstance(data, dict):
        return ["the decisions file must be a JSON object"]
    errs: list[str] = []
    if data.get("version") != 1:
        errs.append(f"version must be 1, got {data.get('version')!r}")
    if data.get("plugin") != plugin:
        errs.append(f"plugin is {data.get('plugin')!r}, this campaign converts {plugin!r}")
    if t0_fingerprint is not None and data.get("t0_fingerprint") != t0_fingerprint:
        errs.append("the check code in t0_fingerprint does not match the one of the current gate document (T0's outputs, the findings file, the criteria or the definition changed after the document was rendered: rename this answers file, run the gate document command with --template again and answer again)")
    extra = sorted(set(data) - {"version", "plugin", "t0_fingerprint", "approvals", "findings", "weight", "expectations", "retire"})
    if extra:
        errs.append(f"unknown top-level field(s): {', '.join(extra)}")
    if "expectations" in data and not isinstance(data["expectations"], str):
        errs.append("expectations must be text")
    if not isinstance(data.get("retire", []), list) or not all(isinstance(x, str) for x in data.get("retire", [])):
        errs.append("retire must be a list of F-nn ids (start from a fresh template)")
    elif sorted(data.get("retire") or []) != sorted(retire_ids or []):
        errs.append(f"retire is {data.get('retire')!r} but the findings file marks {sorted(retire_ids or [])!r} as severity retire (start from a fresh template)")
    ap = data.get("approvals")
    if not isinstance(ap, dict):
        errs.append("approvals must be an object")
        ap = {}
    for key in APPROVALS:
        if ap.get(key) not in ("yes", "no"):
            errs.append(f"approval {key}: answer yes or no, got {ap.get(key)!r}")
    errs += [f"approval {k}: answer yes or no, got {ap[k]!r}" for k in OPTIONAL_APPROVALS if ap.get(k) is not None and ap[k] not in ("yes", "no")]   # unanswered (null) reads as no
    errs += [f"approval {k}: not asked at gate 1" for k in sorted(set(ap) - set(APPROVALS) - set(OPTIONAL_APPROVALS))]
    fnd = data.get("findings")
    if not isinstance(fnd, dict):
        errs.append("findings must be an object of finding id to answer")
        fnd = {}
    for fid in finding_ids:
        if fid not in fnd:
            errs.append(f"finding {fid}: no answer")
        elif fnd[fid] not in INTENTS:
            errs.append(f"finding {fid}: answer must be one of {', '.join(INTENTS)}, got {fnd[fid]!r}")
    errs += [f"finding {fid}: not a finding of the findings file" for fid in sorted(set(fnd) - set(finding_ids))]
    wt = data.get("weight")
    if not isinstance(wt, dict):
        errs.append("weight must be an object of W-nn id to answer")
        wt = {}
    return errs + _weight_problems(wt, rows)


#: what each (action, intent) pair means for the fix wave
RESOLVED = {("keep", "take along"): "write_promise", ("keep", "later"): "later", ("keep", "no"): "nothing",
            ("remove", "take along"): "remove", ("remove", "later"): "later", ("remove", "no"): "nothing",
            ("remove_conditional", "take along"): "remove_if_tp_test", ("remove_conditional", "later"): "later", ("remove_conditional", "no"): "nothing"}


def resolve(data: dict) -> dict:
    """``{"findings": {id: "fix" | "retire" | "later" | "nothing"}, "weight": {W id: {"entry", "do", "tp_test"?}}}`` from a VALID answers file.

    ``write_promise`` / ``remove`` / ``remove_if_tp_test`` are fix-wave units; ``later`` is recorded and not done; ``nothing`` is left alone on purpose."""
    fnd = {"take along": "fix", "later": "later", "no": "nothing"}
    retire = set(data.get("retire") or [])   # a retire finding taken along is struck by an ``Rt`` unit before Ts/T1, not fixed in the wave
    weight = {}
    for wid, a in data["weight"].items():
        out = {"entry": a["entry"], "do": RESOLVED[(a["action"], a["intent"])]}
        if a["action"] == "remove_conditional":
            out["tp_test"] = a["tp_test"]
        weight[wid] = out
    return {"findings": {k: "retire" if (k in retire and v == "take along") else fnd[v] for k, v in data["findings"].items()}, "weight": weight}
