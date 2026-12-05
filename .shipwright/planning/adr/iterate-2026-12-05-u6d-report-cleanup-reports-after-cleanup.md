# Report cleanup: change activity block, deduplicated CycloneDX SBOM, questions-first audit report

## Decision

Three reports of the compliance evidence are reshaped (intent pyramid unit U6d, brief sections 6b and 9):

- **Change history.** The dashboard gains a folded block `Change activity` (`_change_activity.py`): recorded work events per capability of the declared intent, last 30 days (against the pinned document timestamp, never the clock) and all time, the AI share of commits (the `Co-authored-by` trailer, R1) and a link to `CHANGELOG.md`. `change-history.md` becomes a pointer with the commit count and the three AI attribution rows.
- **SBOM.** One dedup step in the collector (`collectors/_dep_merge.py`: ecosystem, canonical name, version; scope runtime wins; resolved license beats unknown beats not-installed; npm versions are the installed ones). `sbom.md` is a summary of at most 10 lines below its provenance header, with the full table folded; `sbom.cdx.json` (CycloneDX 1.5) is written beside it by the same producer.
- **Audit report.** `audit-report.md` keeps its three header lines (`Project:` shows the directory name) and then reads: one result sentence, the plain questions per group with a result, failures as found / why / fix, advisories, passes folded, everything that did not run as one folded line without a fix command (`audit/_audit_report_render.py`).

## Deviation from the brief, recorded

The brief says change-history is dropped as a document and the SBOM is replaced by the JSON. Both files **stay** at their paths with short bodies, as `test-evidence.md` did in U6a2. Reason: the Command Center WebUI (a separate repository, never edited here) lists both by name in the Ship's Log and its e2e fixtures A16 and A16b seed both. `phase_validators_late.py` also requires both. Deleting them is a cross-repo change: a WebUI iterate must first expect the document list without them, then Shipwright drops the requirement, the I3/I4 checks, the snapshot lists, the E3/E4 renders and the adopt seeding. The reader inventory is pinned by `shared/tests/test_report_cleanup_readers_inventory.py` and `plugins/shipwright-compliance/tests/test_report_cleanup_readers.py`, and recorded in `docs/hooks-and-pipeline.md`.

## Decisions inside the unit

