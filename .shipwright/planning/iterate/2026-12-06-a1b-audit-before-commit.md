# Iterate Spec: a1b-audit-before-commit

- **Run ID:** iterate-2026-12-06-a1b-audit-before-commit
- **Type:** change (campaign `agent-docs`, unit A1b)
- **Complexity:** medium (re-checked at Step 3.4)
- **Reaches customers:** yes. The order of a release changes: the compliance audit runs before the release commit, and the documents a release ships name that release's own audit.
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md` section 2 unit A1b, decisions 6c-1 and 2. Builds on A1a (`.shipwright/planning/iterate/2026-12-05-a1a-audit-record-banner.md`); no A1a decision is reopened.

## Goal
A1a made the release audit non-blocking and recorded it, but the audit ran after the release commit, so a release's own documents carried the audit of the release before it. A1b runs the audit before the commit, writes the record into the commit, renders the banner from it, and lets the post-commit audit only compare.

## To verify first (answered before the design)
Does Group E or `--verify-commit`'s fixpoint check re-render the banner? **No.**
- Group E (`audit_staleness.compare_doc`) reads the snapshot with `git show` and byte-compares it with the file. Its `--fix` mode re-renders, but `run_all(fix=False)` is the default and no release path passes `fix`. The `Consistency-audit:` line is not stripped by `normalize`, so it is compared as bytes like every other line.
- `refresh_compliance_docs.verify_commit` only parses the `Source-State:` stamp of each `.md` blob (`parse_banner_line`); it renders nothing.
- The only code that re-renders is `compliance_refresh_produce.converge` (the producer's own loop), and the banner line is `_audit_disclosure_render.format_note(...)`, a pure function of the committed record and the other provenance inputs.
So the two-pass render is a fixpoint by construction (the second pass is `converge` again, with the record now in place). Pinned by tests: the line is a pure function of the record, and the e2e test reads the line back from the release commit's documents.

## Reader check (U6b / grade line)
`grep release_audit|release-audit.json|last_release_audit` over `plugins/` and `shared/` (without tests) finds only: `_audit_disclosure_render.py` (the banner, reads the committed slot through `lib/release_audit_record.load`), `compliance_delivery.py` (`deliver_pr(extra=...)` carries the file), `release_audit_flow.py`, `release_audit_summary.py`, `audit_compliance_lifecycle.py`, `refresh_compliance_docs.py`. `release_prepare.py`, `release_drift_sweep.py` and the grade line on main (intent-pyramid U6b/U6c/U6d, #1210, #1213, #1218) read no release audit record. The WebUI is a separate repository and was not read. A1b keeps the committed file's shape (`{"schema":1,"last_release_audit":{...}}`) and only adds an optional key (`previous_unverified`), which `parse` drops when absent or malformed, so every present and future reader of the A1a shape keeps working. A reader that wants the audit of the release it looks at now finds it in that release's own commit.

## Design
1. `candidate` lifecycle scope (`lib/compliance_lifecycle.py`, `tools/audit_compliance_lifecycle.py --scope candidate --release-path P...`): groups A-I on the working tree, no commit precondition, `may_mirror` false (it can neither append nor dismiss), exit 1 when coverage is incomplete. It refuses when no `--release-path` is given or when a dirty path lies outside them (`lib/candidate_scope.py`, the same rule as `unrelated_changes`; a test compares the two).
2. Group E in candidate mode (`audit/audit_candidate.py`, switched by `config["candidate"]`): the baseline is the staged index (`git show :path`), because this release has no snapshot commit yet and the previous release's snapshot would call every regenerated document stale. The index is what the producer verified and staged; `git commit -- <paths>` takes the working-tree bytes, so a difference between the two is the same drift the post-commit run finds.
3. `tools/release_audit_candidate.py`, called from `refresh_compliance_docs.py --stage --release vX` after the first regeneration: audit, record (`verified` false when the audit did not run or did not complete), write the committed slot, regenerate a second time (`produce`), stage record and documents. `previous_unverified` carries the release before when its slot says unverified (a re-run of the same release keeps its own earlier value). No audit outcome stops the release. No card is written here: a card in a tracked `triage.jsonl` would dirty the tree `commit-and-tag` checks.
4. The pre-commit finding ids are part of the record (`open_ids`, optional, only when the audit completed). `lib/release_precommit_record.py` reads the record out of the release commit (`git show`), once, for the same release and only when its `base_commit` is the parent of the audited commit; `release_audit_flow` uses its ids as `expected_ids` (a difference is `mismatch`: `verified: false`, a card, the tag follows), and a record that is not verified gets its card now. No side file: an earlier design kept the ids in a gitignored memo; both architecture reviewers (GLM and the second reviewer, verdict `revise`) called the memo a redundant second copy with its own matching rules, and the committed record already is the bytes the release ships.
5. `release_sync.py` passes the release pathspec as `--release-path` (`release_commit.commit_pathspec` over the manifests and consumed drops, plus the audit's own report). The tool adds the seven evidence documents, the record and the event homes itself.
6. `release_audit_record.py`: optional `previous_unverified`; the banner adds `; previous release audit (vN) unverified`.
7. `docs/hooks-and-pipeline.md` (new paragraph, write-matrix row, A1a sentence about `--expect-open-ids`), `docs/guide.md` (freshness paragraph), FR-01.10 AC07 in `.shipwright/planning/01-adopted/spec.md`.

## Acceptance Criteria
- [ ] AC1: A fixture release's committed documents name that release (record, base commit = the commit the release builds on, `verified: true` on a clean fixture).
- [ ] AC2: Before and after the commit the open-finding id sets agree on a clean fixture (`verified: true` in the post-commit record).
- [ ] AC3: A forced difference tags and sets `verified: false` in the local record and leaves a card.
- [ ] AC4: A dirty unrelated file makes `candidate` refuse; the record then says unverified and the release itself still stops on the unrelated file (D25).
- [ ] AC5: `candidate` changes no triage item (`may_mirror` false, a test on the mirror result).
- [ ] AC6: A failed or incomplete audit before the commit never stops the release and leaves one card, written after the commit.
- [ ] AC7: The next release's banner says "previous release audit unverified" when the release before ended unverified.
- [ ] AC8: The golden traces follow the new order (the record is in the release commit); each changed trace carries its `brief_decision` entry FC-1.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.10 AC07: the documents of a release name that release's own audit (taken before the commit), and say so when the release before ended unverified.
- **ADD / REMOVE:** none

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `release_audit_candidate.run` -> committed slot (`release-audit.json`) | `_audit_disclosure_render` (banner), `release_audit_record.promote` | JSON `{"last_release_audit": {..., "previous_unverified"?}}` |
| the release commit's `release-audit.json` (`open_ids`) | `release_precommit_record.read` -> `release_audit_flow._record` (post-commit comparison) | JSON, read with `git show <commit>:<path>` |
| `release_sync._release_paths` -> `--release-path` | `refresh_compliance_docs.py` -> `audit_compliance_lifecycle.py --scope candidate` | repeated argv flag (a contract test pins the name) |

## Measured and accepted
- The post-commit run's pass and skip counts differ from the pre-commit run's by one on the fixture (Group E's baseline finding). Only the finding id sets are compared, as the brief says.
- Cost: one more audit and one more regeneration per release.

## Out of Scope
Anything in the A1a decisions (no outcome blocks a tag; exit 0, a card, `verified: false`). Intent-pyramid U6b's grade line (it reads no record today).

## Review dispositions (plan stage)
- External plan review (GLM approve, second reviewer revise) and architecture review (both revise, no reject): the gitignored memo was replaced by `open_ids` in the committed record read back with `git show` (accepted-and-fixed). A second pass changing more than the banner (second reviewer, medium): rejected-with-reason, the post-commit run compares the committed bytes and the id sets anyway.
- Internal architecture review: approve. Internal plan review (opus): findings 1 and 2 accepted-and-fixed (a record of this release whose base is not the commit's parent is never "verified" and still gets its card). Finding 3 (previous release unverified depends on the tag proof of A1a AC4): accepted as A1a's documented scope, not reopened. Finding 4 (groups that depend on HEAD or tag state could make id sets differ on real projects): measured on the fixture only; a run of both scopes on a real project is NOT done and is open for the first real release (a difference is only `verified: false` and a card, never a stop).
- Low: a failed second regeneration stops the evidence step as every refused regeneration did before; `ran_at` differs per run, so a re-run of sync after the release commit makes a second commit (history noise, comparisons stay correct).

## Review dispositions (code stage)
- External code review (second reviewer revise, GLM medium findings): accepted-and-fixed: the committed record is read with a project-relative path (`<commit>:./REL`, a project below the repository root) and a git failure counts as no record; a failure before and after the commit leaves one card (`audit_failed`/`incomplete` are one card); the record after the commit keeps `previous_unverified` from the proved record; a caller without `--release-path` gets the scope refusal, not the built-in paths; an audit that ran but left no readable summary counts as not completed.
- Rejected-with-reason: "no golden traces or spec edit in the diff" (the reviewed diff excluded them; they are in the commit with their FC-1 entries); an explicit `--expect-open-ids` replaced by the unproven sentinel (intended: nothing was compared).
- The internal cascade (spec, code, doubt) is run by the orchestrator at 3f-bis; the rows are recorded `not_run` with `delegated-to-orchestrator`.

## Fix round (stage 2 review)
- Rule: the audit after the commit is verified only when something was compared. A committed record that is unverified (the audit before the commit did not complete, no `open_ids`) makes the record after the commit `incomplete` and unverified, with the one `incomplete` card, so the next release names it in the banner (AC7). Test: `test_a_release_whose_audit_before_the_commit_failed_is_named_unverified_by_the_next_release` (fails without the fix).
- Group E in the candidate scope reads the index with `git show :./<rel>`, so a project below the repository root compares. Follow-up, not fixed here: the post-commit variant (`git show <sha>:<rel>`, repository-root relative) has the same blind spot for such a project; it is pre-existing.

## Fix round 2 (stage 3 review)
- Stash then retry: the D25 stop message now says "run sync again, then run commit-and-tag again". Running sync again before the commit is idempotent and re-runs the audit on the clean tree, so the record is verified (`test_stash_then_sync_again_then_commit_ships_a_verified_record`). The old text is pinned only in `release_commit.py`; no SKILL.md, golden trace or doc names it.
- One history for both audits: G2 always treats scope `release` as known (`group_g.py`, same line count, the file is at its baseline). The post-commit audit runs before the tag exists, so the release commit is the newest commit since the last tag and a project's own `g2_stoplist` without `release` made a false G2 finding. This is smaller than excluding `chore(release)` commits in `git_log_scan`, which would change B7 and its other readers. G3 reads commit bodies for ADR references and the release commit has none, so it needs no change. Test: `test_the_release_commit_is_no_g2_finding_with_a_project_stoplist_without_release`.
- Group E in the candidate scope compares the index with a working tree the producer just wrote, so it is expected to pass before the commit; the post-commit Group E is the real staleness check.
- Follow-ups, not in this unit: (a) base drift between sync and commit-and-tag (HEAD differs from the recorded base) ships a record that looks verified; (b) `previous_unverified` is lost when promote cannot prove the tag (origin not fetched); (c) the post-commit Group E nested-project blind spot.
