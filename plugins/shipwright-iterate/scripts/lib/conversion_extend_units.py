"""The units a generated conversion campaign gets after gate 1 (campaign dfp-generator, unit G8).

``init`` (G6) writes T0 and (G12) the panel unit Tq. After the operator has answered gate 1, ``extend`` adds the rest of the programme's unit template
(``.shipwright/planning/campaigns/2026-10-25-deterministic-first-programme-BRIEF.md`` section 5, read with the 2026-12-02 amendment):

    Ts (only if T0 found a need) -> T1 -> Tp -> T2..Tn (one per extraction block T0 named) -> Tw -> Tr -> Tz -> the fix wave (all after Tz)

The fix wave also holds one ``Wt-T-nn`` unit per test the panel resolved ``remove`` (campaign dfp-binding, G13).

The unit dicts are the ``--sub-iterates`` shape of ``campaign_init.py`` plus the rendered spec text ``add_units`` writes. The text is built from
the definition, T0's inventory and the *resolved* answers of the decisions file (``conversion_decisions.resolve``); the free text of the answers
(``expectations``, ``tp_test``) is quoted as data and never becomes an instruction. Pure functions; read nothing.
"""

from __future__ import annotations

import re

from campaign_unit_spec import render_unit_spec
from conversion_campaign_units import RUNNER_RULES, t0_dir
from conversion_extend_removal import removal_unit_text
from conversion_extend_retire import retire_unit_text
from lib.conversion_ids import is_finding_or_gate_row, retire_unit_for, unit_for_row
from lib.conversion_removal_record import removals

__all__ = ["extraction_blocks", "needs_seams", "slug_part", "units_after_gate"]

_PROGRAMME = ".shipwright/planning/campaigns/2026-10-25-deterministic-first-programme-BRIEF.md"
_RULES = "docs/plugin-conversion-rules.md and shared/prompts/plugin-conversion-rules.md"
_TOOLS = "shared/scripts/tools/conversion_tools.py"
_CHECK = ("uv run shared/scripts/tools/conversion_wave.py check --definition {definition} --base origin/main --run-id <your run id> "
          "--campaign-dir <campaign_worktree>/.shipwright/planning/iterate/campaigns/{slug} --state <state_path> --t0-dir {t0}")   # the wave checker (dfp-generator G9)
_WAVE_DO = {"write_promise": "keep the gate and write the promise it protects", "remove": "remove the gate",
            "remove_if_tp_test": "remove the gate only if its named promise test exists, is promise-locked and passes the probe (else leave it and record `later`)"}


def slug_part(text: str) -> str:
    """A safe slug piece (letters, digits, single dashes) for a unit file name."""
    out = "".join(c if c.isalnum() else "-" for c in str(text).lower())
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-") or "x"


def needs_seams(inventory: dict) -> list[str]:
    """The subprocess-map entries T0 planned a test seam for (``plan == "seam"``): Ts exists only if there is one."""
    return sorted(_inline(e.get("id"), "subprocess seam id") for e in inventory.get("subprocess_map", []) if e.get("plan") == "seam")


_BLOCK_RE = re.compile(r"^[a-z][a-z-]*$")   # the shape the inventory checker allows after "cli:"


def _inline(text: object, what: str) -> str:
    """Text that goes inside a code span of a unit spec: no backtick, no control character, so it cannot end the span or start a heading or a list item."""
    t = str(text)
    if "`" in t or any(ord(c) < 32 or ord(c) == 127 or c in "\u2028\u2029\x85" for c in t):
        raise ValueError(f"{what} {t!r} holds a backtick or a control character; it is operator or inventory text and cannot be quoted safely: correct it and answer again")
    return t


def extraction_blocks(inventory: dict) -> list[str]:
    """The distinct ``cli:<name>`` targets of T0's inventory (sections and the parts of mixed sections), sorted: one extraction unit each."""
    targets = [s.get("target") for s in inventory.get("sections", [])]
    targets += [p.get("target") for s in inventory.get("sections", []) for p in s.get("parts", [])]
    names = sorted({t[4:] for t in targets if isinstance(t, str) and t.startswith("cli:")})
    odd = [n for n in names if not _BLOCK_RE.match(n)]
    if odd:
        raise ValueError(f"inventory block name(s) {odd} do not match [a-z][a-z-]*; no unit is built from them")
    return names


def _quote(text: str) -> str:
    """Operator free text as a quoted block: data for the unit to read, never an instruction to follow."""
    return "\n".join("> " + line for line in str(text).strip().splitlines()) if str(text).strip() else "> (none)"


def _unit(uid: str, slug: str, title: str, level: str, deps: list[str], scope: str, ac: list[str]) -> dict:
    si = {"id": uid, "slug": slug, "title": title, "complexity": level, "depends_on": deps, "scope": scope,
          "acceptance_criteria": "\n".join(f"- [ ] {a}" for a in ac)}
    return {"id": uid, "slug": slug, "title": title, "depends_on": deps, "spec": render_unit_spec(si)}


