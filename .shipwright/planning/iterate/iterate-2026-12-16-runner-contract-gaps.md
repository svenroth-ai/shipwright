# Iterate Spec: runner-contract-gaps

- **Run ID:** iterate-2026-12-16-runner-contract-gaps
- **Type:** change
- **Complexity:** medium (Stage 1 `small`; raised by the diff-driven `cross_component` flag because `campaign-mode.md` is touched)
- **Status:** built, in review

## Goal
A campaign sub-iterate runner can renew its own F5c entry after a fix round without an operator script, and may never edit a gate script; a unit whose lease was revoked is reassigned, not continued.

## Acceptance Criteria
- [ ] FR-01.28/AC167: after a fix round that changes code, the runner re-runs F0, rebuilds the F5 block and renews its F5c entry with `append_iterate_entry.py --replace` before its commit.
- [ ] FR-01.28/AC168: the runner never alters, replaces or skips a gate script; a blocking gate ends the unit with the gate's own reason.
- [ ] FR-01.28/AC169: a revoked lease ends that runner; the orchestrator reassigns the unit as a new attempt.

## Spec Impact
- **Classification:** modify
- **MODIFY** (existing FR changed): FR-01.28 - three acceptance criteria appended (AC167-AC169)

## Out of Scope
- Gap 3 of the request (the verify step checking that the recorded test count belongs to the commit under test). It needs a diff fingerprint in the F5 block and a new F11 check; proposed as its own iterate.
- Code enforcement of "never edit a gate script" (proposal from the architecture review: the orchestrator's merge step re-runs the lease check and refuses a unit diff touching gate-script paths not scoped in the unit spec, `frozen_authority.py` pattern). Proposed as a follow-up iterate with gap 3.
- Any change to the lease scripts or `loop_claim.py` themselves.

## Mini-Plan
1. `append_iterate_entry.py --replace` + `iterate_evidence_replace.py`: swap only the run's own evidence, refuse when the blob exists on `origin/main` or `origin/master`.
2. New reference `runner-fix-rounds-and-gates.md`; one binding line in `sub-iterate-runner.md` (file is under a bloat exception, 7 lines headroom); one sentence in `campaign-mode.md` (2 lines headroom); one sentence in `F5c.md`.
3. Tests: unit (6), contract text (4), one integration scenario through the CLI in a real git repo.
- **Alternative considered:** make evidence mutable until F6 commit (drop the byte-collision check). Rejected: it removes the guard for every caller, including a second runner racing on the same run name; an explicit flag keeps the default fail-closed.
- **Alternative considered:** leave replacement to the operator script. Rejected: that is the observed defect.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `append_iterate_entry.py` / `iterate_test_results.py` | F11 `test_results_evidence_check`, F5c readers | JSON evidence file `<run_id>.test-results.json` |

## Confidence Calibration
- **Boundaries touched:** the evidence file above (bytes are replaced, never reserialized).
- **Empirical probes run:** CLI round trip in a real git repo (round 1, stale round 2 refused, `--replace` accepted, merged blob refused) - PASSED; identical bytes with `--replace` is a no-op - PASSED; foreign run id refused - PASSED.
- **Test Completeness Ledger:** see the F5c entry (every behavior `tested`).
- **Confidence-pattern check:** probes after the one finding (missing import) found nothing further; coverage: 3 ACs, 11 tests.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run pytest shared/tests/test_runner_fix_round_integration.py` (the CLI is driven by subprocess)
- **Evidence path:** F0.5 surface_verification block

## External Plan Review
Both reviewers (GLM via OpenRouter, GPT via Codex CLI) answered `revise`. Reconciliation:
- **AC168 and AC169 are contract obligations, not code guarantees (GLM 2, GPT 1+2).** Accepted and now stated plainly: this iterate delivers the runner and orchestrator contract text plus tests that pin it; code enforcement (orchestrator re-runs the lease check, refuses a unit diff touching gate paths not named in its spec, accepts completion only from the current attempt) is the named follow-up. Existing lease fencing (`attempt_id`) already refuses a superseded attempt at the claim mechanics; nothing here changes that.
- **Default-branch guard (GLM 3, GPT 3):** already fail-closed after the architecture review: an `origin` with no resolvable default branch, or remotes without one named `origin`, refuses with the fix command; a repo with no remote at all cannot have published anything. The ref is local and may lag a fetch: stated in the code docstring.
- **Evidence and entry stay consistent (GPT 4):** config and pin validation now run BEFORE the swap; `--replace` requires `--blocks-from-results`; a failure after the swap is repaired by repeating the identical call (the evidence write is a no-op then and the entry completes). Test: `test_bad_pins_fail_before_the_evidence_swap`.
- **Ownership per run (GLM 5):** the evidence file is per run (`<run_id>.test-results.json`); the snapshot must name the run id (`test_replace_under_another_run_id_leaves_this_runs_evidence_alone`).
- **Not adopted:** identical-to-old-origin-blob (GLM 4): a renewed count that equals a merged blob of the same run id means the evidence is already final, refusal is correct. One helper module instead of inline (GLM 6): kept, because `iterate_test_results.py` is at the size limit.

## External Code Review
GLM `approve`, GPT `revise`. Adopted: the published-branch check now runs for EVERY `--replace` before either artifact is written (also when the local evidence file is missing or identical); `relative_to` failure raises the fail-closed error type; the gate contract is unconditional for the gate a runner runs (a unit that changes a gate edits the repository source while its attempt runs against the installed copy); step 4 says "after the amend"; the verifier-red case is split from claim/lease gates; the integration test now changes a summary block between rounds. Accepted as residual: the CLI reads the snapshot twice (blocks outside, evidence inside the lock) - predates this change; library callers of `replace=True` own the `--blocks-from-results` rule the CLI enforces.

## Final Doubt Round (reviewed commit ac145a28)
Spec and code reviewers passed at the final commit; the doubt reviewer raised one high, one medium and one low doubt. All three are fixed in the follow-up commit (not re-reviewed by the cascade; covered by the two new tests and the F0 run on the final tree):
- **High, entry and evidence from different rounds after a failed write:** `append_iterate_entry` keeps the previous evidence bytes and puts them back when anything after the swap fails; an OSError from the entry write becomes a clear error. A kill during the write itself stays possible and is stated in `F5c.md` (repeat any `--replace` call that did not exit 0).
- **Medium, snapshot read twice:** under `--replace` the entry's `test_completeness` and `surface_verification` must equal the blocks of the evidence being installed, else the call refuses and restores.
- **Low, stale remote ref:** `runner-fix-rounds-and-gates.md` step 3 now runs `git fetch origin` first.
