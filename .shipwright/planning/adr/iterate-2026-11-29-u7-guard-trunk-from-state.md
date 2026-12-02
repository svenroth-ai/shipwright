# The release guard reads its trunk from the run state and judges what a push really sends (D89), plus the U2 to U6 carried items

Run: `iterate-2026-11-29-u7-guard-trunk-from-state` · campaign `dfp-changelog-followups`, unit U7 · FINDINGS D89, D109; carried review items from U2 to U6 · FR-01.09.AC11 and AC16 restored (auto mode, nothing asked).

## The rules

**Trunk.** `release_trunks.py` (hooks dir, stdlib only) holds the one trunk rule `release_event.trunks()` already used: the default branch `prepare` stored with its source, plus `main` and `develop`, and `master` only when the source was a fallback. The guard reads it from the run state and never asks the remote. A state written before U7 (no trunk facts) keeps the old list `main, master, develop`. So a default branch named `production` is protected, and with a default `main` a push to `master` is no trunk push.

**The four push forms.** `@` means HEAD. A branch glob (`refs/heads/*`, `ma*`) is a trunk push when it matches any trunk name; it is never expanded against local branches (FINDINGS D121). A push of every tag (`--tags`, `--mirror`, `refs/tags/*`) is also judged by each other local tag that no remote-tracking ref of the destination remote reaches and that the release commit does not contain: unless the remote already holds that tag (one `ls-remote`, only then), it is a stray tag and is denied. `<src>:refs/tags/vX` is judged by `<src>`; `<src>:<trunk>` is judged by `<src>` as well as HEAD. `gh pr merge` is judged by HEAD, `gh release create` and a tag-only push by the tag (`release_guard_judge.py`).

**Fail closed while active.** Once a release is in progress, an exception while judging the command (a git timeout or OSError, an unreadable answer) denies with the error named; before that the hook stays fail-open, so an ordinary push with no release running is never blocked or slowed.

**Waiting releases.** A run state carrying `waiting_for_merge` stays guarded up to 30 days (the 48-hour cut-off made a driven release unguarded during its wait); a deny then says the release is waiting.

**Carried items.** The closed-PR mark is cleared when push-tag sees the PR open or merged and by a successful close-phase; a driven `prepare` stands down when origin's push URL holds `v<version>` on the release commit or its proven merge commit. merge-ready names the PR URL in the merge line, refuses a PR in another repository than origin (`pr_repo_not_origin`), a link that is not plain (`pr_url_not_a_link`) and a state without a base (`base_not_recorded`), and reads the merge settings through the PR's repository. An unusable gh seam or a seam module that cannot load is the refusal `gh_unavailable` (push-tag, merge-ready, the CLI, the closing verify), never "waiting" or a traceback.

## Accepted limits

The FETCH_HEAD window in merge-ready (D120), host aliases and renamed repositories refused by merge-ready, a standalone wait over 48 hours unguarded, PR URL shape checked at merge-ready not record-event (D122), D90's Windows timeout limit (D124), a 30-day guard window that also outlives a driven run ended as failed while waiting (trunk pushes in that checkout are denied until the state is deleted; the deny names it; D125), other tag names in an explicit push judged by the release tag (D127). The golden driver's pinned merge line and the AC16 exemption are untouched (U8b; D123).

## Architecture Review

External (GPT, GLM): approve. Internal (opus, `architecture-internal-reviewer`): approve; findings taken: bound the waiting exemption (30 days, the deny names it), a fallback for states written before U7, a glob that matches any trunk counts, fail closed only while a release is active.

## Internal Review

Plan review (opus, `opus-plan-reviewer`): revise. Taken: stray tags filtered by `ls-remote` and by the release commit's ancestry (H1); the PR URL compared byte for byte plus a normalized match (H2); SKILL.md delta and tests (H3); the 30-day cap (M1); URL validation in merge-ready (M2); branch sources judged (M3); one broad try (M4); origin asked by name in the guard (M6); the judge in its own module (M7); `--end-of-options` on every rev the hook resolves (L2). Kept with reason: `head_not_on_branch` (L1); L4, L6, L7 recorded in FINDINGS D122.

## Code Review (Stage 2, opus)

