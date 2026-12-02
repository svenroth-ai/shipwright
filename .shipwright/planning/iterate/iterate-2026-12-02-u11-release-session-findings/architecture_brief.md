# Architecture Brief: three findings from a real release session

## The problem
An operator ran the release skill on a real repository and hit three things. (1) The local main branch was 11 commits behind the remote and the release tool neither fetched nor warned: it would have released 17 of 28 commits. (2) The tool's compliance-evidence step stamps a "possibly stale" banner into the audit report (a file written only by the separate compliance audit; tracked in adopted repositories); the later commit step then refused the release because that file "does not belong to the release", and the operator reset it by hand. (3) The merge step refused with "a guided release waits for a person to merge", because it reads `autonomy` from the project's run configuration, which is just the last pipeline run's setting. The operator thinks of autonomy as a property of one change or run (iterate has `--autonomous`; campaigns are always autonomous).

## What already exists here
- The release is driven by one CLI (`prepare`, `sync`, `commit-and-tag`, `merge-ready`, `push-tag`, `close-phase`), each step reading and writing one run-state file.
- `prepare` copies the project's `autonomy` into the run state; the merge check, the closing verify, the question gates and the "one release at a time" guard all read it from there.
- A pipeline-dispatched release is recognised by a dispatch token; its pipeline run has its own configuration with its own autonomy.

## What would newly, permanently exist
A per-call switch on `prepare`; a fetch-and-compare before a release on the trunk; and a rule for who restores the audit report.

## Options on the table
- Finding 1: **A:** fetch the trunk and stop when the local branch is behind. **B:** fetch and release from the remote's copy of the trunk. **C:** only print a notice.
- Finding 2: **A:** the sync step puts the audit report back to the bytes it found. **B:** the commit step counts the audit report as part of the release. **C:** change the compliance regeneration so it does not stamp during a release (flag through three layers). **D:** stop stamping the audit report at all.
- Finding 3: **A:** a `--autonomous` flag on `prepare` for hand-invoked releases (default: ask); pipeline releases take their pipeline run's own autonomy; the project-level key is no longer read for a release. **B:** keep reading the project key and let the operator edit it. **C:** an environment variable.

## Constraints that are not negotiable
A release must never silently cover a partial range; a project without a remote must still be releasable; nothing may merge a PR without an explicit autonomous call or a pipeline run that chose autonomy; the other readers of the project-level autonomy (pipeline runs, adoption, brief intake) are not changed here.
