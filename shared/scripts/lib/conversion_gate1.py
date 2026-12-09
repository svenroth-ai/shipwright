"""The gate-1 document: what the operator reads and answers once before a conversion runs on its own (campaign dfp-generator, unit G7).

``render`` turns the outputs of T0 (inventory, coverage, pins, weight; ``conversion_campaign_units.T0_OUTPUTS``), the plugin definition, the
text of the requirements in scope and the findings so far into one markdown document in plain words. It decides nothing and writes
nothing: the answers go into the decisions file (``conversion_decisions``). Words the document uses that a newcomer may not know are
explained in its closing section (``conversion_gate1_text``). Pure functions.

Sections, in order: what the plugin does today (inventory), the promise list read as criteria with the "fewer than half" count, what the
plugin does for each question under each setting (truth table), tests that read the instruction text (pins), questions for you,
findings, gates and hooks without a promise (``W-nn`` rows), the panel for tests no rule places (``7a``, read only), model runs and the canary, how to answer.
"""

from __future__ import annotations

import itertools

from lib.conversion_decisions import weight_rows
from lib.conversion_gate1_binding import section as binding_section
from lib.conversion_gate1_panel import section as panel_section
from lib.conversion_gate1_text import BEHAVIOUR_WORDS, glossary_section
from lib.findings_disposition import RETIRE_REASONS

__all__ = ["render"]

KIND_WORDS = {"hook": "hook", "verifier": "verifier (runs when a change is finished)", "ci_job": "check on every pull request", "guard": "guard", "check": "check"}
MIN_RUNS_PER_SCENARIO = 3   # P-rules section 2.4: at least three real-model runs per scenario group, more where the samples disagree


def _inventory(inv: dict, cov: dict) -> list[str]:
    secs = inv.get("sections", [])
    by_class: dict[str, int] = {}
    for s in secs:
        by_class[s.get("class", "unclassified")] = by_class.get(s.get("class", "unclassified"), 0) + 1
    tt = inv.get("truth_table", {})
    out = ["## 1. What the plugin does today", "",
           f"- Instruction text: {len(secs)} section(s)" + (": " + ", ".join(f"{n} {k}" for k, n in sorted(by_class.items())) if by_class else "") + ".",
           f"- Questions the plugin asks or skips: {len(tt.get('questions', []))}; answers recorded for {len(tt.get('cells', []))} combination(s) of settings.",
           f"- Steps that start another program: {len(inv.get('subprocess_map', []))}.",
           f"- Criteria in scope: {len(cov.get('acs', {}))}; named scenarios: {len(cov.get('scenarios', {}))}."]
    if by_class.get("unclassified"):
        out.append(f"- **Not finished:** {by_class['unclassified']} section(s) are still unclassified; the inventory must be complete before you decide.")
    return out + [""]


def _promises(cov: dict, texts: dict[str, str]) -> list[str]:
    acs: dict[str, list] = cov.get("acs", {})
    covered = sorted(k for k, v in acs.items() if v)
    out = ["## 2. The promise list", "",
           "Each line is one thing the plugin promises, read from its acceptance criteria. \"Tests today\" counts the test files that already name it."]
    if not acs:
        out += ["", "No criteria were found for the requirements in scope. Without them there is nothing to lock; say so under your questions."]
        return out + [""]
    out += ["", "| Promise | In words | Tests today |", "|---|---|---|"]
    out += [f"| {k} | {texts.get(k, '(the text could not be read from the requirements)').replace('|', '/')} | {len(v)} |" for k, v in sorted(acs.items())]
    n, total = len(covered), len(acs)
    out += ["", f"**{n} of {total}** promises have a test today ({100 * n // total} %). This only shows which promises a test names; it does not show that the test passes or proves the promise, and no promise test has been run against the unchanged plugin yet."]
    if n * 2 < total:
        out.append("**Fewer than half** are tested today. The rule is that fewer than half with a passing promise test against the unchanged plugin means the "
                   "lock protects little, and you decide whether to go on. Say so under `promise_list`.")
    else:
        out.append("At least half are tested today; the promise tests written next still have to pass against the unchanged plugin.")
    if cov.get("no_acs_found"):
        out.append(f"Requirements in scope with no criterion in the requirements text: {', '.join(cov['no_acs_found'])}.")
    unc = cov.get("uncovered_scenarios", [])
    if unc:
        out.append(f"Scenarios no test names yet: {', '.join(unc)}.")
    return out + [""]


def _cell(value: object) -> str:
    """Text copied from the plugin, made safe for a table cell."""
    return str(value).replace("|", "/").replace("\n", " ")


