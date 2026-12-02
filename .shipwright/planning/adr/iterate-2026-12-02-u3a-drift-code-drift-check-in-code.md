# Drift check in code: D1 term burst + order-free signal, D2 fit, D3 dedup (intent pyramid U3a)

Run `iterate-2026-12-02-u3a-drift-code`, campaign intent-pyramid unit U3a, brief rev 11 section 5.

## What was built

- `shared/config/ac_drift.json`: the ONE file with every threshold (D1 and D2).
- `shared/scripts/lib/ac_drift.py`: stdlib TF-IDF (log tf, smoothed idf over the catalog's criteria), D1, D3 merge.
- `shared/scripts/lib/ac_drift_fit.py`: D2 per criterion (nearest other FR, CAP sentence, non-goal words) and `precision_recall`.
- Audit check `I11` (`group_i_drift.py`, advisory, never `fail`): one entry per routed FR; I10's evidence for the same FR is attached to that entry instead of a second finding (D3). D2 is sweep-only: a count plus evidence on routed FRs. Without `intent.md` (or without the Capability column) the CAP and non-goal parts say "not applicable"; FR-to-FR fit still runs. The audit is the sweep: nothing in iterate calls it (that is U3c, which needs the operator's approval of the numbers below).
- No new dependency. No process is spawned by any test.

## D1 design

A criterion is flagged when BOTH hold: (1) term burst (S2): at least 3 terms that this FR's criteria repeat (>= 3 criteria, >= 4x the catalog rate) and that the FR's own name and description never use; (2) the order-free second signal: its cosine to the leave-one-out centroid of the other criteria is >= 0.25 AND its cosine to the FR's name and description is <= 0.10 (it sits in a tight group that is not what the FR says it is). An FR is routed at >= 6 flagged and >= 25 %.

## Second signal: S5 change point or leave-one-out centroid (the choice the spec asks for)

Chosen on the FR-01.01 fixture (in order and shuffled) and the clean FRs FR-01.02..09 only:

| second signal | FR-01.01 in order | FR-01.01 shuffled | false routes among FR-01.02..09 |
|---|---|---|---|
| S5 change point | routed (22 of 32) | NOT routed (0 flagged) | FR-01.02 (6 of 15) and FR-01.09 (7 of 16) routed in order |
| leave-one-out centroid | routed (17 of 32) | routed (17 of 32) | none (at most 2 flags in any FR) |

(Numbers are after the stemmer fix below; the choice was the same before it.)

**Choice: `loo_centroid`.** S5 needs the drift to be one contiguous block and loses it as soon as the order is shuffled; the centroid signal never reads position. The S5 code stays only so a test can show the table above; `second_signal` in the config selects it.

## What was held out, and what the held-out result says

Fixtures: `shipwright_catalog.md` (FR-01.01..09 verbatim) was the only data thresholds were set on (D1: all values written before any held-out run; D2: `other_cap_min` moved from 0.15 to 0.10 on FR-01.01 alone). The held-out sets are copies of webui and leadwright spec text with drift seeded in (nothing in those repos was edited):

- `webui_seeded` / `leadwright_seeded`: 8 criteria taken from one donor FR (its last 8), contiguous in webui, interleaved in leadwright.
- `webui_themed` / `leadwright_themed`: written after the first two failed, a themed block from one donor FR (10 scrollback-persistence criteria into webui FR-01.04; the 8 validator criteria of FR-04.45 into leadwright FR-04.05).

**D1 result on the held-out sets (one run each, configuration frozen, not tuned): no seed routes.** Flagged of seeded: webui_seeded 0 of 8 (FR of 21), leadwright_seeded 4 of 8 (of 21), webui_themed 1 of 10 (of 23), leadwright_themed 1 of 8 (of 21). The done-when line "held-out seeds route" is NOT met. Reading of the cause: the term-burst signal needs a theme that repeats in at least 3 criteria with 3 distinctive terms each; FR-01.01's drift is one 20-plus-criteria theme, the held-out seeds are 8-10 criteria and read more varied. A diagnostic run on the full webui and leadwright catalogs (after the result was known, nothing changed because of it) was no better (1 of 21, 2 of 21 flagged) and also routed FR-04.43 (a false route). D1 as specified therefore catches a large themed drift like the known case and nothing smaller. **No threshold was changed to make the seeds route**; whether to relax S2, to widen the seed set, or to lean on D2 and the AI reader (U3b) is the operator's call at the U3c decision.

## D2 per-criterion precision and recall (sweep, CAP sentences and non-goals from the fixtures)

TP/FP/FN over ALL criteria of the fixture (positives = seeded, for FR-01.01 AC13-22 and AC30-38 as the spec names them). "In FR" counts only flags inside the checked FR.

| fixture | with | flagged | TP | FP | FN | precision | recall | precision in FR |
|---|---|---|---|---|---|---|---|---|
| FR-01.01 (dev) | FR + CAP | 25 | 10 | 15 | 9 | 0.40 | 0.53 | 0.67 |
| webui_seeded | FR + CAP + non-goal | 10 | 5 | 5 | 3 | 0.50 | 0.63 | 0.63 |
| webui_themed | same | 12 | 4 | 8 | 6 | 0.33 | 0.40 | 0.67 |
| leadwright_seeded | same | 13 | 5 | 8 | 3 | 0.39 | 0.63 | 0.83 |
| leadwright_themed | same | 13 | 6 | 7 | 2 | 0.46 | 0.75 | 0.86 |