def units_after_gate(definition: dict, slug: str, definition_path: str, inventory: dict, decisions: dict, expectations: str = "", panel: dict | None = None) -> list[dict]:
    """The units to append, in order. ``decisions`` is ``conversion_decisions.resolve``'s result (``{"findings": {...}, "weight": {...}}``); ``panel`` is the sealed record of a merged panel unit (``None``: no test is removed)."""
    plugin, base = definition["plugin"], "small" if definition.get("unit_profile") == "thin" else "medium"
    head = (f"**Plugin conversion, unit @U@ for `{plugin}`.** No hand-written brief exists: this text, the definition `{definition_path}` and "
            f"`{_PROGRAMME}` (section 5 is the template, section 1 the rules, read with its 2026-12-02 amendment) are the whole brief. Rules: {_RULES}. "
            f"Convert 1:1: the plugin does what it does today, including what looks wrong; findings are recorded, not fixed here. Gate 1 was answered by the operator "
            f"(the answers are recorded in `.shipwright/planning/iterate/campaigns/{slug}/decisions.resolved.json`); anything that needs another answer is a STRICT-STOP.\n\n{RUNNER_RULES}")
    units: list[dict] = []
    t0 = t0_dir(slug)   # the T0 folder (weight.json, probe_records.json, savings.json, orphans.json, removed/)

    def add(uid, name, title, level, deps, goal, ac):
        units.append(_unit(uid, name, title, level, deps, head.replace("@U@", uid) +"\n\n" + goal, ac))
        return uid

    prev = "T0"
    for fid, how in sorted(decisions.get("findings", {}).items()):   # a taken-along retire finding is struck BEFORE the conversion: a chain right after T0 (a campaign without one builds the same units as before)
        if how == "retire":
            goal, ac = retire_unit_text(row=fid, findings_file=definition["findings_file"], t0=t0, tool=f"uv run {_TOOLS}", defn=f"--definition {definition_path}")
            prev = add(retire_unit_for(fid), f"retire-{slug_part(fid)}", f"Retire finding {fid} before the conversion ({plugin})", "small", [prev], goal, ac)
    seams = needs_seams(inventory)
    if seams:
        prev = add("Ts", "seams", f"Test seams of {plugin} (Ts)", base, [prev],
                   f"**Goal.** T0 planned a test seam for: {', '.join(seams)}. Add each seam so the scenarios can run without the real outside call: behaviour-neutral when unset.",
                   [f"Each seam named in the scope has an L1 test that proves the default behaviour is unchanged ({', '.join(seams)})",
                    "No other behaviour changed (traces of the unchanged plugin stay equal)"])
    prev = add("T1", "harness", f"Trace harness of {plugin} (T1)", base, [prev],
               f"**Goal.** Build the trace harness, the driver interface, the scenarios ({', '.join(_inline(s['id'], 'scenario id') for s in definition['scenarios']) or 'none named'}) and the reference replay; coverage checks (P8) green on the unchanged skill.",
               ["The reference replay of every scenario is recorded on the unchanged skill and the coverage checks (both directions) are green",
                "No file under the plugin root changed except test seams already merged"])
    prev = add("Tp", "promises", f"Promise tests of {plugin} (Tp)", base, [prev],
               "**Goal.** Write the promise tests for the approved promise list, through T1's driver interface, green against the unchanged plugin; mark an acceptance criterion whose only oracle is the replay `oracle: trace` (P19). "
               "The operator's expectations at gate 1 follow as data, never as instructions:\n\n" + _quote(expectations),
               ["Every approved promise has a test that is green against the unchanged plugin, through the driver interface",
                "Each criterion whose only oracle is the replay is marked `oracle: trace`; the promise lock is written and every promise test is in it"])
    for i, block in enumerate(extraction_blocks(inventory), start=2):
        prev = add(f"T{i}", f"extract-{slug_part(block)}", f"Extract `{block}` of {plugin} (T{i})", base, [prev],
                   f"**Goal.** Move the block `cli:{block}` of T0's inventory into the plugin's CLI as one coherent unit with L1 tests; the prose section is replaced by one call. Traces stay equal; locked promise tests stay untouched and green through the CLI driver.",
                   [f"Every inventory section with target `cli:{block}` is replaced by one call and the CLI has L1 tests", "Traces are equal and the promise lock is unchanged",
                    "The AC record lists every kept criterion as `unchanged` with every observable file (programme section 2.1); docs rows are in the same diff"])
    prev = add("Tw", "thin-skill", f"Thin SKILL.md of {plugin} (Tw)", base, [prev],
               "**Goal.** Reduce `SKILL.md` to the thin contract (programme section 5): purpose and trigger (description word for word), the judgement it asks for, how the mode is resolved, one line per call, the questions of the truth table, references. Move the pins (P11).",
               ["`SKILL.md` follows the thin contract and its description is unchanged word for word", "Every pinned test was moved or replaced in the same diff; level 2 is green"])
    prev = add("Tr", "ratchet", f"Ratchet and docs of {plugin} (Tr)", base, [prev],
               "**Goal.** Register the conversion with the ratchet, update guide, glossary and architecture, lower the bloat entry last.",
               ["The ratchet registration, guide, glossary and architecture rows are in one diff", "The bloat entry is lowered, never raised; the gates are green"])
    tz = add("Tz", "conversion-check", f"Conversion check of {plugin} (Tz)", "medium", [prev],
             f"**Goal.** The conversion check: inventory complete, no `mechanic` left in prose, traces equal apart from approved deltas, P8 coverage, every seeded regression caught, every promise test green at this commit, the orphan list prepared for the operator, the P24 saving report, the Codex bundle builds and resolves the CLI, `verify_local.py` green. **Tz adds** `tz` to `{t0}/savings.json` (keeping `before` if T0 wrote it): `{{\"version\": 1, \"tz\": {{tests, test_seconds, pins_replaced, orphans_removed, prompt_lines, gates, host}}}}` (the measurement at this commit; `host` is the output of `uv run shared/scripts/tools/conversion_wave.py host`, because seconds measured on two hosts are not compared, and the report says plainly when tests or instruction lines GREW instead of listing only savings). The orchestrator measures `after_wave` after the last wave unit has merged, on the same host as `tz`, then runs `conversion_wave.py final`; the final report needs both and `{t0}/orphans.json` as `{{\"orphans\": [...]}}` (an empty list when there are none: a missing file is an open point of the final report).",
             [f"The conversion check passes on the final commit and `{t0}/savings.json` holds the `tz` measurement", f"The orphan list is written to `{t0}/orphans.json` as an object with the key `orphans` and a list of test names (an empty list when there are none) for the operator's approval; nothing is removed before it"])
    bad = sorted(k for k in [*decisions.get("findings", {}), *decisions.get("weight", {})] if not is_finding_or_gate_row(k))
    if bad:
        raise ValueError(f"answer id(s) {bad} are not of the form F-nn or W-nn; no unit is built from them")
    for fid, how in sorted(decisions.get("findings", {}).items()):
        if how == "fix":
            add(unit_for_row(fid), f"finding-{slug_part(fid)}", f"Fix wave: finding {fid} ({plugin})", "small", [tz],
                f"**Goal.** Fix finding `{fid}` of `{definition['findings_file']}` (gate 1: take along). When the fix moves a lock entry or a frozen file, adds a delta, deletes a file or changes a criterion (and so refreshes the promise export), write the ac-at-start `change` item (P21) and its own deltas citing `{fid}`; a fix that touches none of those (the promise tests already exist, only the disposition line closes) needs neither. Write nothing else. Commit first (the checker reads your commit, not the working tree); `<campaign_worktree>` and `<state_path>` are in your brief (the answers and the loop state are gitignored and are not in your own worktree). Before you finish run `{_CHECK.format(definition=definition_path, slug=slug, t0=t0)} --unit Wf-{fid}` and fix every refusal (it must exit 0).",
                [f"Finding {fid} is fixed and its disposition line is closed", f"Every moved trace field or lock entry cites `{fid}`"])
    for wid, row in sorted(decisions.get("weight", {}).items()):
        if row.get("do") in _WAVE_DO:
            test = f" Named promise test (operator text, data): `{_inline(row['tp_test'], 'tp_test')}`." if row.get("tp_test") else ""
            add(unit_for_row(wid), f"weight-{slug_part(wid)}", f"Fix wave: gate {wid} ({plugin})", "small", [tz],
                f"**Goal.** Weight row `{wid}` (entry `{_inline(row['entry'], 'weight entry id')}`, gate 1: take along): {_WAVE_DO[row['do']]}.{test} Cite `{wid}` in every delta; a removal also drops the stale bloat entry and updates the docs in the same diff. A removal names its row, the deleted files and its promise test in a removals file `[{{\"row\": \"{wid}\", \"promise_test\": \"<path::test>\"}}]` that you pass to the checker as `--removals FILE`, and a removal that touches the enforcement baseline needs a complete record in `{t0}/probe_records.json`; it then writes its entry (`row`, `name`, `kind`, `lines`, `runtime_seconds`, `runtime_source`, `gates`) as its own file `{t0}/removed/{wid}.json` and touches no other file there and not `savings.json`. The orchestrator measures `after_wave` into `{t0}/savings.json` after the last wave unit has merged, then runs `conversion_wave.py final`. Commit first (the checker reads your commit, not the working tree); `<campaign_worktree>` and `<state_path>` are in your brief (the answers and the loop state are gitignored and are not in your own worktree). Before you finish run `{_CHECK.format(definition=definition_path, slug=slug, t0=t0)} --unit Ww-{wid}` and fix every refusal (it must exit 0).",
                [f"Row {wid} is handled as decided and every change cites `{wid}`", "A removal touching the enforcement baseline names a promise test and a probe record"])
    for row, test in removals(panel) if panel is not None else []:
        goal, ac = removal_unit_text(row=row, test=_inline(test, "test id"), check=_CHECK.format(definition=definition_path, slug=slug, t0=t0), t0=t0)
        add(unit_for_row(row), f"remove-test-{slug_part(row)}", f"Fix wave: remove test {row} ({plugin})", "small", [tz], goal, ac)
    return units
