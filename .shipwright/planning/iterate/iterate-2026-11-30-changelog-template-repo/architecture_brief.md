# Architecture Brief: changelog-template-repo

## The problem

The changelog plugin's end-to-end release tests (about 230 scenario tests plus a handful of release
end-to-end tests) each build a fresh scratch git project with a bare remote before they start. On a
loaded developer machine one build took a median 19 s, while copying an already built project takes
0.1 s; the operator estimates about 19 % of the changelog test time is spent there. Separately, a test
session that starts with an empty uv package cache fails part-way, because the session's cache-warming
step does not warm every package environment the offline release steps need; it only passes today
because other test roots warmed the cache earlier by accident.

## What already exists here

- A stdlib test kit that builds the scratch project (git repo, bare remote, stubbed GitHub CLI,
  isolated environment) and per-test fixtures that call it.
- A golden-trace freeze: the fixture files and committed expected outputs are locked; changing a
  locked file needs an operator-approved delta (approved here by the operator).
- A session fixture that warms uv's cache before the offline scenarios.
- A CI pre-task (separate open PR) that warms the missing package environments as a stopgap.

## What would newly, permanently exist

A per-test-process cache of built scratch projects (one per project shape), from which each test gets
its own independent copy, re-pointed at its own directory. The test kit and the frozen fixture file keep
it correct; a guard in the copy step fails if a directory-bound setting is ever left pointing at the
template. The cache-warming fixture gains the missing package environments.

## Options on the table

- **A:** One template per shape per test process (each parallel worker its own), each test a fresh copy.
- **B:** One template per shape shared by all parallel workers through a lock-guarded directory.
- **C:** Share one scenario run between the scenario tests and the CLI-driver tests.
- **D:** Do nothing about build time; only fix the cache warming.

## Constraints that are not negotiable

- Tests stay independent and safe under parallel workers; no mutable repository is shared by two tests.
- The committed expected outputs (traces) must not change.
- The operator chose option A on 2026-11-29 and excluded C.
- The golden harness runs Linux-only in CI and on Windows locally: the change must be OS-independent.
