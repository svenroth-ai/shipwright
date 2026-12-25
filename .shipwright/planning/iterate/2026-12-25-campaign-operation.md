# Iterate: campaign operation (issue #1345, items 3-5)

Complexity: medium
Type: bug

## Problem
1. A unit declared small whose wording contains a large-scope word ("rewrite") halts as
   large, and the only way on is to edit the wording.
2. After merging a unit's pull request by hand, the operator has to combine several commands,
   and nothing records that a review never ran.
3. A rejected TMPDIR gives no hint how to proceed.

## Acceptance Criteria
- A person can confirm a smaller size for an escalated unit, with a reason written into the unit
  spec. Keyword and history estimates then no longer raise it; its declared level and risk
  floors still do. Agents and campaign runners cannot confirm through the command.
- One command records a hand-merged unit: only for a merged pull request, naming whether spec
  and code reviews were completed, clearing the campaign blocker.
- The TMPDIR refusal names the way out.

## Not changed
TMPDIR rejection (security design); campaign status written to the main tree (intended).
The terminal prompt is an accident guard, not a security boundary.

## Known limitations
- The confirmation is a line in a text file. An agent that edits the spec by hand is not stopped;
  the classification reports it as `prior_source: operator`.
- A confirmation does not expire when the spec grows later.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes (after the build, on plan and code)
- **Severity:** medium
- **Summary:** approach sound; ownership check and blocker clearing needed work.
- **Findings:** ownership check fails open: fixed (row looked up like `mark` does; without a branch the PR number must be typed); blocker cleared unseen: fixed (shown in the prompt); brief overstates the guarantee: fixed; review state: fixed (`unknown`); header-only replacement and reason scanned for risk: fixed; TMPDIR test: fixed; TMPDIR names one variable at a time: disclosed.
- **Known limitations:** see above; the TMPDIR message names one variable per refusal.
- **Status:** 7 fixed, 1 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** build the two commands as thin wrappers over the existing override and blocker tools.
- **Findings:** brief and spec state different guarantees: fixed; confirmation never expires: disclosed; partial failure and re-run: fixed; review state is a recorded fact, not a verdict: no change (it lives in the audit reason only).
- **Known limitations:** see above.
- **Status:** 2 fixed, 1 disclosed, 1 declined
- A unit that is only `built` or `reviewed` does not count as the campaign still working: blocking
  on it would lock the operator out after a crashed session. The prompt asks the person to make
  sure no agent is at work.
- Last external code review (verdict: revise, four medium findings), answered without code change:
  review records of a rebase merge are not all seen (campaigns squash-merge); a size confirmation
  also accepts a unit that failed for another reason (the prompt shows that reason); a failed fetch
  only warns (the mark step fetches again and refuses a commit that is not on the default branch);
  a failed board update only warns (best-effort by design).
- Also open, minor: a failed status probe of a leftover checkout is reported as "holds work"; a
  tracked campaign `status.json` can block the fast-forward.
