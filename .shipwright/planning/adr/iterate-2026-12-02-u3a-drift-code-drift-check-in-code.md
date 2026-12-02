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

Fixtures: `shipwright_catalog.md` (FR-01.01..09 verbatim) was the only data thresholds were set on (D1: all values written before any held-out run; D2: `other_cap_min` moved from 0.15 to 0.10 on FR-01.01 alone). The held-out sets are webui spec text (public, copied with drift seeded in; nothing in that repo was edited) and two SYNTHETIC sets that only have the shape of a private repo's catalog (invented harbour text, 13 own criteria plus 8 interleaved from a donor FR, no sentence, name or identifier taken from it):

- `webui_seeded` / `leadwright_seeded` (synthetic): 8 criteria taken from one donor FR, contiguous in webui (its last 8), interleaved in the synthetic set (positions 3, 6, 9, 12, 15, 18, 20, 21 of 21).
- `webui_themed` / `leadwright_themed` (synthetic): a themed block from one donor FR (10 scrollback-persistence criteria into webui FR-01.04; 8 refrigerated-cargo alarm criteria into the synthetic FR-07.02). The themed pairs were written after the seeded pairs did not route.

**Done-when changed by the operator (campaign.md "Operator decisions 2026-12-02"): "held-out seeds route" became "held-out seeds measured and reported". The measured gap below is U3c's baseline; no threshold was tuned.**

**D1 result on the held-out sets (one run each, configuration frozen, not tuned): no seed routes.** Flagged of seeded: webui_seeded 0 of 8 (FR of 21), webui_themed 1 of 10 (of 23), synthetic leadwright_seeded 0 of 8 (of 21), synthetic leadwright_themed 0 of 8 (of 21). Reading of the cause: the term-burst signal needs a theme that repeats in at least 3 criteria with 3 distinctive terms each; FR-01.01's drift is one 20-plus-criteria theme, the held-out seeds are 8-10 criteria and read more varied. A diagnostic run on the full webui catalog (after the result was known, nothing changed because of it) was no better (1 of 21 flagged). D1 as specified therefore catches a large themed drift like the known case and nothing smaller. **No threshold was changed**; fine drift (scattered 1-2 foreign criteria) is U3c's work, with this as its baseline. An earlier draft copied private text; it was withdrawn and replaced with synthetic text (the numbers here are the synthetic ones).

## D2 per-criterion precision and recall (sweep, CAP sentences and non-goals from the fixtures)

TP/FP/FN over ALL criteria of the fixture (positives = seeded, for FR-01.01 AC13-22 and AC30-38 as the spec names them). "In FR" counts only flags inside the checked FR.

| fixture | with | flagged | TP | FP | FN | precision | recall | precision in FR |
|---|---|---|---|---|---|---|---|---|
| FR-01.01 (dev) | FR + CAP | 25 | 10 | 15 | 9 | 0.40 | 0.53 | 0.67 |
| webui_seeded | FR + CAP + non-goal | 10 | 5 | 5 | 3 | 0.50 | 0.63 | 0.63 |
| webui_themed | same | 12 | 4 | 8 | 6 | 0.33 | 0.40 | 0.67 |
| leadwright_seeded (synthetic) | same | 12 | 8 | 4 | 0 | 0.67 | 1.00 | 0.89 |
| leadwright_themed (synthetic) | same | 11 | 8 | 3 | 0 | 0.73 | 1.00 | 0.89 |

Without CAP sentences (FR-to-FR only) precision is 0.20-0.50 and recall 0.10-0.50: the CAP sentence is what carries the signal, so U3c depends on U2b's confirmed capabilities. FR-01.01 alone: 0 of 19 by FR-to-FR (no FR for profiles exists in the catalog; that is why it drifts). Per criterion the check is noisy outside the checked FR, so it stays sweep-only.

## Test cost (campaign rule)

Added: 21 in-process tests in `shared/scripts/tests/test_ac_drift.py` (0.5 s warm, about 30 s cold on Windows including pytest start) and 11 in `plugins/shipwright-compliance/tests/test_audit_group_i_drift.py` (about 1 s). Neither spawns a process. They select by diff (the files they cover) like every other test; no always-on suite, no scenario test. The fixtures are 6 text files (about 225 KB) plus 2 JSON files.