Approve-with-fixes on 22bddc7. Fixed: (medium) a named trunk push from another branch (`git push origin main`) sends the local `main`, now judged like a glob's trunk branch; (low) the dead `_judges_the_tag` removed and its two tests moved to the judge; (low) a merge commit the fetched base does not bring is the terminal `merge_commit_not_on_base` again, not a retryable git error; (low) the merge path no longer resolves the tag; (low) `--follow-tags` no longer sets the every-tag facts; (low) one id check in the Stop banner; (low) a test for the stand-down on the proven merge commit. Kept: `_is_trunk_push` computed twice (one `rev-parse`, only while a release is active).

## Doubt Review (Stage 3, opus)

On 74a6cf6. Fixed: (medium) `cat-file -e` asked the peeled object, so a git failure read as the terminal `merge_commit_not_on_base`; it now asks the plain object (exit 1 = not brought by the base, anything else retryable); (medium) the resume stand-down treated "the tag is on origin" as "merged"; the tagged commit must now also be on origin's base branch (fetched as the closing verify fetches it), so a tag pushed without the merge keeps the stop (unit and e2e tests); (low) a trunk push that sends tags as they are also judges the release tag by its own commit (a stale `vX` beside a verified HEAD); (low) the docstring says an error while deciding outwardness denies too. Recorded: (low) another named tag (`git push origin refs/tags/v0.9.0`) is judged by the release tag, not its own commit, a known miss (FINDINGS D127); (low) the 30-day window outlives a run that ended failed while waiting (accepted limits below).

