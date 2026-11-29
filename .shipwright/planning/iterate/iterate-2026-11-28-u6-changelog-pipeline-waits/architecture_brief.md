# Architecture Brief: a pipeline-started release waits for its pull request merge, then finishes

## The problem

When the pipeline runs the release phase from a feature branch, the release's version tag goes out while the release pull
request is still open. If the request is later merged by squash, that tag points at a commit that is not on the main line, so
the next release cannot find it; and a release is announced before it is merged. The operator decided that a pipeline-started
release waits for the merge, like a hand-started guided one.

## What already exists here

- The release plugin already waits for the merge in a hand-started guided release: after opening the request it stops,
  and once a person merged it, a "push the tag" step proves the merged commit (also after squash or rebase) and pushes the tag;
  a closing check runs at the end and can report "waiting".
- The pipeline loop (previous unit) accepts a phase result that says "waiting for this pull request to be merged": it holds
  the run, tells the operator what to do, and after Resume dispatches the same phase again.
- The release keeps a small state file per checkout (version, date, run id, branch, request link) and a release record
  (the release commit and, after a squash, the proven merge commit).

## What would newly, permanently exist

A pipeline release ends its first pass as "waiting" and hands the loop the request link. When the phase is dispatched again,
the release's first step recognises the waiting release from its own state file and sends the phase straight to the tag push,
which either reports waiting again or finishes. The release instructions say the closing step runs twice in such a release.
The release plugin's maintainers keep this correct; the pipeline loop is unchanged apart from small fixes.

## Options on the table

- **A:** the release's first step recognises a waiting release from its own state file and skips to the tag push.
- **B:** the pipeline passes a "this is a resumed dispatch" hint, and the release instructions branch on it.
- **C:** a pipeline release keeps not waiting; only document the off-main-line tag after a squash.
- **D:** do nothing.

## Constraints that are not negotiable

- Operator decision 2026-11-28: pipeline-started releases wait for the merge before tagging.
- The pipeline loop's waiting result (previous unit) is the interface: reason "waiting_for_merge" plus the request link.
- No new value in the run configuration schema (a separate web UI reads it) without an operator decision.
- The release's recorded behaviour is frozen: every change to the frozen instructions or recorded traces needs an approved,
  cited change entry.
