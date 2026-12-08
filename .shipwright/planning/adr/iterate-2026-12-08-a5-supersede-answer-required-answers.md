# A decision drop answers what it replaces and what it records

## Decision
`write_decision_drop.py` has no default for two answers: `--supersedes ADR-NNN[,…] | none` and
`--kind decision | finished-work`. Without both, nothing is written. The finalize bundle requires
`decision.supersedes` and `decision.kind` and checks them before any tool runs.

- Stored as `kind`, plus `supersedes` (targets) or `supersedes_none: true`. A separate key for
  "none" lets a release tool that predates the question still fold the drop.
- `finished-work` is folded with its full text and `Status: deprecated`, so the existing in-force
  index filter hides it.
- A drop without `kind` folds as a decision.
- Added beyond the spec: `finished-work` cannot name a replaced decision (the target would leave the
  in-force index with nothing in force in its place); a stored drop with contradicting answers is kept
  and reported. The same refusal covers a `(supersedes ADR-N)` title marker on `finished-work`.

## Frozen harness caller
`plugins/shipwright-changelog/tests/golden/scenario_support.py` is frozen by `golden.lock.json` and
called the writer without the answers. The operator approved the one-line change in chat; the entry in
`approved_deltas.json` carries the operator's words. No trace, lock or promise moved.

## Known consequences
- A release tool older than this change folds a `finished-work` drop as a decision (visible, not lost).
- A caller outside the shipped instructions that writes drops now fails until it passes both answers.
- A retry that changes an answer is a new drop, like any other changed field. A drop written before the
  questions has no answer to change: a retry of either kind matches it and records the answers on it.
- Pending finished-work drops still show in the local pending-drops summary until released.

## Internal Architecture Review
Verdict approve (opus). Taken: refuse `finished-work` with targets; ids are validated by the existing
target check; the size assertion goes because the ceiling report of unit C2 is live.

## Architecture Review
External: both approve. GLM medium "derive the kind instead of asking": rejected, the operator
required the answer and the rule is a judgement code cannot make.

## Internal Plan Review (opus)
Taken: bundle value shape is one string; refusal in the function; schema forbids both supersedes keys;
generalised warning text. Not taken: the iterate SKILL.md F3 row (SKILL.md files need operator
approval, and the row carries no command); marking pending finished-work rows in the local summary.

## External-Plan-Review-Findings
| Finding | Disposition |
|---|---|
| high (both): frozen harness caller has no rollout step | accepted: the run stops for operator approval; no escape hatch |
| high (openai): older aggregator indexes finished work as a decision | rejected: writer and aggregator ship together; the failure keeps the entry visible |
| medium (openai): validate values and combinations before side effects | accepted-and-fixed |
| medium (glm): retry of a pre-change drop duplicates it | accepted-and-fixed |
| medium (glm): existing bundle payloads now fail | accepted: payloads are per run and fail before any write |
| low: both supersedes keys; finished-work implies none | first fixed; second rejected, the spec wants an explicit answer |

## External-Code-Review-Findings
| Finding | Disposition |
|---|---|
| medium (openai): retry of a pre-change drop records no answers | accepted-and-fixed: the answers are written into the matching drop |
| medium (openai): a number as supersedes escapes validation as a crash | accepted-and-fixed |
| low (openai): supersedes_none false is consumed | accepted-and-fixed: drop kept and reported |
| low (glm): finished-work retry matches a pre-change drop | first rejected; reversed after the doubt review below: the retry matches and records the answers |
| low (glm): status line insertion could silently miss | rejected: the heading comes from the same renderer and a test pins the line |

## Doubt-Review-Findings
| Finding | Disposition |
|---|---|
| the finished-work refusal offers `--supersedes none` as a way out, leaving the replaced decision in force | accepted-and-fixed: the message sends a replacing run to `--kind decision` |
| a finished-work drop can retire a decision through the title marker | accepted-and-fixed in the writer and the bundle check; `successors()` is unchanged, so entries deprecated later keep replacing what they replaced |
| a finished-work retry after a plugin update duplicates the pre-change drop | accepted-and-fixed |
| a run still holding the old F3 text is refused | not changed: the refusal is loud, names the flags and writes nothing |
| a hand-edited drop with contradicting answers | not changed: it is kept and reported like a bad supersedes target |

## Self-Review
1. Spec compliance: pass. 2. Error handling: pass, refusals precede
writes. 3. Security basics: pass, ids matched by pattern. 4. Test quality: pass, new tests seen failing
first. 5. Performance: pass. 6. Naming and structure: pass, new logic in new modules. 7. Affected
boundaries: pass, writer to release to index probed.

## Confidence Calibration
Boundaries: drop JSON (writer, release, schema, WebUI reader which reads named keys only), decision
log, in-force index. Probes: command-line round trip on a CRLF log with non-ASCII text, finished work
then replaced (no finding); dry-run release over all 76 pending drops of this repository (none kept,
no finding). Not probed: a mixed-version install.
