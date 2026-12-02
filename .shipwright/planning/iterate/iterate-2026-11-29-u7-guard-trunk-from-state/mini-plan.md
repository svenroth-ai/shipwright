# Mini-plan: U7 — the guard reads the trunk from the run state, and the guard gaps (D89)

Run: iterate-2026-11-29-u7-guard-trunk-from-state · Complexity: medium · Spec: sub-iterates/U7-guard-trunk-from-state.md
Requirement: FR-01.09 (AC11 restored: nothing is published before the release is verified; AC16 restored: the autonomous merge
goes through only for the checked release).

## Problem

D89: the release guard hook keeps a fixed trunk list (`main`, `master`, `develop`) while `release.py` names the trunks with
`release_event.trunks()` from the run state (`trunk`, `trunk_source` stored by `prepare`). A default branch named `production`
is not protected; with the default `main`, `master` is still a trunk for the hook but not for the CLI. The stop-3 doubt review
left four push forms unjudged: `git push origin @`, a `refs/heads/*` glob, `--tags` with stray tags, `HEAD~3:refs/tags/vX` off the
trunk (judged by the local tag, not by what is pushed). Five Must items and twelve Should items came in from the U2-U6 reviews.

## Approach

1. **One trunk rule, stdlib, in `scripts/hooks/release_trunks.py`.** `trunks(state)` moves there unchanged (default branch first,
   `main` and `develop` always, `master` only while the default is unknown). `release_event` imports it (its names stay as aliases,
   so `release.py` and the golden replay are unchanged). The guard reads the trunks from the run state it already loads
   (`_active_state`); nothing asks the remote. A state without trunk facts gets the fallback set, which equals the old list.
2. **The four forms** (parser `release_guard_commands`, judgement `release_guard`):
   - `@` as a destination is `HEAD` (the current branch goes).
   - A glob destination (`refs/heads/*`, `*`, `refs/heads/ma*`) is matched against the trunks the way git matches a refspec glob
     (one `*`, any characters); `refs/tags/*` sends every tag, like `--tags`.
   - A push that sends every tag (`--tags`, `--mirror`, `refs/tags/*`) judges every local tag besides the release tag: a tag whose
     commit no remote-tracking ref reaches publishes unverified code and is denied (local refs only, no remote call).
   - A refspec that makes a remote tag from another expression (`HEAD~3:refs/tags/vX`, `@:refs/tags/vX`) is judged by its source
     commit (`rev-parse <src>^{commit}`), on and off the trunk; the local tag is judged only when a tag goes as it is.
   The guard judges a list of (subject, commit) pairs; every one must pass. The old ordering stays (HEAD first on a trunk push), so
   the existing deny messages keep their wording.
3. **Must items.**
   - Guard fail-open: the git closure of the release rule catches `(OSError, SubprocessError)` and answers `(1, "")`, so a timeout
     in the judgement denies; the same safe call serves the new source and stray-tag checks.
   - 48 h cut-off: `_active_state` keeps a state older than 48 h while it carries `waiting_for_merge`.
   - Closed-PR mark: push-tag clears `pr_closed_unmerged` when the host reports the PR `OPEN` or `MERGED`; a successful
     close-phase clears it; `release_resume` stands down when the tag is already on origin (asked at the push URL, no prompt, a
     timeout) and clears the mark. E2E test on real git with the gh stub.
   - Merge-ready repo identity: the PR URL's host/owner/repo must equal origin's fetch URL's (https, scp-like and ssh forms,
     case-insensitive, `.git` and userinfo dropped), else `pr_repo_not_origin`; the settings are read with `gh repo view <repo URL>`;
     the printed merge line names the PR URL (`gh pr merge <url> --{method} --match-head-commit H --delete-branch`). The gh stub
     resolves a URL in `pr merge` as it already does in `pr view` (frozen file: approved delta).
   - Unusable seam: `release_paths.gh()` raises `GhUnavailable` for a `SeamError` and for a failed seam load; push-tag and
     merge-ready refuse `gh_unavailable`, the verify's PR check fails naming it, `release.py` turns any other escape into the same
     refusal instead of a traceback.
4. **Should items** (each done or recorded in FINDINGS): owner unknown in pipeline mode stops; one shared cleanup list for the
   three messages; `loop_state_unreadable` detail shared as a constant; the stop banner's fallback names the real cause; rename the
   misnamed e2e test; publish's git errors after the fetch end retryable; fetch `refs/heads/<base>` explicitly; refuse the retarget
   check with no base recorded; no-prompt protections in `fetch_base`; redaction of push-tag details, `USERINFO` public, trace keys
   `merge-ready-*`; the verify's PR check reads origin's tag once pushed and fails on divergence; SKILL.md names the retryable
   merge-ready refusals (approved delta). The FETCH_HEAD race is recorded, not built (no fix without writing a ref).
5. **Docs:** `docs/hooks-and-pipeline.md` (the guard's trunk source and the four forms, the stand-down), FINDINGS rows from D120.

## Tests (each fails on the old code)

Guard on real git: default `production` protects `production`; default `main` (source remote) makes `master` no trunk; `@`, glob,
stray `--tags`, `HEAD~3:refs/tags/vX` each judged; no release in progress never blocks (kept and extended to the new forms);
`_git` raising in the judgement denies; a 49 h old waiting state is active. CLI: push-tag clears the closed mark on OPEN/MERGED;
close-phase clears it; resume stands down on a tag on origin (e2e); merge-ready refuses another repo, reads settings by repo URL,
prints the URL line; a malformed seam refuses `gh_unavailable` in push-tag and merge-ready; a seam load failure too.

## Alternative approach considered

Ask the remote for the default branch inside the hook (rejected: D90, a hung git helper on Windows, and every command would pay a
network call); keep the fixed list and add `production` (rejected: any other default name stays open).
