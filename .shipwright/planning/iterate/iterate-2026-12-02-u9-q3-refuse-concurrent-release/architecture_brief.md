# Architecture Brief: refuse a hand release while an automatic one runs

## The problem
A release started by hand while a pipeline or autonomous release is in progress overwrites that release's stored run state (version, date, run id, the waiting-for-merge mark). A waiting driven release then loses its resume mark and its tag is never pushed. Nobody is warned.

## What already exists here
- A run state file (`release_run.json` in the git directory), written by `release.py prepare`, read by every later step.
- `release_resume.check`, which answers a driven dispatch only (pipeline mode) when a waiting mark is set.
- `release.py cancel` and `close-phase`, which end a release but leave the state file in place.
- The release guard hook, which treats the state file as "a release is in progress" for 48 hours.

## What would newly, permanently exist
Three new fields in the run state (`release_closed`, `cancelled`, `took_over`), one new module that reads the state and decides whether a running automatic release blocks a hand `prepare`, and one new `prepare` flag that overrides it. The module and the fields are kept correct by the changelog plugin's own tests.

## Options on the table
- **A:** Refuse a hand `prepare` while the stored state shows an unfinished automatic release; an explicit flag takes over and is recorded in the state.
- **B:** Warn only (a notice), always go on.
- **C:** Do nothing; document that hand and automatic releases must not overlap.
- **D:** A separate lock file written by automatic releases and removed when they end.

## Constraints that are not negotiable
A hand re-run of a hand release stays unblocked; a finished or cancelled automatic release does not block; the refusal changes nothing on disk.