Re-run on 41e6112 (after the fixes above and the merge of main; the first pass's reply was not kept when the run was interrupted): pass. Recorded, not fixed here: (medium) a trunk push with `--follow-tags` does not judge a stale release tag beside a verified HEAD (FINDINGS D128); (low) a git error on a local trunk branch's `rev-parse` skips that branch instead of denying (D129); (low, pre-existing) `gh pr merge '#N'` is not matched to the release PR (D130).

## Re-review on fd392dd (spec, code, doubt; opus)

After the stub-host identity fix (7cb71ac) and the slow_git marker fix (fd392dd) all three stages ran again and passed. Recorded as known limits, not fixed here: (low) with the `gh` test seam set to a wrapper of the real `gh` (`["env","gh"]`, the seam's own known miss) and a local-mirror push URL, merge-ready accepts by the fetch URL and checks the base on that mirror; the PR is still origin's and push-tag's `foreign_commits_on_base` stays the backstop (accepted limit of the test seam); (low) the marker-coverage test still builds its own-module set from the plugin's `.venv`, a local-only blind spot CI does not have; (low, cosmetic) a missing space at `release_merge.py:95`, the module docstring not naming the seam case, and the accepted e2e case not asserting the fetch-URL call. The first spec and code replies were overwritten by these re-review replies in the uncommitted run directory; their verdicts stay in this record above.

## F0 and the later commits

F0 ran in WSL (Ubuntu, `~/dev/f0/u7`, `TMPDIR=$HOME/f0tmp`) at commit `6f3140105928`, in a full run (`SHIPWRIGHT_F0_FULL=1`) with the per-run `PATH` extended by a directory that holds only `uv` and `uvx` (see D133: the real-git e2e tests, including this unit's four closed-mark tests, skip silently when the scratch cannot find `uv`): all 18 groups passed (29039 tests, 107 skipped, changelog 161 s). The Windows host could not finish the changelog, compliance and shared groups inside the 1800-second limit (other sessions' F0 ran alongside; the limit was not raised). F0 found two real breaks that U7's own changes caused and that the stalled Windows runs had hidden: `test_release_p8a` still asserted the old fetch ref (the closing verify fetches `refs/heads/<base>`), and the Step 7 prose change moved the `D20/release-event-and-history` anchor hash (re-hashed in `promise_list.json`, pilot `trace.json` regenerated with `check_plugin_conversion --write-export`). It also found a pre-existing main bug (FINDINGS D133): `test_uv_still_runs_offline_inside_a_scratch` could not find `uv` because the scratch PATH drops `~/.local/bin` (it holds gh and uv); the test now runs the harness's own `uv` by full path, assertion unchanged, the frozen golden helper untouched. Environment notes are FINDINGS D131 (adopt vs a hidden temp path) and D132 (`/tmp` inodes in WSL).

The code reviews on `fd392dd` stay valid: after it only test files, test data, the pilot trace export, FINDINGS and the merge of `origin/main` (where only `docs/hooks-and-pipeline.md` overlapped U7, merged cleanly) changed; no runtime code moved, so the review cascade was not re-run.

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| (GLM, OpenAI) stray-tag check must be scoped to the destination remote | accepted-and-fixed: remote-tracking refs of that remote plus `ls-remote` |
| (OpenAI) resume stand-down must check the tag's commit, not only its presence | accepted-and-fixed: record commit or proven merge commit only |
| (GLM) fail closed on judge errors | accepted-and-fixed: only while a release is active |
| (OpenAI) states written before U7 | accepted-and-fixed: fallback to the old list |
| (GLM) expand trunk globs against local branches | rejected-with-reason: any-match is the conservative answer (D121) |

## Self-Review

1. Spec Compliance: pass. 2. Error Handling: pass. 3. Security Basics: pass. 4. Test Quality: pass. 5. Performance Basics: pass. 6. Naming & Structure: pass. 7. Affected Boundaries: pass. 8. Test Hygiene Probe: pass. Details: `.shipwright/planning/iterate/iterate-2026-11-29-u7-guard-trunk-from-state/self-review-payload.json`.

## Confidence Calibration

Boundaries: (1) `trunk`/`trunk_source` written by `prepare` (`release_prepare`, `release_event`) and read by the hook (`release_trunks`); (2) the merge-ready line printed by `release.py`, judged by the hook and run against the `gh` stub; (3) the `pr_closed_unmerged` mark written by push-tag and read by prepare; (4) the `gh` seam (`release_seams`) read by `release_paths.gh`.

Probes: (a) real-git e2e with a bare remote, the gh stub and the real orchestrator (merge-ready, pipeline waits, closed mark, push/merge proof): **finding**, the refactored judge sent `gh pr merge` to the tag instead of HEAD, so a merge after a late commit was allowed; fixed, a unit test that fails without the fix added, the e2e set re-run green after both review rounds. (b) The trunk rule fed edge inputs (no trunk, a number, `prod;rm`, a BOM, a trailing CR, fallback and remote sources): no finding. (c) The producer and consumer key names and the `refs/heads/` stripping before the trunk match: no finding. Two consecutive no-finding probes after the fix: calibrated. (d) F0.5 on the resumed run (real-git merge-ready e2e): **finding**, since the external-code-review fix merge-ready identified origin by its push URL, which in the harness is the bare remote on disk, so all four merge-ready e2e tests answered `pr_repo_not_origin` (the earlier "e2e green" did not include that file after the fix). Fixed: only while `gh` runs through the test seam (a stub host) is a path push URL identified by origin's fetch URL; without the seam a path push URL is still refused, and a hosted push URL is never replaced (unit tests both ways). The e2e set re-run after the fix.

Not probed: a real GitHub host (the stub stands in for `gh`; live merge is the campaign's stop 3 canary), a Windows `subprocess` timeout that leaves a grandchild git running (D90, D124).

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| (high, GPT) a branch glob or `--all` sends an unverified local `main` while HEAD is verified | accepted-and-fixed: each local trunk branch it sends is judged unless the remote's tracking branch holds it |
| (high, GPT) merge-ready checks origin's fetch URL but fetches the base from the push URL | accepted-and-fixed: the identity check reads the push URL |
| (medium, GPT) `--repo`'s value dropped; an implicit push remote assumed to be origin | accepted-and-fixed: `--repo` kept, git's push remote resolved for the stray check |
| (medium, GPT) 30 days instead of no cut-off while waiting | rejected-with-reason: internal architecture review asked for a bound; recorded for the operator (FINDINGS D125) |
| (medium, GPT) the fail-open test also failed `ls-remote` and pushed the trunk | accepted-and-fixed: an explicit tag push, only the release rule fails, the deny names the tag |
| (medium, GLM) `--follow-tags` stray tags | rejected-with-reason: the tags sent are on HEAD's judged history (FINDINGS D126) |
| (low, GLM) `?` and `[...]` tag patterns | accepted-and-fixed; a bare `v*` pattern is a listed known miss (D126) |
| (low, GLM) other `release_paths.gh` callers | rejected-with-reason: the three callers (push-tag, merge-ready, verify) all catch `GhUnavailable`, and `release.py` catches it too |
| (low, GLM) a local-path origin is refused as a fork | accepted-and-fixed: the detail says origin is no hosted repository URL |