Without CAP sentences (FR-to-FR only) precision is 0.20-0.50 and recall 0.10-0.50: the CAP sentence is what carries the signal, so U3c depends on U2b's confirmed capabilities. FR-01.01 alone: 0 of 19 by FR-to-FR (no FR for profiles exists in the catalog; that is why it drifts). Per criterion the check is noisy outside the checked FR, so it stays sweep-only.

## Test cost (campaign rule)

Added: 19 in-process tests in `shared/scripts/tests/test_ac_drift.py` (0.75 s warm, about 30 s cold on Windows including pytest start) and 6 in `plugins/shipwright-compliance/tests/test_audit_group_i_drift.py` (about 1 s). Neither spawns a process. They select by diff (the files they cover) like every other test; no always-on suite, no scenario test. The fixtures are 5 text files (about 215 KB) plus 2 JSON files.

## Review findings and what was done

External plan review (glm, openai) and the external architecture review (glm approve, openai revise) are recorded in `external-plan-review-raw.json` and `architecture-review-raw.json` in the run folder. Accepted and done: define the I10-absent case (I11 stands on D1 alone; pinned by a test), state which fixtures chose the second signal and which were held out (above), and report TP/FP/FN (above). Rejected with reason: dropping the S5 code (a test needs it to demonstrate the choice), and folding I11 into I10 (the spec asks for a separate check deduplicated with I10; folding would change I10's existing advisory contract and `group_i_clusters` is already a sibling of an at-limit module).

## Real catalogs (read-only sweep, whole run under 0.4 s each)

`min_acs` is 6, the same as `route_min_flagged` (an FR with fewer criteria than the route needs can never route; it was 8 until the Stage-1 review pointed out it was an unstated extra gate). I11 says how many FRs it did not assess.

| catalog | criteria / FRs | FRs assessed (>= 6 criteria) | D1 routed |
|---|---|---|---|
| shipwright (this repo) | 377 / 24 | 24 | FR-01.01 (18 of 32) |
| webui | 446 / 54 | 24 | FR-01.19 (6 of 7; a folded FR, not read by a person) |
| leadwright | 293 / 61 | 16 | FR-04.43 (7 of 22), not read by a person; may be a real drift or a false route |

An FR below the floor is **not assessed**, never reported clean. One routed FR in each repo is not over-routing, but two of the three routed FRs outside shipwright are unverified: precision of the route is unknown until a person reads them (U3b).

## Stage-1 review

The Stage-1 spec reviewer returned REJECT on two points: the held-out routing item (not closable by tuning; it needs the operator's decision, recorded above) and the stray `min_acs` gate (fixed). It confirmed everything else and found the disclosure honest.

## Scope notes from the review

- "One finding per FR" holds inside I11: an FR that I10 and D1 both name appears once in I11 with both evidences. I10 still reports its own split evidence (its contract is unchanged); an FR only I10 names is not repeated in I11. An FR with no I10 evidence is reported on D1 alone (pinned by a test).
- A fault anywhere in I11 skips only I11 (pinned by a test): the other ten Group I findings survive.
- D2's only reader before U3c is the audit's sweep count; the per-criterion detail rides on routed FRs. It can move to U3c without change.
- Thresholds are revisited when U3c measures precision on real sweeps, not before; each value's source is the FR-01.01 plus FR-01.02..09 fixture (table above). Routed criterion text is third-party-quality content: U3b must frame it as untrusted data for the AI reader.
- Known small debts: `group_i_drift` calls `group_p._read_specs/_assign` (a public helper in group_p would be cleaner); `ac_drift_fit` loads a second copy of `ac_drift` by path (the audit's sentinel loader gives modules no sibling imports); the catalog is parsed twice in one audit (I10 and I11).

## Caveats the doubt review put on the held-out evidence

- **The D2 held-out table uses a CAP oracle.** Each held-out fixture has two CAP sentences, the host FR's and one the author wrote to describe the donor FR's theme (`intent_fixture.json`). So it is an upper bound for "a CAP exists that names the seed's subject", not an estimate for a real `intent.md` with many CAPs. Treat precision 0.33-0.56 as optimistic.
- Order of events, for the record: D1 values were written before any held-out run; `other_cap_min` was moved 0.15 to 0.10 on FR-01.01 before the first held-out D2 run; the two `*_themed` sets were created after the two `*_seeded` sets did not route; the test floors are copied from the held-out measurement (they pin it, they are not targets).
- A later code review found that the crude stemmer split profile/profiles and change/changes (the "es" rule); that was fixed as a correctness bug, after which everything above was re-measured (the held-out D1 outcome did not change, D2 moved by at most 0.08 precision). An FR with no name and no description is no longer assessed (a blank anchor made every criterion look off-topic).
- The spec text reads "S5 when ACs are contiguous, else centroid" as a per-FR switch; the code ships one global signal because S5 false-routes FR-01.02 and FR-01.09 and loses FR-01.01 when shuffled, so a per-FR switch has nothing to switch to.
- "One finding per FR" means one I11 entry per FR with I10's evidence attached; I10 still lists its own FRs (its contract is unchanged). If the operator wants I10 to stop naming an FR that I11 routes, that is a separate change.
