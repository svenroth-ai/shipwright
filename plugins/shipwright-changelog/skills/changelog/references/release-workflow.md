# Release workflow — the parts that are rationale, not instruction

Reference for **Step 7** of `/shipwright-changelog`. From a feature branch only the tag is pushed (never a local trunk); in a hand-invoked release
the tag is pushed and the release page made only after the release PR is merged (`release.py push-tag` answers `waiting_for_merge` until the release
commit is on the base branch). A driven run waits too (unit U6, D113(7)): it never merges its PR, so its phase ends after `record-event`
with `close-phase --release-status waiting`, whose `waiting` block the master holds the run on; after the merge and Resume `prepare`
answers `resume` from the run state (no second version, PR or tag) and the phase goes on at `push-tag`. `close-phase` therefore runs
twice in a release that waits; the waiting pass writes no `phase_history` entry and is checked, not believed (the PR open on the host, tag off origin,
release not on the base yet); a release waiting for another run's PR is never adopted (`waiting_release_other_run`). A PR closed without a merge stops the release (`pr_closed_unmerged`) and ends the resume; the next driven `prepare` stops (`abandoned_release_needs_cleanup`) until a person deletes the local tag, takes the release commit off and deletes the run state. `push-tag` only decides: the push stays a literal line the release guard hook can see.
A PR merged by squash or rebase leaves the release commit off the base (FINDINGS D110). `push-tag` then accepts the PR's merge commit only when the PR
head at the merge is the release commit (or its event commit), the merge commit is on the freshly fetched base, and its tree equals the PR head's
right on top of a base the release already held; it writes the proof into `.shipwright/runtime/release_state.json` and moves the tag onto the merge
commit only while the tag is not on origin, so the release guard and `close-phase` accept it. Nothing weaker is accepted: a check of "same CHANGELOG
section and versions" is exactly what let code ship without its entry (D112). Commits another PR merged into the base before the release land in the
merge commit without their changelog entries, so `push-tag` stops with `foreign_commits_on_base`, names them and their drops, and tags nothing; a
person decides (for v0.37.0 that was an addendum release). A merge commit keeps the tag on the release commit: commits merged next to it are not in
its tree, and their drops stay pending for the next release. A failed `gh pr create`, a rejected push or a refused tag push stops the release;
`close-phase` verifies the release read-only and leaves a clean tree.
The skill is an index of what to DO, and this is the reasoning behind it.

## Parallel iterate handling

- Multiple open PRs against the same default branch: rebase per PR is expected — no skill-logic change required.
- Whose switch (unit U11): a hand-invoked release is autonomous only when `prepare` was called with `--autonomous`, and it stores that in the run state; a re-run of an unfinished release states it again. A driven release takes the switch of the pipeline run that dispatched it. `autonomy` in the project's `shipwright_run_config.json` is the last pipeline run's setting and is not read for a hand-invoked release.
- The autonomous release merge (unit U4): `release.py merge-ready` reads the repository's merge settings and never changes them. A merge
  commit is preferred when allowed (the tag stays on the release commit, nothing to prove); else squash, else rebase, which `push-tag`
  proves after the merge. The line always pins the PR head (`--match-head-commit`): a commit pushed to the branch after the release makes
  the host refuse the merge instead of merging what was never audited. Before a squash or rebase merge the freshly fetched base must be
  in the release branch; if the base moved, the merge would ship other PRs' code without their entries (D112), so it stops with
  `base_moved`, nothing is merged, and the operator restarts the release by hand (operator decision 2026-11-28). The check is best-effort:
  a PR merged into the base between the answer and the merge is caught only after the merge, by push-tag's `foreign_commits_on_base`. A
  PR retargeted to another base is refused (`pr_base_changed`). A branch rule that requires linear history refuses `--merge` even when
  the repository allows merge commits: the merge fails and the release stops (no fallback). It never updates the
  branch from the base: `gh pr update-branch` would put a commit past the release on the PR head, which push-tag's proof refuses. A guided
  release is merged by a person, who should merge while the branch is up to date with the base; push-tag's proof covers that merge.
- Tag creation is single-writer (only the release-iterate tags a version) — no concurrency change needed.
- Conventional-Commit sort is deterministic: merge order does not affect changelog ordering.
- **`CHANGELOG.md [Unreleased]` is a merge hotspot.** Every iterate F4 appends to `[Unreleased]`. Two parallel iterates conflict on merge — the second PR rebases and resolves the bullet merge manually. Structural fix tracked as a `CHANGELOG-unreleased.d/` drop pattern bundled with the iterate_history file-per-iterate refactor.
- Full parallel-iterate conventions live in `/shipwright-iterate` B1a.


## Upgrade-notes check (first thing in Step 4, every mode)

A release must tell an existing project what, if anything, it has to do. The
person cutting the release sees only the release, not the campaign that
produced it, so the action has to be in the release itself. The check runs BEFORE
the first `aggregate_changelog.py` call, preview or real: the real run renders
the drops into `CHANGELOG.md` and deletes them, so a drop added afterwards
would ship one release late. Since the second pass (A3) the CODE does it, inside
`release.py prepare` (`lib/release_upgrade_notes.py`); the model only reviews what it wrote.