- **`sbom.cdx.json` is derived and local.** It is in `DERIVED_SNAPSHOTS`, out of `RESTORABLE_SNAPSHOTS`, in `BEST_EFFORT_CARRY`, gitignored (template and framework block) and excluded from the seven-file release refresh (`compliance_refresh.EXCLUDED`; the operator's pin is not widened). No Shipwright component consumes it yet. The consequence is stated: the tagged release evidence is the committed `sbom.md`, which therefore keeps the full table folded. Publishing the CycloneDX file with a release is a follow-up and the operator's decision.
- **The content floor.** `compliance_refresh.content_floor_violation` refuses a regenerated document under half of the committed size. `change-history.md` shrinks from a per-commit table to a pointer, so the first release after this lands needs `--allow-shrink` once (pinned by `test_the_stub_is_much_smaller_than_the_old_listing_so_the_release_floor_needs_allow_shrink`; said in `docs/hooks-and-pipeline.md` and the changelog drop). `sbom.md` keeps its table and does not trip it in this repository; a project with many unlicensed or duplicate rows may need the same one-time `--allow-shrink`.
- **The spec's "make readers tolerate the absence first"** is not done: the files are still written, so no reader sees an absence. That belongs to the later deletion step.
- **Capability rule is the intent report's.** An FR with an empty or undeclared capability is Unassigned; there is no second derivation.
- **npm and pypi names are canonicalised differently** (PEP 503 for pypi, only case-folded for npm), because `lodash.merge` and `lodash-merge` are two packages on npm.
- **Stated limits.** No copy of the CycloneDX schema ships in this repository, so the tests pin the required structure and not the schema. Two different resolved licenses for one package keep the alphabetically first (no conflict is surfaced). The AI share counts a commit when its author or a co-author trailer names Claude (AC21 says so since the spec review). It counts all commits in the collected history, not only those up to the pinned timestamp. Package counts and the Control Grade's dependency-hygiene line can drop once on upgrade because duplicates are gone.

## Architecture review

External: glm approve, openai approve (a low finding asked whether the CycloneDX file has a consumer; answered above). Internal (architecture-internal-reviewer, opus): approve, conditions met (ADR deviation note, pinned audit header, one shared deduplicated list, AI-attribution fixture with co-author trailers, CycloneDX stated as local only).

## Plan review

External: glm revise, openai revise. Internal (opus-plan-reviewer): two high findings accepted and built in (the release content floor and the missing package inventory in release evidence: the table stays folded in `sbom.md`; change-history needs `--allow-shrink` once), plus the reader-inventory correction, per-ecosystem name rules, installed npm versions, "commit history unavailable" instead of 0 percent, advisories kept visible, a per-group "why" map with a registry test, and the snapshot-list files named. Also taken after the spec review: the `Project:` line shows the directory name, not the absolute path.

## External code review

glm approve, openai revise. Taken: a failed `sbom.cdx.json` write removes an older copy so a stale inventory never sits beside a fresh summary; an event counts under Unassigned only when none of its requirements has a declared capability; the audit question row keeps the did-not-run count next to a failure; "No check ran." replaces "All 0 checks passed"; an npm runtime/dev test across workspaces was added. Not taken: the AI share recognises Claude only, as `CommitEntry.is_ai_assisted` always did (a Codex trailer is a separate follow-up in the shared attribution detector); npm workspace-local installs that appear in the lockfile only under `<workspace>/node_modules/...` fall back to the declared range, so two workspaces with different ranges can stay two rows (stated limit, no test fixture in this repo for it).

## Code review (opus, round 1: reject, fixed)

Two correctness findings were fixed: the npm pre-dedup key now uses the resolved (installed) version, so two workspaces with one range and two installed versions keep both rows; `DependencyInfo.declared` marks every row whose version is only a range or floor (npm and pypi) and the CycloneDX property follows it; the serial number now hashes the serialized components. Not taken, as follow-ups: removing `mermaid.commit_type_pie` and `license_pie` (no production caller left, still unit-tested), parsing the lockfile once per manifest instead of once per package, and a shared path helper for `escape_cell`.

## Doubt review (opus: pass, two mediums fixed)

Fixed: `change-history.md` says "Commit history unavailable" (never "No commits found") when work events exist but git history could not be read, so the document never states a timeout as a fact (it says "unavailable"); the pointer lines no longer claim `CHANGELOG.md` lists every commit (released changes: `CHANGELOG.md`, every commit: `git log`). Documented, not changed: the `sbom.md` floor claim is conditional on the repository. Rebutted: the `sbom.cdx.json` is local and gitignored and the `declared-range` property marks a declared purl version (dropping `@version` from the purl and adding `metadata.component` stay a follow-up with the first consumer); the serial number is over the components only, because no consumer keys BOMs by it yet.

## Lost coverage, stated (doubt review, last round)

The release content floor was the guard against a git timeout emptying `change-history.md` (`compliance_refresh.py` docstrings). The pointer body shrinks only about 10 percent when the history is unavailable, so the 50 percent floor no longer fires for that case: two timed-out passes would agree and the refresh could commit an honest "Total commits: unavailable" document as release evidence. The wording is truthful, the numbers are missing. Not fixed in this unit (it would widen `compliance_refresh.py` by a marker check and a test in the release area that U6c is changing); follow-up: make the refresh treat the "Commit history unavailable" marker in a regenerated `change-history.md` as a failed path. The "unavailable" wording also covers an empty or non-git history, a stated limit.

## Not done

- Making the three readers tolerate absence (see above).
- A published/committed `sbom.cdx.json` and an explicit full-versus-diff marker for test evidence (carried over from U6a2): follow-ups.
- Running the WebUI e2e: the WebUI repository is read only from here; the expectation (both files listed, a missing one skipped) is verified at the source (`shipslog-docs-reader.ts`) and pinned from the Shipwright side.
