# Architecture Brief: ci-parallel-groups

## The problem

Every pull request in this repository waits about 20 minutes for its CI test run, because all test folders run one
after another in two jobs. Several agent sessions open pull requests at once, so the wait multiplies. A handful of
shared tests marked slow or cross-plugin run nowhere at all, so their breakage is invisible.

## What already exists here

- `ci.yml`: two test jobs (shared tier; plugins + integration + an events replay gate) and one required gather job
  that lints, combines coverage, runs a diff-coverage gate and several traceability/AC gates over the JUnit reports.
- A per-root JUnit plan (`ci_junit_plan.py`) and a coverage-file-set gate, both derived from test-root discovery.
- `shipwright_test_config.json` `suite` block: the local F0 runner's settings (per-unit xdist allow-list, diff-gated
  markers that skip slow tests locally when a diff cannot break them).
- A recorded rule that CI must run each test root serially (no in-process parallelism), as the independent check of
  F0's parallel local runs; and a hard rule of one test root per pytest process.
- A guard that fails when a test folder is not referenced by any CI pytest invocation.

## What would newly, permanently exist

A root-to-group map in `shipwright_test_config.json` that decides which CI job runs which test folder, including how
many file shards the two longest folders are split into; a small stdlib script that turns the map into the CI job
matrix, runs a group, and merges shard reports; a planning job and a report-only job for tests known to be broken.
Whoever adds a test folder must add it to the map (a guard test and the planning job fail otherwise); the measured
durations in the map's comment need refreshing when the balance drifts.

## Options on the table

- **A:** Grouped matrix jobs from a config map; long roots split into serial file shards; CI keeps no in-process parallelism.
- **B:** Keep the two jobs and enable pytest-xdist inside them.
- **C:** One CI job per test root (about 18 jobs per pull request).
- **D:** Do nothing; accept ~20 minutes.

## Constraints that are not negotiable

- The required check `Python (lint + test)` and the advisory names `Tests (shared)` and
  `Tests (plugins + integration + replay)` must keep existing; repository settings and rulesets cannot change.
- One test root per pytest process.
- GitHub caps concurrent jobs per account and several sessions run pull requests at once.
- Runs on `main` are never cancelled; no merge queue.
