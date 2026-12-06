"""The body of ``audit-report.md``: questions first, failures as found -> why -> fix (intent pyramid U6d).

``audit_report.render_markdown`` writes the header (title, ``Generated:``, ``Project:``) itself and
hands the rest to :func:`body`. The header is not negotiable: ``audit_freshness.mark_audit_report_stale``
inserts its banner after the ``Generated:`` and optional ``Project:`` lines.

Reading order, by what a person needs first:

1. one bold sentence with the result;
2. a table of the plain questions the audit asks, with how each came out;
3. the failures (and the advisories, which pass but carry a fix), each as what was found, why it
   matters and the fix;
4. the checks that passed, folded;
5. everything that did not run, as ONE folded line without any fix command.

Only a check with ``status == "skip"`` and a group the registry skipped are folded as "did not run".
A failed or crashed check is never folded: it is in the failures section whatever its source.
The "why" is a code-owned sentence per group (:data:`GROUPS`); ``Finding`` has no such field and a
group nobody described gets a generic sentence, never an empty one.
"""

from __future__ import annotations

from scripts.audit.audit_adapters import SOURCE_PREVENTIVE_RERUN, Finding

#: group letter -> (the plain question the group asks, why a failure there matters)
GROUPS: dict[str, tuple[str, str]] = {
    "A": ("Do the files and paths the framework relies on exist and parse?",
          "A missing or unreadable artifact makes every later check unreliable."),
    "B": ("Do the configuration files and the event log agree with each other?",
          "Config and events that disagree mean the recorded pipeline state cannot be trusted."),
    "C": ("Do the specs, plans and iterate records tell the same story?",
          "Planning files that disagree make builds and reviews work from different truths."),
    "D": ("Is every requirement backed by recorded work and traceability?",
          "A requirement with no recorded work or test is a claim nobody has checked."),
    "E": ("Are the generated compliance documents current?",
          "A stale document shows a past state as if it were today's."),
    "F": ("Are the architecture decision records well formed?",
          "A broken decision record loses the reason behind a past choice."),
    "G": ("Are the agent docs fresh compared with recent work?",
          "Stale agent docs mislead the next session."),
    "H": ("Does the code stay within the bloat policy?",
          "A file that outgrows its limit gets hard to review and to change."),
    "I": ("Are the requirements written so that they can be checked?",
          "A requirement that cannot be checked cannot be proven."),
    "P": ("Does the declared product intent match the requirements?",
          "Requirements outside any declared capability drift away from what the product is for."),
}
_GENERIC = ("Do the checks of this group pass?", "The check reports a drift the framework cannot resolve by itself.")
_SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def _is_advisory(f: Finding) -> bool:
    return f.status == "pass" and f.detail.startswith("advisory")


def _is_failure(f: Finding) -> bool:
    return f.status not in ("pass", "skip")          # "fail" and anything unknown is a failure, never folded


def _sort_key(f: Finding) -> tuple:
    return (f.group, _SEVERITY_ORDER.get(f.severity, 99), f.check_id)


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def result_sentence(findings: list[Finding], groups_skipped: list[tuple[str, str]], import_gate_error: str) -> str:
    """The one bold line at the top."""
    if import_gate_error:
        return "**The audit did not run: a required verifier symbol has drifted (see the first failure).**"
    if not findings and not groups_skipped:
        return "**No checks were collected: nothing was audited.**"
    failed = [f for f in findings if _is_failure(f)]
    ran = [f for f in findings if f.status != "skip"]
    not_run = sum(f.status == "skip" for f in findings) + len(groups_skipped)
    tail = f" {not_run} did not run." if not_run else ""
    if failed:
        groups = len({f.group for f in failed})
        return f"**{_plural(len(failed), 'check')} failed, in {_plural(groups, 'group')}, out of {len(ran)} that ran.{tail}**"
    if not ran:
        return f"**No check ran.{tail}**"
    return f"**All {len(ran)} checks that ran passed.{tail}**"


