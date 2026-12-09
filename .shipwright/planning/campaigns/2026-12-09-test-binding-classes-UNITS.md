# Campaign units: test-binding-classes (Shipwright)

Repo: shipwright. Campaign `test-binding-classes`. Origin: the requirement and
test-chain clean-up of 9 December 2026 in the two product repos found that the
F11 tag gate cannot express an honest "this test does not belong to that
requirement", that consumer repos have no declared way to say "this test proves
no requirement", and that worktree setup and a product self-test disagree.
Revised after the Opus plan review of 9 December 2026. Complexity floor:
medium. Units run serially from fresh `origin/main`. The product repos start
their test-binding units only after S1a, S1b and S1c are merged and released. No
text of a private repository goes into this repo.

## Common

Read first, before any design: `shared/scripts/tools/verifiers/_tag_binding_core.py`,
`_tag_binding_infra.py`, `_tag_binding_infra_pass.py`, `tag_binding_gate.py`,
`shared/scripts/lib/exemption_record.py`, `lib/reason_codes`, the ADR
`.shipwright/planning/adr/iterate-2026-11-18-test-infra-tag-class-infra-test-class.md`
and `plugins/shipwright-compliance/scripts/lib/collectors/_test_links_io.py`.
An existing, checked mechanism exists: the marker `covers_none("tooling"|"infra")`,
honoured only for a file named exactly in `shared/config/infra_test_paths.json`
as it stood at the merge-base, and only while every requirement the test
carried keeps another linked test. Build on it; do not build a second one beside
it. Do not touch `conversion_binding.py`: its classes are worklist states that
code computes, not categories an author declares. Code decides, the AI only
judges (global rule). Never satisfy a gate with empty text. Every unit updates
`docs/hooks-and-pipeline.md` when it changes a gate or a config file read by
F11, and the conventions bullet for `covers_none` through a convention drop.
Supported languages are those the collector reads: Python and TypeScript or
JavaScript.

## Unit S1a: Honest tag removal and lost-link record

Slug `tag-misfit`. depends_on: none.

### Scope

(a) Add the closed reason code `tag-misfit` to `lib.reason_codes`. A removal or
re-pointing of a tag that existed at the merge-base is accepted only with an
exemption record whose `scope` names `file::test::FR-xx.yy` (no free text: the
record schema allows only kind, scope and reason_code) and, in addition, the
code-reviewer verdict lists each `tag-misfit` with accept or refuse; F11 fails
when a verdict is missing. (b) Record every (test, requirement) link lost
between merge-base and head, not only links of tests that become untagged:
swapping FR-A for FR-B, or dropping one of two tags, is a lost link and needs
`tag-misfit` or a recorded move. (c) A removal fails when any requirement or
criterion unit the removed tag carried has no other linked test at head, unless
the same change records that unit as deliberately uncovered in a record the
operator sees. Reuse `_correction` and `_refuse_quiet_loss`. (d) A share
threshold (number in `shared/config/conventions.json`) of lost links per file
or per change needs the operator's recorded decision.

### Acceptance criteria

- [ ] Given a test that stays tagged with another requirement, when a tag is dropped with `tag-misfit` and a verdict entry, then the gate passes; without the record it fails (red on main today because the loss is invisible).
- [ ] Given a swap of FR-A for FR-B on a test, when F11 runs, then it reports one lost link and requires `tag-misfit` or a move.
- [ ] Given a removal that leaves a requirement without any other test, then F11 fails unless the same change records that requirement as deliberately uncovered.
- [ ] Given more lost links than the threshold, then F11 requires the operator record.
- [ ] A `tag-misfit` without a code-reviewer verdict entry fails.
- [ ] Each criterion has a test that is red on `main`.

## Unit S1b: Declared "proves no requirement" classes for consumer repos

Slug `declared-classes`. depends_on: S1a.

### Scope

