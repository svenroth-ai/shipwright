"""Full-run harness, report part: the human-readable diff of one run against the committed replay trace.

Changelog case, moved from the external harness (``fullrun_report.py``). Standard library; the evidence helpers come from
``fullrun_evidence``.
"""

from __future__ import annotations

import difflib
import json
from pathlib import Path

from fullrun_evidence import evidence_improvisations, order_flags, timeline


def _names(steps) -> list[str]:
    return [s["step"] for s in steps]


def _first_parent(trace) -> list[str]:
    return [c["subject"] for c in trace["commits"]]


def _cmp(label: str, replay, model, lines: list[str]) -> None:
    if replay == model:
        lines.append(f"- {label}: same")
    else:
        lines.append(f"- {label}: DIFFERS\n  - replay: {json.dumps(replay, ensure_ascii=False)}\n  - model:  {json.dumps(model, ensure_ascii=False)}")


def write_diff(out: Path, run: dict, replay: dict, model: dict, ev: dict, cmds: list[dict], questions: list[str],
               source: str, s) -> str:
    skip = len(run["prior_steps"])
    r_steps, m_steps = _names(replay["steps"])[skip:], _names(model["steps"])
    lines = [f"# {run['scenario']} ({run['layout']}) {source} run vs replay `{run['replay_trace']}`", "",
             f"Tree {run['sha'][:12]}; capture: {run['kind']}" + (f" at {run['capture_step']}" if run['capture_step'] else "")
             + (f" after replay steps {run['prior_steps']}" if skip else "")]
    if run["kind"] == "step":
        lines.append("Scope note: the replay drives single steps here; the model ran the whole skill, so steps past "
                     f"the replay's last ({r_steps[-1] if r_steps else '-'}) are expected extras.")
    for note in run["injections"]:
        lines.append(f"Injection: {note}")
    lines += ["", "## Steps", f"- replay: {' > '.join(r_steps)}", f"- {source}:  {' > '.join(m_steps)}"]
    sm = difflib.SequenceMatcher(a=r_steps, b=m_steps, autojunk=False)
    only_r, only_m = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ("delete", "replace"):
            only_r += r_steps[i1:i2]
        if op in ("insert", "replace"):
            only_m += m_steps[j1:j2]
    moved = sorted(set(only_r) & set(only_m))
    lines += [f"- replay did, {source} did not: {[x for x in only_r if x not in moved] or 'nothing'}",
              f"- {source} did, replay did not: {[x for x in only_m if x not in moved] or 'nothing'}",
              f"- order differences (in both, out of place): {moved or 'none'}"]
    r_exit = [(s["step"], s["exit_code"]) for s in replay["steps"][skip:]]
    m_exit = [(s["step"], s["exit_code"]) for s in model["steps"]]
    lines.append(f"- non-zero exits: replay {[x for x in r_exit if x[1]]}; {source} {[x for x in m_exit if x[1]]}")
    prep = next((s["fields"] for s in replay["steps"] if s["step"] == "prepare"), {})
    expects = (f"- replay expects: version_question={prep.get('version_question', '-')}, preview step "
               f"{'present' if 'preview' in r_steps else 'absent'}, out_of_sequence={prep.get('out_of_sequence', '-')}")
    lines += ["", "## Questions", expects, *(f"- {q}" for q in questions or ["(none printed)"])]
    asks = [c for c in cmds if c.get("kind") == "ASK-VIOLATION"]
    if asks:
        lines.append(f"- AskUserQuestion was called {len(asks)}x despite the rule")
    lines += ["", "## Outcome (trace fields)"]
    _cmp("release-branch commits (first parent)", _first_parent(replay), _first_parent(model), lines)
    _cmp("local tags", sorted(replay["refs"]["tags"]), sorted(model["refs"]["tags"]), lines)
    _cmp("tag targets", {k: v["target"].split("#")[0] for k, v in replay["refs"]["tags"].items()},
         {k: v["target"].split("#")[0] for k, v in model["refs"]["tags"].items()}, lines)
    _cmp("local branches", sorted(replay["refs"]["branches"]), sorted(model["refs"]["branches"]), lines)
    _cmp("origin tags", sorted(replay["origin"]["tags"]), sorted(model["origin"]["tags"]), lines)
    _cmp("origin branches", {k: v.split("#")[0] for k, v in replay["origin"]["branches"].items()},
         {k: v.split("#")[0] for k, v in model["origin"]["branches"].items()}, lines)
    _cmp("PRs (head, base, state)", [(p["head"], p["base"], p["state"]) for p in replay["stub"]["prs"]],
         [(p["head"], p["base"], p["state"]) for p in model["stub"]["prs"]], lines)
    _cmp("release pages", sorted(replay["stub"]["releases"]), sorted(model["stub"]["releases"]), lines)
    _cmp("gh calls (argv[:2], exit)", [(e["argv"][:2], e["exit"]) for e in replay["stub"]["argv"]],
         [(e["argv"][:2], e["exit"]) for e in model["stub"]["argv"]], lines)
    _cmp("git status", replay["status"], model["status"], lines)
    _cmp("files present", sorted(replay["files"]), sorted(model["files"]), lines)
    for path in sorted(set(replay["files"]) & set(model["files"])):
        if replay["files"][path] != model["files"][path]:
            d = difflib.unified_diff(replay["files"][path].splitlines(), model["files"][path].splitlines(), "replay", source, n=0, lineterm="")
            lines.append(f"- {path} text differs:\n```\n" + "\n".join(list(d)[:30]) + "\n```")
    lines += ["", "## Push / PR order (bare remote post-receive log + timed gh)", *(f"- {f}" for f in order_flags(ev) or ["no order finding"]),
              "```", *timeline(ev), "```", "", "## Evidence",
              f"- drops deleted: {ev['drops']['deleted']}; left: {[p for p in ev['drops']['after'] if not p.endswith('.gitkeep')]}",
              f"- events: files {ev['events']['files']}; new jsonl lines {ev['events']['new_jsonl_lines']}",
              f"- tree vs build: +{ev['tree']['added']} -{ev['tree']['removed']} ~{ev['tree']['changed']}"]
    lines += ["", "## Improvisations shown by the evidence (git refs + reflogs, bare-remote post-receive log, gh stub logs, tree)"]
    lines += [f"- {x}" for x in evidence_improvisations(run, replay, model, ev, s)] or ["- none"]
    if source == "subagent":
        lines.append("- Note: no transcript and no shell history exist for a subagent run. The step sequence above is the "
                     "subagent's SELF-REPORTED `CMD:` list (unverified, exit codes unknown = 0); only this section and the "
                     "outcome/order sections are evidence.")
    odd = [c for c in cmds if c.get("kind") in ("UNCLASSIFIED", "file-edit") or any(st == "(improvised)" for _, st in c.get("keys", []))]
    if odd:
        lines += ["", f"## Commands outside the prose ({'self-reported' if source == 'subagent' else 'transcript'})"]
        lines += [f"- #{c['n']} {c['tool']}: `{(c.get('command') or json.dumps(c.get('input')))[:200]}`" for c in odd]
    text = "\n".join(lines) + "\n"
    (out / "collected" / "diff.md").write_text(text, encoding="utf-8")
    return text