def question_table(findings: list[Finding], groups_skipped: list[tuple[str, str]]) -> list[str]:
    """One row per group: the plain question and how it came out."""
    skipped_groups = {g for g, _reason in groups_skipped}
    letters = sorted({f.group for f in findings} | skipped_groups)
    if not letters:
        return ["_(no findings collected)_", ""]
    lines = ["| Group | Question | Result |", "|---|---|---|"]
    for letter in letters:
        mine = [f for f in findings if f.group == letter]
        failed = sum(_is_failure(f) for f in mine)
        ran = sum(f.status != "skip" for f in mine)
        skipped = len(mine) - ran
        if failed:
            result = f"{failed} of {ran} failed" + (f", {skipped} did not run" if skipped else "")
        elif ran:
            result = f"{ran} passed" + (f", {skipped} did not run" if skipped else "")
        else:
            result = "did not run"
        lines.append(f"| {letter} | {GROUPS.get(letter, _GENERIC)[0]} | {result} |")
    lines.append("")
    return lines


def _failure_block(f: Finding) -> list[str]:
    _question, why = GROUPS.get(f.group, _GENERIC)
    origin = "re-run of a preventive gate" if f.source == SOURCE_PREVENTIVE_RERUN else "detective check"
    fix = f"`{f.suggested_iterate_cmd}`" if f.suggested_iterate_cmd else "no command suggested; open the check and decide."
    return [
        f"### {f.check_id}: {f.name}",
        "",
        f"_Group {f.group}, severity {f.severity}, {origin}._",
        "",
        f"- **Found:** {f.detail or f.name}",
        f"- **Why it matters:** {why}",
        f"- **Fix:** {fix}",
        "",
    ]


def _not_run_line(findings: list[Finding], groups_skipped: list[tuple[str, str]]) -> list[str]:
    parts = [f"group {g}: {reason}" for g, reason in sorted(groups_skipped)]
    parts += [f"{f.check_id}: {f.detail or 'skipped'}" for f in sorted(findings, key=_sort_key) if f.status == "skip"]
    if not parts:
        return []
    total = len(parts)
    return ["<details>", f"<summary>Did not run ({total})</summary>", "", "; ".join(parts), "", "</details>", ""]


def body(findings: list[Finding], groups_skipped: list[tuple[str, str]], import_gate_error: str,
         fixes_applied: list[str]) -> list[str]:
    """Everything after the header block."""
    failures = sorted((f for f in findings if _is_failure(f)), key=_sort_key)
    advisories = sorted((f for f in findings if _is_advisory(f)), key=_sort_key)
    passed = sorted((f for f in findings if f.status == "pass" and not _is_advisory(f)), key=_sort_key)
    lines = [
        "",
        result_sentence(findings, groups_skipped, import_gate_error),
        "",
        "## What this audit asks",
        "",
        *question_table(findings, groups_skipped),
    ]
    if import_gate_error or failures:
        lines.extend(["## Failures", ""])
        if import_gate_error:
            lines.extend([
                "### The audit aborted before any group ran", "",
                "- **Found:** a required verifier symbol has drifted:", "", "```", import_gate_error, "```", "",
                "- **Why it matters:** no group ran, so this report says nothing about the project.",
                "- **Fix:** restore the missing verifier symbol, then run the audit again.", "",
            ])
        for f in failures:
            lines.extend(_failure_block(f))
    if advisories:
        lines.extend(["## Advisories (passed, with a fix worth doing)", ""])
        for f in advisories:
            fix = f" Fix: `{f.suggested_iterate_cmd}`" if f.suggested_iterate_cmd else ""
            lines.append(f"- **{f.check_id}** ({f.group}): {f.name}. {f.detail}{fix}")
        lines.append("")
    if passed:
        lines.extend(["<details>", f"<summary>Passed ({len(passed)})</summary>", ""])
        lines.extend(f"- {f.check_id} ({f.group}): {f.name}" for f in passed)
        lines.extend(["", "</details>", ""])
    lines.extend(_not_run_line(findings, groups_skipped))
    if fixes_applied:
        lines.extend(["## Fixes Applied", "", *(f"- {p}" for p in fixes_applied), ""])
    return lines