def _truth_table(inv: dict, d: dict) -> list[str]:
    tt = inv.get("truth_table", {})
    names = sorted(d["truth_table_axes"])
    out = ["## 3. What the plugin does for each question and setting", ""]
    if not tt.get("cells"):
        return out + ["The plugin asks nothing and has no settings that change what it does.", ""]
    out += ["This is the plugin as it is today, including what looks wrong. The conversion must reproduce every line.", ""]
    cells = {(tuple(c.get("axes", {}).get(a) for a in names), c.get("question")): c for c in tt["cells"]}
    for q in tt.get("questions", []):
        out += [f"**{_cell(q)}**", "", "| " + " | ".join(_cell(n) for n in [*names, "what happens"]) + " |", "|" + "---|" * (len(names) + 1)]
        for combo in itertools.product(*(d["truth_table_axes"][a] for a in names)):
            cell = cells.get((combo, q))
            what = BEHAVIOUR_WORDS.get(cell.get("behaviour"), cell.get("behaviour")) if cell else "not recorded"
            out.append("| " + " | ".join(_cell(v) for v in [*combo, what]) + " |")
        out.append("")
    return out + ["Approve this table under `truth_table`."] + [""]


def _pins(pins: dict) -> list[str]:
    files = pins.get("pinned_files", {})
    out = ["## 4. Tests that read the instruction text", "",
           f"{pins.get('files', len(files))} test file(s) with {pins.get('tests', 0)} failing test(s) break when the instruction text is replaced by a placeholder. "
           "Each either follows its text into the new code or is replaced by a test of the behaviour. One that protects a decision you recorded earlier "
           "changes only with your sign-off."]
    if files:
        out += ["", "| Test file | Tests that break |", "|---|---|"]
        out += [f"| {f.replace('|', '/')} | {', '.join(t).replace('|', '/') if isinstance(t, list) else t} |".replace("\n", " ") for f, t in sorted(files.items())]
    return out + [""]


def _findings(titles: dict[str, str], retire: dict[str, str]) -> list[str]:
    out = ["## 6. Findings so far", "",
           "Something the plugin does differently from what is expected. For each, answer **take along** (fix it in the fix wave after the conversion), " +
           "**later** (record it for a later campaign) or **no** (it stays as it is, on purpose)."]
    plain = {i: t for i, t in titles.items() if i not in retire}
    if not titles:
        return out + ["", "No findings were recorded.", ""]
    if plain:
        out += ["", "| Id | What was found | Your answer |", "|---|---|---|"] + [f"| {i} | {t.replace('|', '/')} | take along / later / no |" for i, t in plain.items()]
    return out + _retire(titles, retire) + [""]


def _retire(titles: dict[str, str], retire: dict[str, str]) -> list[str]:
    """The block of findings that propose to strike something instead of converting it (``retire``); nothing when there are none."""
    if not retire:
        return []
    out = ["", "### 6a. Proposed for retirement: strike instead of convert", "",
           "Each row below is something the plugin carries that may protect no promise. **take along** strikes it in a unit that runs before the conversion, " +
           "with its evidence, so the traces, promise tests and locks describe the smaller plugin (a test that only protected it goes with it). " +
           "**later** keeps it and converts it as it is; **no** keeps it on purpose. The reason is one of: " + "; ".join(f"({k}) {v}" for k, v in RETIRE_REASONS.items()) + ". " +
           "None of these may be a guard on an irreversible or outward action, a security check, something a confirmed intent element needs, or a required CI check: " +
           "if one is, answer **no**. Anything a scenario, a block of code to be moved, a planned test seam, an approved promise or a gate row of section 7 depends on stays: answer **later** or **no**.", "", "| Id | What would be struck | Reason | Your answer |", "|---|---|---|---|"]
    return out + [f"| {i} | {titles.get(i, i).replace('|', '/')} | ({r}) {RETIRE_REASONS[r]} | take along / later / no (answer every row; later is the safe answer) |" for i, r in retire.items()]