## 3f-bis round 1 follow-ups (code and doubt review, one commit)

- **17 vs 18 of 32 for FR-01.01:** the fixture catalog holds FR-01.01..09 only (164 criteria), the real shipwright catalog about 377. The inverse document frequency and the burst rate (`burst_lift`) are computed over the catalog, so the same FR flags 17 criteria in the small corpus and 18 in the full one. Neither number is a threshold; both route.
- **Floors:** in the known-case test the whole-catalog precision floor EQUALS the measured value (10 flagged-and-drift of 25 flagged, an integer ratio, no float noise; a margin would hide a real loss); the recall floor and the in-FR precision floor have a margin below theirs. The held-out floors pin the synthetic and webui measurements (see the tables), all with a margin, and are not targets.
- **Order-free sums (D4):** every float sum in D1/D2 is `math.fsum` (exactly rounded), so shuffling the catalog gives the same flags, evidence and D2 reports; the test compares them to the 3 decimals the evidence carries (test `test_every_float_sum_is_order_free...`). Exact identity on another platform, right at a threshold, is NOT claimed (`log` and `sqrt` are the platform's). `change_point` still reads position by design.
- **Terse-named clean FR (D2, dev fixture `terse_coherent.md`, not held-out):** FR-08.01 is named "Alerts", described "Alerts.", and all 10 criteria are on topic. Result: it ROUTES (6 of 10 flagged); the two clean FRs beside it do not. This is a false route, caused by a name and description too thin to contain the FR's own vocabulary. No threshold and no new ceiling changed. **U3c item:** teach D1 to distrust a thin anchor (for example by comparing against the FR's own centroid). The I11 note is based on the anchor, not on the flagged share: every result carries `anchor_terms` (the number of terms in the FR's name and description) and I11 adds "its name and description have only N terms: a thin anchor can make a coherent FR look like drift" to a routed FR whose `anchor_terms` is at most `thin_anchor_max_terms` (`d1`, `shared/config/ac_drift.json`; it replaces the share-based key). The value was chosen from the dev fixtures only: the terse FR has 2 anchor terms, the thinnest clean FR beside it 8, the thinnest of FR-01.01..09 15, and FR-01.01 44, so the key sits between 2 and 8. Under the shipped config the terse FR gets the note and FR-01.01 does not (tests). **webui FR-01.19** (read in place from the public webui spec, `C:/01_Development/shipwright-webui`): its anchor is 3 terms ("Folder tree" plus a folded-FR marker, no description), so it WOULD get the note; the thinnest assessed webui FR has 3 terms, so the note also fits other thin webui FRs that never route.
- **Intent inputs (D5):** reading `intent.md` and the capability column has its own guard; a fault there leaves D1's routes and D2's FR part in place and says the CAP and non-goal fit did not run (state `error`). Tested by making `group_p._read_specs` raise. A Capability column whose cells are all invalid is now `partial` ("no FR with one valid capability cell"), not `full` (C1); `partial` (no column) and `unparsed` are tested (C2).
- **Time (D6):** generated catalog: 5000 criteria in 500 FRs (10 each), 18 words per criterion ("- (E) Given " + words), words from a pool of 4000 random lowercase pseudo-words of 5-9 letters, each FR draws a theme of 40 pool words and takes half of its words from it, `random.Random(1)`, FR name = 3 theme words, description = 12 theme words. D2 ran with no CAP sentences, no non-goals (FR part only) and the shipped config, once, single process, Python 3.13 on this Windows 11 dev host: D2 3.3 s, D1 0.2 s (305 criteria in 61 FRs: 0.03 s). That is under the 5 s line, so no size cap was added; the cost grows with criteria times FRs (roughly quadratic), so revisit if a catalog passes about 8000 criteria. Throwaway script, nothing committed.

## Review findings and what was done

External plan review (glm, openai) and the external architecture review (glm approve, openai revise) are recorded in `external-plan-review-raw.json` and `architecture-review-raw.json` in the run folder. Accepted and done: define the I10-absent case (I11 stands on D1 alone; pinned by a test), state which fixtures chose the second signal and which were held out (above), and report TP/FP/FN (above). Rejected with reason: dropping the S5 code (a test needs it to demonstrate the choice), and folding I11 into I10 (the spec asks for a separate check deduplicated with I10; folding would change I10's existing advisory contract and `group_i_clusters` is already a sibling of an at-limit module).

## Real catalogs (read-only sweep, whole run under 0.4 s each)

`min_acs` is 6, the same as `route_min_flagged` (an FR with fewer criteria than the route needs can never route; it was 8 until the Stage-1 review pointed out it was an unstated extra gate). I11 says how many FRs it did not assess.

| catalog | criteria / FRs | FRs assessed (>= 6 criteria) | D1 routed |
|---|---|---|---|
| shipwright (this repo) | 377 / 24 | 24 | FR-01.01 (18 of 32) |
| webui | 446 / 54 | 24 | FR-01.19 (6 of 7; a folded FR, not read by a person) |
| leadwright (private, read in place, never copied) | 293 / 61 | 16 | one real leadwright FR routes (not read) |

An FR below the floor is **not assessed**, never reported clean. One routed FR in each repo is not over-routing, but the routed FRs outside shipwright are unverified: precision of the route is unknown until a person reads them (U3b).

## Stage-1 review

The Stage-1 spec reviewer returned REJECT on two points: the held-out routing item (not closable by tuning; the operator reworded the done-when, recorded above) and the stray `min_acs` gate (fixed). It confirmed everything else and found the disclosure honest.

## Scope notes from the review

- "One finding per FR" holds inside I11: an FR that I10 and D1 both name appears once in I11 with both evidences. I10 still reports its own split evidence (its contract is unchanged); an FR only I10 names is not repeated in I11. An FR with no I10 evidence is reported on D1 alone (pinned by a test).
- A fault anywhere in I11 skips only I11 (pinned by a test): the other ten Group I findings survive.
- D2's only reader before U3c is the audit's sweep count; the per-criterion detail rides on routed FRs. It can move to U3c without change.
- Thresholds are revisited when U3c measures precision on real sweeps, not before; each value's source is the FR-01.01 plus FR-01.02..09 fixture (table above). Routed criterion text is third-party-quality content: U3b must frame it as untrusted data for the AI reader.
- Known small debts: `group_i_drift` calls `group_p._read_specs/_assign` (a public helper in group_p would be cleaner); `ac_drift_fit` loads a second copy of `ac_drift` by path (the audit's sentinel loader gives modules no sibling imports); the catalog is parsed twice in one audit (I10 and I11).

## Caveats the doubt review put on the held-out evidence

- **The D2 held-out table uses a CAP oracle.** Each held-out fixture has two CAP sentences, the host FR's and one the author wrote to describe the donor FR's theme (`intent_fixture.json`). So it is an upper bound for "a CAP exists that names the seed's subject", not an estimate for a real `intent.md` with many CAPs. Treat precision 0.33-0.73 as optimistic; the synthetic sets are easier than real text (the seeded sentences also appear verbatim in the donor FR, so recall 1.00 there is an upper bound).
- Order of events, for the record: D1 values were written before any held-out run; `other_cap_min` was moved 0.15 to 0.10 on FR-01.01 before the first held-out D2 run; the two `*_themed` sets were created after the two `*_seeded` sets did not route; the test floors are copied from the held-out measurement (they pin it, they are not targets).
- A later code review found that the crude stemmer split profile/profiles and change/changes (the "es" rule); that was fixed as a correctness bug, after which everything above was re-measured (the held-out D1 outcome did not change). An FR with no name and no description is no longer assessed (a blank anchor made every criterion look off-topic).
- The spec text reads "S5 when ACs are contiguous, else centroid" as a per-FR switch; the code ships one global signal because S5 false-routes FR-01.02 and FR-01.09 and loses FR-01.01 when shuffled, so a per-FR switch has nothing to switch to.
- "One finding per FR" means one I11 entry per FR with I10's evidence attached; I10 still lists its own FRs (its contract is unchanged). If the operator wants I10 to stop naming an FR that I11 routes, that is a separate change.
