# Architecture Brief: f0-changelog-slow-git

## The problem

Every iterate's local pre-commit test gate (F0) runs the whole repository's test suite. The
changelog plugin's tests grew to ~900 cases in two weeks; about half of them build real git
repositories and drive the release flow end to end. Under the normal load of several sibling
iterates, that one test group hits the 30-minute unit timeout, so iterates that never touch the
changelog wait 30-60 minutes or hang. CI is not the bottleneck (~20 min per run, the changelog
part 7.7 min) and runs everything on every PR.

## What already exists here

- F0 runner: discovers test units like CI, runs them in parallel, per-unit pytest-xdist opt-in, a
  unit timeout, serial retries, cross-invocation resume, a diff-coverage gate over the merge-base
  diff.
- `shipwright_test_config.json` `suite` block: per-unit measured overrides (xdist, workers, timeout).
- The changelog golden-trace freeze: a lock that pins the plugin's `pyproject.toml`, its tests'
  `conftest.py`, the repo-root `conftest.py` and the golden scenario files; changing them needs an
  operator-approved delta.
- CI runs every plugin's tests serially on every PR.
- Operator principle (2026-11-29): run the tests that make sense for the change; keep CI full.

## What would newly, permanently exist

A config-driven rule in the F0 runner: a named test marker, the units it applies to, the repo paths
whose change could break those tests, and optionally the test files the runner marks itself. When
the merge-base diff touches none of the paths, local F0 deselects the marked tests and says so;
otherwise, or when the diff cannot be computed, everything runs. A small pytest plugin the runner
loads applies the marker centrally. Two guard tests keep the file list and the path list correct;
whoever adds a slow real-git test or a new shared dependency keeps them correct (the guard fails
otherwise).

## Options on the table

- **A:** Config-driven marker -> trigger-path rule in the F0 runner; marker applied by a runner-loaded
  pytest plugin from a reviewed file list; first entry: changelog real-git/e2e tests.
- **B:** Mark the slow tests in source and register the marker in the plugin's own pytest config; the
  runner only adds `-m`.
- **C:** Skip the whole changelog test unit in F0 when the diff does not touch the changelog.
- **D:** Make the slow tests faster instead (share built git repositories across golden scenarios,
  merge scenarios).
- **E:** Do nothing (raise nothing; accept the waits).

## Constraints that are not negotiable

- Frozen golden files may not be edited without an operator-approved delta.
- CI workflows stay unchanged and keep running every test on every PR.
- The global unit timeout is not raised; no test is deleted.
- One pytest root per process (repo-root conftest guard).
