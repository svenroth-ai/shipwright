# Architecture brief: how should SCN-01 become executable?

**Need.** The product scenario SCN-01 ("you ask for a change in one sentence ... hands back a pull request with its impact record and evidence; once all checks are green the change is merged") has no deterministic test, under 5 minutes, no network, no real GitHub.

**Option A (chosen).** Drive the real iterate tools on a scratch project with the existing host stub and compare a normalised trace with a committed golden trace.
**Option B.** Replay recorded transcripts of a real model run through the skill.
**Option C.** Mark existing unit tests of the iterate scripts as SCN-01 without a new test.

Smallest thing that would do: Option C is smallest but proves no end-to-end behaviour. State what you would build instead, or approve A.
