# Golden traces of shipwright-grade (dfp-grade T1)

Run: `iterate-2026-12-08-t1-grade-trace-harness`

## What was built

`plugins/shipwright-grade/tests/golden/`: scratch worlds, a launcher over the two existing seams of
`grade.run`, one replay driver (step `grade`), scenarios S1 to S5, oracles for FR-01.18 AC01 to AC09,
coverage checks P8a to P8c over a pinned copy of `SKILL.md`, five committed traces and the freeze test.
No lock is written; the promise unit writes it after the operator stop. No file the plugin runs changed.

## Rules that hold from here

- The baseline was recorded on the skill as of main commit `531add07e` (#1254 changed the Usage block
  while this unit ran). The T0 inventory hash of that section is older than the pinned prose.
- Not covered by any trace: the two session questions (pinned lines 197 to 201, finding F-13) and the
  licence line (line 124). A unit that moves or changes that behaviour first adds a scenario for it.
- Findings F-02 and F-03 are pinned as today's behaviour (S4 `company-github-asked`, S5
  `url-private-flag-alone`). Fixing them later changes those traces on purpose.
- Strings written by the compliance engine are in the traces unmasked: a rubric change turns them red.
  The local diff selection may not run the grade tests for such a change; CI does.
- The installed-plugin layout is not exercised; the real-model runs at the operator stops cover it.
- Finding F-12 (`grade.py .` grading the plugin itself) no longer holds after #1254: the prose now runs
  the script from the user's directory, and S1 `dot` records that.

## External-Plan-Review-Findings

Verdicts: GLM approve, GPT revise.

| Finding | Disposition |
|---|---|
| Files under the plugin root contradict acceptance criterion 2 (GPT, high) | rejected-with-reason: P9 and the definition's test roots require the harness in the plugin's test root; the criterion is read as "no file the plugin runs" |
| Replay goes through the seam, not the entry point (GPT, medium) | accepted-and-fixed: offline runs are repeated with `grade.py` itself and compared |
| Reverse coverage check unspecified (GPT, medium) | rejected-with-reason: unknown lines and unknown runs fail P8b, and every listed run is played |
| Cross-platform traces (GPT and GLM, medium) | accepted-and-fixed: recorded on Windows, replayed in WSL by F0 |
| `gh` refusal by name check only (GLM, medium) | accepted-and-fixed: the guard sits on `Popen` and logs the call |
| Rubric change not pinned (GLM, medium) | rejected-with-reason: a rubric change already fails the exact comparison and names the string |
| Dedicated fixture for `grade.py .`, pinned seam signature (GLM, low) | rejected-with-reason: S1 `dot` covers the first; a changed signature fails the launcher loudly |
| XDG config leaks into git (GLM, low) | accepted-and-fixed |

## Architecture Review

External: GLM approve, GPT approve (recorded full outputs, option A, is proportionate). Internal arms:
not run below medium complexity. Alternative considered and rejected by the author: relying on the
existing unit tests, which assert selected properties and not the whole output.

## External-Code-Review-Findings

Verdicts: GLM revise, GPT revise. Payload: the code diff without the generated traces and the pin.

| Finding | Disposition |
|---|---|
| Traces and pinned prose missing from the diff (both, high) | rejected-with-reason: left out of the review payload on purpose; they are committed |
| P8c accepts invented criteria (GPT, medium) | accepted-and-fixed |
| A failing run can pass the oracles (GPT, medium) | accepted-and-fixed: every run declares its exit code |
| Unknown `gh` command invisible (GLM, medium) | accepted-and-fixed |
| Pin not compared with the live skill (GLM, medium and low) | rejected-with-reason: P7 pins the prose at the stop; a later unit thins the live skill |
| Entry-point test failure not legible, scratch paths in errors (GLM) | rejected-with-reason: report equality covers `network_enabled`; the recorder masks the scratch root |

## Internal review cascade

Spec review: pass (three rounds, last on `b77137a30`). Code review round 1: one medium, three low, all
fixed. Round 2: one medium (a real `gh` call refused but not logged), one low (truth-table cells counted,
not compared), both fixed in `d8eb21c1a`; round 3 on that commit: none open. Doubt review round 1: one
high, two medium, three low. Rounds 2 and 3 (last on `d8eb21c1a`): none open. The spec reviewer's round
limit was used up, so it did not see the last 14 changed lines.

| Doubt | Disposition |
|---|---|
| Session questions and licence line not replayed (high) | rejected-with-reason: no command or input exists for them and this unit may not change the plugin; the limit is written above |
| Masked commit ids and dates (medium) | accepted-and-fixed: checked unmasked by the oracle |
| Installed layout not exercised (medium) | rejected-with-reason: outside what the harness freezes (P7a) |
| JSON byte form, unfrozen oracle inputs (low) | accepted-and-fixed |
| Cross-OS evidence (low) | accepted-and-fixed: F0 in WSL on the committed traces |

## Self-Review

1 Spec compliance pass. 2 Error handling pass. 3 Security basics pass. 4 Test quality pass.
5 Performance pass (about a minute for the golden tests). 6 Naming and structure pass. 7 Boundaries n/a.
8 Test hygiene pass.
