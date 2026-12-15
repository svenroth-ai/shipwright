# Evidenced review rounds preserve the rejection history

## Scope

Bug fix restoring FR-01.11/AC11 and FR-01.11/AC13. The recorder accepted a completed internal review without a verdict, discarded evidence on rejected rows, and made every result after a rejection a forced correction.

## Acceptance checks

1. An evidenced Stage-1 or Stage-2 rejection followed by a new evidenced rejection or pass on a later descendant commit needs no forced correction. Each superseded round stays readable in order; the current review remains one object.
2. A completed internal result requires the matching reviewer reply and a pass verdict. A rejection cannot be passed on the same commit or hidden by another review. A pass cannot be replaced through the normal recording path.
3. Existing review histories remain readable. Force is still an explicit correction; the recording tool does not impose the pipeline's retry limits.

## Mini-plan

Keep a flat history inside the current row and check evidence, ancestry and immutability under the existing record lock. Check active results at F11 and update recording instructions. A list of active rows was rejected because it breaks every reader of the current row; retaining only canonical raw reply files loses findings when those files are reused.

## Architecture Review

Both reviewers approved retaining the current row and adding a flat history. The plan review asked for explicit handling of older records, ancestry, and immutable passes. `superseded` is additive and older rows without it stay readable. An unrelated commit is not a successor. A current pass blocks every ordinary replacement, including one on a descendant. For a rejected row, a new reply must name the reviewed commit. F11 tests cover reading a successor pass with the prior rejection still recorded.

## Internal Architecture Review

Ran: yes. The reviewer confirmed that the existing locked record is the smallest compatible approach. It requires a real successor verified against the reviewer's reply, rather than a later timestamp.

## Internal Plan Review

Ran: yes. The reviewer asked to separate archival readability from current F11 acceptance, test two rejections followed by a pass, and keep the explicit correction path intact. The older record schema remains readable; the current delivery checks require current evidence.

## Confidence Calibration

- **Boundaries touched:** recorder CLI, its structured reviewer payloads, on-disk review record, Git ancestry and F11 review validation.
- **Empirical probes:** real CLI round trips with distinct commits, including rejected, unrelated and missing commit candidates; then F11 reads the same record.
- **Test Completeness Ledger:** `shared/tests/test_review_round_history.py` exercises permitted new rounds, retained rejections, missing evidence or verdict, ancestral ordering and immutable passes.
- **Confidence-pattern check:** exercise the producer and consumer of the recorded JSON, not only an in-memory return value. Existing consumer tests continue to exercise single-object access.