1. It lists the pages under `docs/migrations/` that were added or changed since the
   previous tag (`git diff --name-only <previous-tag>..HEAD -- docs/migrations`;
   with no previous tag, every page).
2. For each one it reads the "Do you have to do anything?" line. A page without
   that line, or with an answer other than a plain "no", counts as action
   required: it adds a drop under `CHANGELOG-unreleased.d/Changed/` that carries
   the page's own words and links the page (`Existing projects: <the answer> (see
   docs/migrations/<page>.md)`), through `write_changelog_drop.py`, once per page and never
   after the version's section is already in `CHANGELOG.md` (a re-run must not add a drop the section lacks).
   `upgrade_notes.status` is then `action_drop_written`. While a question (`gates`) is still open nothing is written yet:
   the status is `action_drop_deferred`, `upgrade_notes.pending` has the text, the Step 4 preview names it in
   `upgrade_notes_pending` and the real `aggregate` (after Step 5) files the drop(s). Step 3 applies to them the same way.
3. **The model's part:** read each such drop, shorten or sharpen it where the page's line is too long or
   misleads, and keep it factual, not alarming (the release-notes condenser may file an item under
   `Breaking Changes` when the reader must act to keep working, otherwise it stays under `Changed`). If a page says
   a companion release (another repository) must come first, name its minimum version in that drop
   (take the real number from that release) and confirm it is published before the release PR is merged.
4. No migration page changed, or none needs an action: `upgrade_notes.sentence` is the sentence to say in the Step 5
   preview, or in the Step 6 summary when the mode skips the preview.

The check never edits the migration pages.

## Why the phase-completion canon stops at C3

Iterate 12.4 wires the changelog plugin into the Minimum Phase
Completion Canon at C1/C2/C3 only. **C4 is skipped by policy** —
release tagging is process management, not an architectural decision.
**C5 is not applicable** — this plugin IS the one that writes
`[Unreleased]` prepends; appending to `[Unreleased]` after a release
would pollute the next version.


## GitHub Release publishing (Step 7)

Every tag `/shipwright-changelog` pushed was, until this change, a bare
tag — clicking it on GitHub showed only the one-line tag-annotation
commit message, never the change content. `CHANGELOG.md` already carries
the real, structured release notes; this step surfaces them where a
reader (someone deciding whether to upgrade, a contributor scanning what
shipped) actually looks, without requiring them to open the repository.

**Why condense instead of publishing the section verbatim.** A real
version section can run 400+ lines of dense, multi-sentence bullets
(v0.32.0's is 454 lines) — unreadable as a release page, and the reason
this feature exists at all rather than a one-line `gh release create
--notes-from-tag`. An architecture-review pass independently proposed the
verbatim alternative and was declined for exactly this reason — see the
iterate spec `iterate-2026-08-26-changelog-release-notes.md`'s
`## Architecture Review` section for the full reconciliation.

**Why the LLM's role is bounded to judgment, never to safety or shape.**
Compressing a dense multi-sentence bullet into one clear sentence, and
classifying "breaking" vs. merely "changed", are judgment calls a
mechanical script cannot make well — a naive first-sentence truncation or
keyword regex reliably keeps the least informative clause. But nothing
about whether the result is SAFE or SHAPED correctly to publish depends on
judgment, so none of that is delegated to the model:
- the condensation call (`condense_release_notes.py`) is a single,
  tool-less LLM completion — no Agent-tool spawn, no function/tool
  definitions passed — so a prompt-injected CHANGELOG bullet (drop files
  can originate in an external contributor's PR) can influence only the
  *text* returned, never take an action;
- the trailing links (CHANGELOG reference, compare URL) are computed
  mechanically from the resolved version and are never trusted to model
  output;
- `validate_release_notes.py` is a deterministic gate the condensed text
  must pass before anything is published — fixed heading vocabulary, a
  hard size cap, `@mentions`/`#NNN` neutralized, images/autolinks/bare
  URLs/raw HTML rejected outright, links restricted to this repo's own
  host — and it returns the CANONICAL SANITIZED body; the caller publishes
  exactly what this function returns, never the model's raw reply.

This is the standard shape for any LLM output reaching a public surface —
generate, then gate — the same pattern as a lint/test gate in front of
generated code, not a novel mechanism invented for this feature.

**Why forward-only.** The 40+ tags already pushed before this change are
explicitly out of scope (operator decision) — no backfill. A release
created going forward with `gh release create --verify-tag` also refuses
to auto-create a tag at the branch tip if `git push --tags` silently
failed, so a release page can never point at a commit the pushed tag
doesn't actually name.

**Why failure here never blocks the changelog phase.** The pushed tag is
the release's source of truth; the release page is a best-effort
convenience layered on top of it. Every stage — extraction, condensation,
validation, publishing — reports a distinct, never-swallowed status
(`ok` / `exists` / `skipped: <reason>` / `failed: <reason>`) in the Step 7
summary banner, but none of them halts the phase. Because a silently
skipped or failed release note could otherwise rot unnoticed for months,
the NEXT release's setup step advisory-checks (never blocks) whether the
immediately preceding tag has a release, and prints a notice if not — so
the gap surfaces once, at the next release, instead of never.


