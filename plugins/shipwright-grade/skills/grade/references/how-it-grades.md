# How the grade is derived

## Authoritative vs heuristic

Which target counts as which is in the skill under *How the mode is resolved*.

- **Authoritative** — graded from the target's **own** records: the same
  `collect_all` → `build_grade_inputs` → `compute_grade` path the compliance
  dashboard uses. A grader-grade of a Shipwright project therefore **equals its
  dashboard grade of the committed state by construction** (a dashboard that also reads files git ignores, such as a coverage report, can differ).
- **Heuristic** — graded by the cold-repo projection from git history + structure,
  and labelled *heuristic*. Staleness is detected when the newest recorded work
  commit is not the working-tree HEAD; a commit-less (worktree-model) log is never
  false-flagged. The fallback is **fail-safe**: any ingestion error falls back to
  heuristic rather than crashing.

## Which dimensions are scored

- **Scored locally (no network):** requirement traceability (git history);
  **size / maintainability** (static oversize-file ratio); **dependency hygiene**
  (lockfile → resolved licenses, when installed metadata is present). **Surfaced
  but unscored:** the static test inventory.
- **Scored with GitHub enrichment (`--allow-network`, or a github.com address typed as the target):** **change traceability** (GitHub PR-association
  — the share of recent commits introduced by a reviewed, merged PR; the local
  git-log `#N` fallback anti-correlates with quality, so it is kept as a raw
  provenance line but is **n/a**, not scored, without the network); **test health**
  (best-available: CI JUnit → Scorecard check-runs → static inventory floor); and
  **security** (GitHub code-scanning SARIF, suppression-aware). **Always n/a:**
  change reconciliation — the Shipwright-only dimension (the funnel hook).

## Determinism and sampling

Without GitHub enrichment the grade is **deterministic** for a given commit: only
what the commit holds is graded (never uncommitted or untracked files), a clone and
a local folder read the same history, and nothing outside a footer depends on
wall-clock time or randomness. What stays with the machine is named in the report:
dependency licences can come from installed packages, a shallow copy is graded from
the history it holds, and a commit that cannot be checked out on its own leaves the
folder graded as it lies. With
enrichment on it rests on what GitHub answered at that moment, so the same commit
can grade differently on another day or machine, and the report says so. For very large repos that
exceed the reused detectors' internal scan caps, feature inference is a
*labelled sample* (the requirement-traceability provenance is stamped
`sampled/truncated`) — so the sampling is surfaced, never hidden.