Generalise `covers_none` from a Shipwright-internal catalog to a product
feature. (a) The catalog moves to `.shipwright/config/` of each repo, read at
the merge-base only: an entry added in the same change grants nothing and gives
a warning. Exact repo-relative file paths only, no globs (a wildcard lets a
future file approve itself). (b) A marker form for TypeScript and JavaScript
beside the Python marker, read by the same collector. (c) One shipped
vocabulary of declarable classes, starting from the existing `tooling` and
`infra` labels; each class has a rule the code checks for Python and TS/JS, and
a class whose rule cannot be evaluated is refused (fail closed). The vocabulary
is read from the installed plugin root, never from the project; a missing
vocabulary is a hard failure, not an empty one. A repo mapping can only use
shipped class names and cannot redefine a rule. `browser` and `module` are not
declarable classes unless a rule checkable in both languages is written first;
otherwise they stay out. (d) The existing rule stays: a test with a tag and a
class together is a contradiction (`bad-infra-class`).

### Acceptance criteria

- [ ] Given a fixture consumer repo without a `shared/` directory, when F11 runs, then the vocabulary loads from the plugin root and the repo catalog from `.shipwright/config/`.
- [ ] Given a diff that adds a catalog entry and a test for it in the same change, then the entry grants nothing and F11 warns.
- [ ] Given a new test file added with no tag and no catalog entry, then F11 fails with `untagged-added`.
- [ ] Given a TS test with the marker and a catalog entry, then it is classed, not untagged.
- [ ] Given an unknown class name or a class whose rule is not evaluable, then the check fails.
- [ ] Given a test with both a tag and a class, then `bad-infra-class` still fires.
- [ ] Each criterion has a test that is red before the change.

## Unit S1c: Traceability reports classed tests, ratchet on the set

Slug `classed-reporting`. depends_on: S1b.

### Scope

The compliance traceability output reports a classed test as classed and never
under any requirement. A requirement that loses its last tagged test is
reported uncovered. Add a ratchet on the set of classed test ids (not a count),
modelled on `check_ac_coverage_ratchet.py` and the anti-ratchet baseline, so a
swap cannot pass. Adopt and iterate templates mention the class marker and the
catalog. Guide chapter on quality gates and the conversion rules get a short
section.

### Acceptance criteria

- [ ] Given a classed test, then the traceability output lists it under its class and under no requirement.
- [ ] Given a classed set where one test is declassified and another classed in the same change, then the ratchet fails.
- [ ] The guide and the conversion rules describe the reason code, the catalog and the classes.

## Parked: glob mapping (S1d)

Not a unit. A glob-to-class mapping (for example everything under `e2e/`)
would class future tests before anyone looks at them. It becomes a unit only
after an operator decision and only if a glob grant is limited to tests that
were already untagged at the merge-base. Until then product repos use exact
paths.

## Unit S2: Worktree setup and the WebUI self-test

Slug `setup-view-files`. depends_on: none.

### Scope

The staged removal of `.shipwright/agent_docs/session_handoff.md` and
`triage_inbox.md` comes from `lib/local_views.py` (around lines 160-189),
called from `lib/worktree_setup_sweeps.py`, and runs only when the repo's own
committed `.gitignore` covers the views. The module records decision 6c-6:
the project no longer commits those two views. That decision stands. The
WebUI repo's reviewer self-test
(`scripts/ci/tests/test_pr_review_generated.py` there) is the stale side and is
fixed in the WebUI repo as its own iterate (W6 in its campaign). The Shipwright
side gets only a pinning test.

### Acceptance criteria

- [ ] Given a repo whose committed `.gitignore` covers the two views, when a fresh iterate worktree is set up, then exactly these two removals are staged and both files stay on disk.
- [ ] Given a repo whose `.gitignore` does not cover them, then nothing is staged.

## Unit S3: Honest test-pointer corrections pass the format gate

Slug `pointer-corrections`. depends_on: none.

### Scope

