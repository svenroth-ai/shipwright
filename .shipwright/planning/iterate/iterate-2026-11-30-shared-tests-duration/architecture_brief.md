# Architecture Brief: shared-tests-duration

## The problem

The shared test suite takes 20-60 minutes on a developer machine and is run for almost every change, and its Windows
run on the code host is a single 33-minute job — the longest wait between finished code and a merged change. The
operator wants roughly 30 minutes from code-done to merged.

## What already exists here

- One map in the test config decides which CI job runs which test folder; the Linux workflow builds a parallel job
  matrix from it, splitting the longest folder into file shards.
- A Windows workflow that runs the shared test folders one after another in one job, not a required check.
- A release-scratch test kit that can build a scratch repository once and copy it per test.
- Repo-wide guard tests that each walk every tracked file.

## What would newly, permanently exist

A Windows section in that same map (which shared folders run in which Windows job, and in how many shards), checked
against the folders on disk on every Windows run, and a small runner that turns it into the Windows job matrix.
Whoever adds a shared test folder keeps it correct (the planner refuses an unmapped folder).

## Options on the table

- **A:** Shard the Windows job from a Windows section of the existing map; also make the slowest tests cheaper
  (template copies, one-pass repo scans, one git process instead of one per file).
- **B:** Shard the Windows job with a matrix written directly in the workflow file; speed up the slowest tests.
- **C:** Move the repo-walking guard tests into a test folder of their own.
- **D:** Only speed up the slowest tests; leave the Windows job as one job.
- **E:** Do nothing.

## Constraints that are not negotiable

- No test is deleted or weakened, no timeout raised.
- ci.yml stays serial (it is the independent cross-check of the parallel local runs).
- The Windows job keeps its triggers and stays a non-required check; no repository-setting changes.
- GitHub's concurrent-job limit (20 on the free plan) is shared with ci.yml's 9 jobs and other workflows.
