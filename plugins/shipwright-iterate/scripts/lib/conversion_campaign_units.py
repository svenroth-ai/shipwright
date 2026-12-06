"""The units a generated conversion campaign starts with (campaign dfp-generator, unit G6).

``init`` writes **T0 only**: Tp would otherwise write promise tests for a promise list nobody approved, and Ts exists
only if T0 finds a need. Everything after T0 waits for gate 1 and is appended by ``extend`` (G8). The unit dicts are the
``--sub-iterates`` input of ``campaign_init.py`` (``id``, ``slug``, ``title``, ``scope``, ``acceptance_criteria``,
``complexity``, ``depends_on``); the generated ``UNITS.json`` is exactly this list, so it can be read back and diffed.

T0's output files live under ``t0_dir(slug)``, a TRACKED path (the campaign directory is gitignored and a per-unit worktree is cleaned up, so
data kept there would never reach T0's PR or the gate-1 document of G7, which renders from these files).
"""

from __future__ import annotations

__all__ = ["BINDING_MARKER", "BINDING_VERSION", "T0_OUTPUTS", "campaign_slug_for", "t0_dir", "t0_unit", "units_for"]

#: The files T0 writes, relative to ``t0_dir(slug)``: one per G5 tool, the shape the tool prints with ``--json``.
T0_OUTPUTS = {
    "inventory": "inventory.json",
    "coverage": "coverage.json",
    "pins": "pins.json",
    "weight": "weight.json",
    "binding": "binding.json",
}
#: ``init`` writes this file into the campaign directory (G11): a campaign that has it must hold ``binding.json`` before gate 1; one created before G11 has
#: no such file and reads the binding data as "not run" (keeps its fingerprint, extends with no test removals). ``conversion_report.BINDING_MARKER`` is the same name (a test pins them).
BINDING_MARKER = "binding_version.json"
BINDING_VERSION = 1
_TOOLS = "shared/scripts/tools/conversion_tools.py"
_PROGRAMME = ".shipwright/planning/campaigns/2026-10-25-deterministic-first-programme-BRIEF.md"


def campaign_slug_for(definition: dict) -> str:
    """``dfp-<plugin>`` with the ``shipwright-`` prefix dropped, the same stem the definition's findings file uses."""
    return "dfp-" + str(definition["plugin"]).removeprefix("shipwright-")


def t0_dir(slug: str) -> str:
    # next to the findings file (``.shipwright/planning/campaigns/``): generated data lives beside the source it comes from
    return f".shipwright/planning/campaigns/{slug}-t0"


def t0_unit(definition: dict, slug: str, definition_path: str) -> dict:
    """The one unit ``init`` writes. Complexity follows the definition's ``unit_profile`` (``thin`` = small, else medium)."""
    out = t0_dir(slug)
    tool = f"uv run {_TOOLS}"
    defn = f"--definition {definition_path}"
    inv, cov, pins, wgt, bnd = (f"{out}/{T0_OUTPUTS[k]}" for k in ("inventory", "coverage", "pins", "weight", "binding"))
    scope = f"""**Plugin conversion, unit T0 (inventory) for `{definition['plugin']}`.** No hand-written brief exists for this campaign; this text and the definition are the whole brief. Read FIRST: `{_PROGRAMME}` (rules in section 1, T0's row in section 5) and `docs/plugin-conversion-rules.md` with `shared/prompts/plugin-conversion-rules.md`. The definition is `{definition_path}`; it names the plugin root `{definition['plugin_root']}`, the skill `{definition['skill_path']}`, the requirements in scope ({', '.join(definition['scope_frs'])}), the test roots ({', '.join(definition['test_roots'])}) and where the gates and hooks are found.

**Goal.** Record what the plugin does today, without changing it (P17: a 1:1 conversion). T0 changes no plugin file. Run the conversion tools against the definition and keep their output as data under `{out}/`:
- `{tool} inventory {defn} --data {inv} --refresh` (start `{inv}` as `{{}}`): the prose sections, the truth table, the subprocess map. Every section the refresh adds is `unclassified`; classify each one.
- `{tool} coverage {defn} --json > {cov}`: every acceptance criterion of the requirements in scope and every scenario, and the test that asserts it.
- `{tool} pins break {defn} --baseline --json > {pins}` (heavy: it takes a slot of the host pool): the test files that pin the prose (P11).
- `{tool} weight {defn} --json > {wgt}`: every gate, verifier, check and hook, each with its anchor or flagged as weight without a promise.
- `{tool} binding {defn} --json > {bnd}` (it reads the test files by AST and runs nothing): one class per test (`orphan`, `bound`, `gate_or_hook`, `uncertain`, `module_anchored`, `candidate`) and the chain from each requirement in scope to its capability and from each criterion to a test that is not statically skipped. It exits 0 once the data is written; a gap in the chain is not a T0 failure, gate 1 refuses to render while one is open (`{tool} binding {defn} --check` shows it).

Then open the findings file `{definition['findings_file']}` (one `Disposition:` line per finding, format of the rules document), list the proposed promise list read as the plugin's acceptance criteria in plain words, and record the P24 "before" measurement. Findings are written down, never fixed here. Anything that needs the operator's answer is not asked: it becomes a finding or a STRICT-STOP. T0 ends at gate 1: nothing after T0 exists yet, and the campaign loop is held open until the operator has answered the gate document."""
    return {
        "id": "T0", "slug": "inventory", "title": f"Inventory of {definition['plugin']} (T0)",
        "complexity": "small" if definition.get("unit_profile") == "thin" else "medium", "depends_on": [],
        "scope": scope,
        "acceptance_criteria": "\n".join([
            f"- [ ] `{out}/` holds the five tool outputs, each produced by the command named in the scope, none edited by hand, and `git ls-files {out}` lists all five on T0's branch",
            "- [ ] No file under the plugin root changed (git diff against the base names none)",
            f"- [ ] `{definition['findings_file']}` exists and every finding in it carries one `Disposition:` line",
            "- [ ] The proposed promise list is written in plain words, one line per acceptance criterion in scope",
            "- [ ] The AC record lists every criterion it touches as `unchanged` (programme section 2.1)",
        ]),
    }


def units_for(definition: dict, slug: str, definition_path: str) -> list[dict]:
    """The unit list ``init`` writes: T0 only."""
    return [t0_unit(definition, slug, definition_path)]
