# The grade skill is the thin contract plus two references (dfp-grade Tw)

Run: `iterate-2026-12-08-tw-grade-thin-skill`

## What was built

`skills/grade/SKILL.md` keeps purpose and trigger (description word for word), the cross-repo contract
section unchanged, how the mode is resolved, the one command with exit codes and flags, accepted targets
and what leaves the machine, and the optional session questions. Explanation moved to
`references/how-it-grades.md` and `references/safety.md`. No runtime code changed.

## Where each removed statement now lives

| Old section of `SKILL.md` | Statement | New home |
|---|---|---|
| Authoritative vs heuristic | which target counts as which mode (healthy `.shipwright/`, event log and matrix; corrupt, partial, stale) | `SKILL.md`, "How the mode is resolved" |
| Authoritative vs heuristic | what each mode computes, equality with the dashboard grade, staleness detection, fail-safe fallback | `references/how-it-grades.md`, "Authoritative vs heuristic" |
| Scope in this version | "Local path or URL" (accepted forms, throwaway clone, `--no-clone`) | `SKILL.md`, "Targets and what leaves the machine" (verbatim) |
| Scope in this version | "Local path: local-only by default; a public github.com URL: network-on" | `SKILL.md`, "Targets and what leaves the machine" (verbatim) |
| Scope in this version | "Scored locally" and "Scored with `--allow-network`", change reconciliation always n/a | `references/how-it-grades.md`, "Which dimensions are scored" (verbatim) |
| Scope in this version | the heading with the milestone label "G4" | dropped: history, no statement |
| Usage | "The grade is deterministic ... sampled/truncated" | `references/how-it-grades.md`, "Determinism and sampling" (verbatim) |
| Safety | git and `gh` hardening, untrusted input, XML parser, degradation, caps, untrusted-clone hardening | `references/safety.md` (verbatim) |

## Rules that hold from here

- The cross-repo contract stays in `SKILL.md`: `shared/tests/test_cross_repo_contract_documented.py` reads
  that file only. These ten tests are the pins of this skill; none moved.
- The statements finding F-14 calls stale moved unchanged: the two about `git` and `gh` calls are now in
  `references/safety.md`, the root-level event log one is under "How the mode is resolved". F-14 fixes them later.
- The event-log name stays in `SKILL.md`, so the two reference registries are unchanged.
- The conversion definition's `prose_inputs` and T0's inventory still name `SKILL.md` only (both are in the
  freeze set). The conversion check unit must read the two reference files as the moved sections.
- The acceptance-criteria record was superseded once before the first code commit: the first version listed a
  shared registry file that the final change does not touch.

## External-Plan-Review-Findings

| Finding | Answer |
|---|---|
| glm medium: moved phrases may be pinned by path | accepted: searched; only the frozen inventory and coverage map name old headings, and they read the pinned copy |
| glm medium: references may need registration | rejected: relative links are enough; the Codex bundle build was run and contains both files |
| openai medium: the contract section may not belong in a thin file | rejected: the campaign brief says it stays |
| openai medium: references need read conditions at the point of use | accepted: linked where used, with a read condition each |
| openai medium: search pins and run level 2 | accepted: done |

## Architecture Review

External, both reviewers: approve, no findings. Nothing permanent is added.

## External-Code-Review-Findings

| Finding | Answer |
|---|---|
| openai medium: target and network detail should leave the skill | rejected: the brief keeps what a run needs about consent in the skill |
| openai medium: the `test_clone.py` and `test_resolve_target.py` pins did not move | rejected: they are pointers to code tests inside the unchanged contract section, not tests that read the prose |
| glm low (2): confirm pins, questions and level 2 | confirmed: questions are in the skill, contract and golden tests pass |

## Doubt review

| Doubt | Answer |
|---|---|
| medium: the conversion check reads only `SKILL.md` and the old headings, so the split could be misread as lost sections or saved lines | accepted: the handover is written into the findings file under "Notes for later units", where that unit reads |

## Pull request review (blocked, then fixed)

| Finding | Answer |
|---|---|
| the untrusted-input and clone rules are no longer always in the skill's context | accepted: `SKILL.md` has a short "Safety" section again (read-only, no shell, stripping, clone allowlist), each line checked against the code; the full text stays in `references/safety.md` |
| no test run is shown for the diff | run on the tree with that section: 55 passed (`shared/tests`: cross-repo contract, events reference guard, documented script environment, shipwright paths); 71 passed (grade golden and promise suites, report model contract). CI runs every test on the head |

Three sentences of the moved safety text claim more than the code does (finding F-17); the new section states only
what holds, and the reference is not reworded here.

Reviews of that commit (spec, code and doubt: pass):

| Finding | Answer |
|---|---|
| doubt medium: the `gh` gating sentence of the reference is also too wide | accepted: added to F-17 as (c) |
| code low: skill and reference differ; old line numbers in the findings file | accepted: both written into the findings file |
| code low: clone rules are partly repeated | rejected: the pull request review asked for them in the safety section |
| doubt low: the reference behind the safety section has known overclaims | deferred with F-17 |
| doubt low: name the session questions in a read condition | rejected: optional; the link sits next to that judgement |

The external reviews were not repeated for the safety section.

## Self-Review

All items pass or do not apply; payload in the run folder.

## Confidence Calibration

Not required: small, no input/output boundary touched.
