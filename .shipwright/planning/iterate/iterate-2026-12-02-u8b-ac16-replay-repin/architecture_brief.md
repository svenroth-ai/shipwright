# Architecture Brief: the golden replay of a self-merging release

## The problem
The frozen replay of a release still runs the old merge command of the stop-3 prose, while the live skill has run a different, safer merge procedure since unit U4. So the frozen scenarios never exercise what an autonomous release really does, and the requirement for that procedure (FR-01.09/AC16) is only covered by separate unit tests and a documented exemption from the harness's coverage check.

## What would newly, permanently exist
Nothing structural. This changes machinery that already exists: the test driver of the changelog golden harness, its pinned copy of the skill prose and its recorded traces, plus three more scenarios and two promise tests for AC16.

## Options on the table
- **A:** Keep the replay's pin as it is and keep the exemption for AC16.
- **B:** Re-pin the prose copy to the live skill; the command-line driver runs the live procedure; the replay driver restates the same procedure on its own (it cannot reuse the release tool's run state); new scenarios and promise tests cover AC16; the exemption code is removed.
- **C:** Make the replay driver call the release tool directly for the merge question, sharing its code path.

## Constraints that are not negotiable
Frozen files change only through approved deltas and a re-pin; both drivers must reach identical traces; no product behaviour changes.
