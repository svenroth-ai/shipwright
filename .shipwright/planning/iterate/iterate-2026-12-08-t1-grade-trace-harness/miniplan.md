# Mini-plan: T1, trace harness of shipwright-grade

## Goal
Freeze today's observable behaviour of `shipwright-grade` as five replayable scenarios before any
conversion unit moves prose or code. Test code only; no file the plugin runs changes.

## Approach
All new files under `plugins/shipwright-grade/tests/golden/`:

- A test-side launcher calls the existing seam `grade.run(argv, gh=, clone_git=)` with a stand-in
  `gh` and a stand-in clone (a local `file://` copy). Both argument lists are logged; any real `gh`
  process is refused.
- Scratch repositories with pinned identity, dates and LF bytes, and an explicit environment (no
  inherited keys, no user or system git config, `GIT_ALLOW_PROTOCOL=file`, dead proxies).
- One replay driver with one step, `grade`: the one command the prose prescribes, run from the user's
  project directory with no input.
- Scenarios S1 to S5 (the five of the conversion definition), each a list of labelled runs.
- Golden traces through the shared `golden_trace` recorder (unchanged): report values, stdout, stderr,
  exit codes, the ordered call log, "graded repositories unchanged", "temporary clone removed".
- Oracles per acceptance criterion AC01 to AC09 that read the runs, not the committed trace.
- Coverage checks P8a (inventory sections), P8b (commands and conditionals of a pinned prose copy),
  P8c (criteria).
- The freeze test with its `REQUIRED` list; no lock yet (the next unit writes it).

## Behaviour recorded as it is
Known findings are recorded, not fixed: a company GitHub server's repository is looked up on
github.com when enrichment is asked for; a private repository given as a web address is enriched
after the private flag alone; the session questions have no input.

## Alternative approach considered
Reuse the existing unit tests as the baseline. Rejected: they assert selected properties, not the
whole observable output, so a conversion could change a report without any of them failing.

## Risks
- Traces must be identical on Windows and Linux.
- Traces contain strings authored by the compliance engine (the shared rubric), so a rubric change
  elsewhere in the repository changes them.
- The stand-in `gh` answers are invented; they exercise the parsing paths, not GitHub's real shapes.
