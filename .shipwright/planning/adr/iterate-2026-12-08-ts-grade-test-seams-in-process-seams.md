# Test seams of shipwright-grade are in-process runner parameters

Run `iterate-2026-12-08-ts-grade-test-seams`, campaign dfp-grade, unit Ts.

## Decision

`grade.run(argv, *, gh=None, clone_git=None)` is the only place a seam can be
set. `gh` covers the eight `gh` calls; `clone_git` covers the one network clone.
`main()` passes the argument list alone. A harness sets a seam from its own
launcher; there is no flag, environment variable or file for it.

With the clone seam set, the URL allowlist and the size cap still apply. The
global git hardening prefix belongs to the real runner and is replaced with it.

## Internal Plan Review / Internal Architecture Review

Not applicable: effective complexity is small.

## Architecture Review (external)

Verdicts: glm `revise`, openai `approve`.

- glm recommended no product change at all (tests replace module attributes).
  Rejected: the unit's scope is to add the seams, the trace harness of the next
  unit may only rely on merged seams, and an attribute patch breaks silently
  when a later extraction unit moves the code that looks the name up.

## External-Plan-Review-Findings

Verdicts: glm `approve`, openai `revise`.

| Finding | Disposition |
|---|---|
| Prove the nine-call inventory is complete and the default is unchanged | accepted-and-fixed: literal command lines pinned at the process boundary; report compared equal before and after on a real repository |
| Define the clone seam contract; failure and rejected URL on both paths | accepted-and-fixed: `test_the_clone_seam_replaces_the_process_only` |
| Size cap must still apply with the seam set | accepted-and-fixed: same test |

## External-Code-Review-Findings

Verdicts: glm `approve`, openai `revise`.

| Finding | Disposition |
|---|---|
| Expected GraphQL queries are built from the imported constants | accepted-and-fixed: both query texts pinned by SHA-256 |
| A falsy injected runner would fall through to the real command | accepted-and-fixed: `is None` checks |
| `GhRunner` not visible in the diff | rejected-with-reason: it exists already in `gh_bridge` |
| Test classifier for `git clone` is loose; `Callable[...]` alias is loose | rejected-with-reason: test-only, and the alias mirrors the existing `GhRunner` |

## Self-Review

1. Spec Compliance: pass. Nine calls seamed, each tested; nothing else.
2. Error Handling: pass. A failing injected clone ends like a failing real one.
3. Security Basics: pass. Only a Python caller can set a seam.
4. Test Quality: pass. Literal command lines, timeouts and report equality.
5. Performance Basics: pass. No new I/O.
6. Naming & Structure: pass. `GitRunner` mirrors `GhRunner`.
7. Affected Boundaries: n/a. No serialized format changes.
8. Test Hygiene Probe: pass. No findings.

## Notes for later units

- A trace harness sets the seams from a launcher that calls `grade.run`; the
  command in the instruction text stays as it is.
- A fake clone must create a `.git` directory at the destination and set
  `origin` to the address it was given, or the default enrichment of a
  github.com address does not start.
- Partial-clone local targets: today's git calls read commits only. A later
  `git log` that reads trees could fetch from the target's origin.