The criterion-shape check works on whole criterion texts
(`verifiers/_fr_hygiene_touched.py` around lines 160-165): a changed text counts
as new and needs Given/When/Then, so correcting a `(T)` line whose test moved is
blocked. Define the `(T)` grammar first: the marker plus one backticked
`path::name` token. Rule: the base and head text are equal after masking that
token, and the new token resolves to a test the head manifest knows. Anything
else stays under the shape rule. Filler detection is out of scope; the unit
does not claim it.

### Acceptance criteria

- [ ] Given a `(T)` line whose only change is the token, and the new token names an existing test, then the check passes.
- [ ] Given the same change pointing at a test that does not exist, then it fails.
- [ ] Given any other wording change of the line, then Given/When/Then is required.

## Related triage cards

`trg-7c8e8540` (tag the 1,440 untagged tests of this repo) is not absorbed: this campaign builds the mechanism and fixes the two product repos only; this repo's own tests stay with the per-plugin conversion campaign. Re-read the card when S1b is merged.

## Review amendments (binding; they override the unit text where they differ)

From the Opus and the external (GPT, GLM) plan review of 9 December 2026.

- Red-before wording: a criterion that exercises behaviour that exists but is silent today (lost links) must fail on `main`; a criterion for new machinery (`tag-misfit`, verdict check, classes) must fail on a fixture before the change and pass after. Each criterion states which.
- S1a verdict: the code-reviewer verdict for each `tag-misfit` is a record in the run's review file (reuse the exemption-record schema, kind `verdict`), bound to the reviewed commit; `refuse` fails the gate; a verdict for another commit or a conflicting entry fails. Operator decision of 9 December 2026 (option A): a verdict or operator record is as trustworthy as the 3f-bis attestation of the code review row it is bound to; it carries no separate source check, the residual risk is disclosed in `docs/hooks-and-pipeline.md`, and an operator record is printed as a warning. A real source check (signature or operator-only confirmation) is a separate unit, not part of S1a. Also binding for S1a: the share threshold has no minimum count (2 lost of 4 links is above a 10 percent threshold and needs the operator record), and the structured F11 output lists every lost link, never a truncated list.
- S1a move: a "recorded move" pairs a lost base link with a distinct head link that keeps the same requirement and the same criterion covered; renames of files and tests are matched by a stated rule; a deleted test counts its links as lost. Coverage is checked at criterion level and at requirement level; a test covers a criterion becoming uncovered while its requirement keeps other tests.
- S1a threshold: one denominator, per change, counted over the eligible merge-base links; the config key names it; boundary and zero-eligible cases are tested. Lost links are reported as `file::test::FR-xx.yy` lines in the structured F11 output.
- S1b catalog migration: existing entries of `shared/config/infra_test_paths.json` move to `.shipwright/config/` in this repo; on the one change that introduces the new path (merge-base has only the old path) the old path is read as the base; afterwards the old path is no longer consulted (negative test with a stale entry there). A repo with no catalog at its merge-base counts as empty.
- S1b same-change entry: the entry grants nothing, the test fails with `untagged-added`, and the output adds a warning that explains why the entry did not apply. A warning alone never satisfies the gate.
- S1b marker grammar: written down per language (Python, TypeScript, JavaScript) with attachment rules, and the classification result is one shared object that F11 and the traceability output both read. Valid and invalid markers are tested in all three languages, and an installed package missing the vocabulary fails.
- S1c ratchet: ids are `file::test name` (path-stable); a rename is a recorded move; the baseline changes only with a recorded reason; tests cover pure addition, pure removal, rename and swap, and a report test removes the last tagged test of a requirement and expects "uncovered". Product repos adopt S1b only together with S1c.
- S2: the pinning test must be red on `main` where setup stages removals under different conditions than the committed `.gitignore`, and is phrased as "staged set equals the view files the committed `.gitignore` covers".
- S3: only criterion formatting is excepted; coverage-link validation (S1a) stays in force. A test where the new token names an existing but unrelated test must pass the format check and be rejected by the binding gate.