def _weight(rows: list[dict]) -> list[str]:
    out = ["## 7. Weight without a promise: gates and hooks that do not say what they protect", "",
           "These checks exist, but none of them names a requirement, a project rule, a required check or a protected path. For each row choose what to do " +
           "with it and, in the same way as for findings, whether to do it **take along**, **later** or **no**:", "",
           "- **keep**: keep it and write down the promise it protects.",
           "- **remove**: remove it in the fix wave (only a gate that is not a hook, and not shared with another plugin: those can only be kept).",
           "- **remove, conditional on a promise test**: remove it only if a promise test that proves the same thing exists by then, is protected against silent change, and passes the automatic check that it really fails when the gate is taken away; " +
           "name the planned test (in the answer file: action `remove_conditional` and `tp_test` set to the test's full name, for example `plugins/x/tests/test_y.py::test_z`). " +
           "If that test does not exist, is not protected or fails that check by then, the row becomes **later**. A promise test does not exist yet at this point.",
           "- A hook can only be kept."]
    if not rows:
        out += ["", "None: every gate and hook of the plugin names what it protects."]
    else:
        out += ["", "| Id | Kind | Name | Where | Choices |", "|---|---|---|---|---|"]
        for r in rows:
            choice = "keep + write the promise, or remove, or remove conditional on a promise test" if r["removable"] else \
                ("keep + write the promise (keep only: it also serves other plugins)" if r["shared"] else "keep + write the promise (keep only)")
            cells = [r["id"], KIND_WORDS.get(r["kind"], r["kind"]), r["name"], r["source"], choice]
            out.append("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    return out + [""]


def _runs(d: dict) -> list[str]:
    n, model = len(d["scenarios"]), d["model_for_real_runs"]
    out = ["## 8. Model runs and the canary", ""]
    if model == "none":
        out += ["The plugin has no step that needs the real model, so no model runs are planned. Answer yes under `l3_budget` to continue."]
    else:
        out += [f"Model: **{model}** for the real runs; the instruction text is built with sonnet and every review is done by opus. "
                f"At least {MIN_RUNS_PER_SCENARIO} runs per scenario ({n} scenario(s), so at least {MIN_RUNS_PER_SCENARIO * n} runs) and more wherever the samples disagree, "
                "with no fixed upper limit; at the end one extra sample with sonnet per scenario, for information only. These runs cost money and time. "
                "Approve the budget under `l3_budget`."]
    cmds = d.get("outward_commands", [])
    out += ["", "The canary is one real trial of the converted plugin in a private throwaway repository with a private remote. It leaves the machine, "
            "so it stays visible and is approved here in advance" + (f"; it uses: {'; '.join(cmds)}" if cmds else "") + ". Approve under `canary`."]
    return out + [""]


def _questions(cov: dict) -> list[str]:
    return ["## 5. Questions for you", "",
            "Answer each key under `approvals` in the decisions file with yes or no.", "",
            "| Key | What yes means |", "|---|---|",
            "| truth_table | The table in section 3 is what the plugin does today. |",
            "| pins | The tests in section 4 may follow their text or be replaced as described. |",
            f"| promise_list | Go on with the {len(cov.get('acs', {}))} promises of section 2. |",
            "| l3_budget | The model and the number of runs of section 8 are approved. |",
            "| canary | The trial in a private throwaway repository may leave the machine. |",
            "| golden_edits | Optional, and **no** stops nothing. It only restricts: without a yes the runner is told not to change the recorded golden files and to leave that change to you in your own iterate; a yes grants nothing by itself, the existing approval path (an approved id of the unit) still applies, and the lock files, `approved_deltas.json`, `panel_authorization.json` and the freeze test stay out of reach. Your answer is recorded in `decisions.resolved.json` under `approvals`. |",
            "", "You may add free text under \"expectations\": anything you expect of the plugin that is not in the lists above.", ""]


def render(*, definition: dict, inventory: dict, coverage: dict, pins: dict, weight: dict, ac_texts: dict[str, str],
           finding_titles: dict[str, str], decisions_name: str, fingerprint: str = "", binding: dict | None = None,
           panel: dict | None = None, panel_applies: bool = False, retire: dict[str, str] | None = None) -> str:
    """The gate-1 document (markdown) for one plugin."""
    rows = weight_rows(weight)
    head = [f"# Gate 1 for {definition['plugin']}: what runs on its own after your answers", "",
            "One document, one answer file. Until you answer, the campaign waits. After you answer, it runs by itself and stops only for a real conflict.",
            f"Answers go into `{decisions_name}` (check it with the `decisions` command of this tool); the file holds one answer per question, finding and row below.",
            f"Check code of this document: `{fingerprint}`. The answers file carries the same code under `t0_fingerprint`.", ""]
    body = head + _inventory(inventory, coverage) + _promises(coverage, ac_texts) + binding_section(binding) + _truth_table(inventory, definition) + _pins(pins) \
        + _questions(coverage) + _findings(finding_titles, retire or {}) + _weight(rows) + panel_section(panel, panel_applies) + _runs(definition) \
        + ["## 9. How to answer", "", "1. Run this tool's `gate1` command with `--template` (no name needed) once to get the answer file with every answer empty; it is never overwritten.",
           "2. Fill in every answer; nothing may stay empty.", "3. Run the `decisions` command; it names whatever is missing or wrong. The answers must be your own: nobody else may fill the file in for you.",
           f"4. The check code at the top of this document (`{fingerprint}`) and the one in your answers file must be the same. If they differ, the plugin's results changed after this document was made: render the document again and answer again.", ""]
    text = "\n".join(body)
    return text + "\n" + glossary_section(text)
