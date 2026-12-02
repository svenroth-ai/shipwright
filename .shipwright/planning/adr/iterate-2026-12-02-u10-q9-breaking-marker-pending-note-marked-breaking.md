# A pending note can be marked breaking

Run `iterate-2026-12-02-u10-q9-breaking-marker` (campaign dfp-changelog-followups, U10, Q9). Spec: `.shipwright/planning/iterate/campaigns/dfp-changelog-followups/sub-iterates/U10-q9-breaking-marker.md`.

## Decision

A changelog drop carries an explicit breaking marker in its FILE NAME: `<run_id>_NNN.breaking.md` (writer flag `--breaking`, finalize-bundle field `changelog[].breaking`). One module, `shared/scripts/lib/changelog_drop_marker.py`, defines the marker; the writer, the aggregator and `setup-changelog.py` (which loads it by path, since plugin and shared each have a `lib` package) read it. A marked drop raises the suggested version (1.2.3 to 2.0.0; 0.x to the next minor) and renders first, and only, under `### Breaking Changes`. Nothing is guessed from the text. A drop without the suffix reads exactly as before. `release_prepare` keeps the stored version when an interrupted release already wrote a marked section and no tag exists.

## Architecture Review

Brief: marker in the file name, in a front-matter line, or in the bullet text. File name chosen: survives the old aggregator (renders a plain bullet, no crash), needs no parsing of old drops, and cannot be guessed from wording. External: glm approve, openai revise (selection parity with the aggregator; flipped marker on identical text). Internal (opus): approve. Integrated: `count_breaking` follows the aggregator's read rules; a flipped marker raises `ChangelogDropError` (D160).

## External-Plan-Review-Findings

| Finding | Severity | Disposition |
|---|---|---|
| Partial deploy: shared and plugin must ship together | high (openai) | accepted limit (D162) |
| Count must follow the aggregator's selection rules | medium | accepted-and-fixed: `count_breaking` |
| Flipped marker on identical text duplicates the bullet | medium | accepted-and-fixed: refused (D160) |
| Finalize-bundle boolean and ordering tests | medium | accepted-and-fixed |

## External-Code-Review-Findings

| Finding | Severity | Disposition |
|---|---|---|
| `Path.cwd()` instead of the project root | low | rejected-with-reason: all of setup uses cwd |
| Zero commits with a marked drop | low | rejected-with-reason: matches the "nothing to release" stop |
| Golden approved deltas emptied | medium | accepted per brief section 2: `--repin` replaces them (D164) |
| 0.x reason text mismatch in docs | low | accepted-and-fixed |
| Concurrent counter | low | accepted limit (D162) |

## Doubt-Review-Findings

Round 1: interrupted re-run suggested a patch (high, fixed in `release_prepare`, D165); case-insensitive glob (fixed); PR-review skip-safety (already excluded, pinned by a test); SKILL Step 5 Edit rename (frozen, D166). Round 2: two medium edge paths of the interrupted-release guard (reason text in ask mode; run state lost after 48 h or a crash) and three lows, accepted and recorded as D167 and D168.

## Self-Review

All 7 items pass (record `self`): spec compliance, error handling, security basics, test quality (25 tests including subprocess boundary tests), performance, naming and structure, affected boundaries (drop file name producer writer/bundle, consumers aggregator/setup/release_prepare, one shared definition).

## Confidence Calibration

Probes: (1) real writer, setup and aggregator as scripts in a scratch git repo: marked gives 2.0.0 and Breaking Changes, plain text with `**BREAKING**` in the bullet gives 1.2.4; (2) old unmarked drops byte-identical; (3) interrupted re-run keeps the stored version; (4) F0.5 cli probe, exit 0. Asymptote reached. Not probed: two writers at the same instant (D162), a run state older than 48 h (D168).
