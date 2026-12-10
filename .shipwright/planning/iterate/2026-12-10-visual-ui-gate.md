# Iterate Spec: binding visual UI review

- **Run ID:** iterate-2026-12-10-visual-ui-gate
- **Type:** change
- **Complexity:** medium
- **Status:** draft

## Goal

Do not deliver a visibly changed web UI until an independent reviewer has looked at it on desktop and phone. Compare any referenced design with the actual running screen, without requiring a particular design tool or moving the mockup into the standard design folder.

## Acceptance Criteria

- [ ] A visibly changed web screen has current desktop and phone screenshots and real browser console evidence, and an independent reviewer judges layout and usability at both sizes. Missing or stale evidence, runtime errors or a blocking review verdict prevent delivery, regardless of iterate size.
- [ ] An explicitly referenced local HTML mockup, a routed Shipwright design, and a Claude Artifact can be compared with the affected screen at matching widths. The report distinguishes no design from a design that could not be compared, and names the differences.
- [ ] Work with no visible effect does not require a layout or usability verdict; the constitution's browser check still applies to changed frontend files. Existing Brief package checks stay intact.

## Spec Impact

Modify FR-01.11 by adding acceptance criteria; no existing criterion is removed or reworded. This is part of finishing and reviewing an iterate, not a separate product capability.

## Out of Scope

Native-only app capture, publishing or changing a mockup to make it accessible, rewriting the Test phase, exporting customer screenshots to an external review provider or committing them.

## Affected Boundaries

| Producer | Consumer | Format |
|---|---|---|
| Browser capture and structural check | Independent visual reviewer | Run-local captures and browser/structure observations |
| Visual gate evidence writer | Iterate finalization verifier | Run and revision-bound JSON verdict and evidence identifiers |

## Verification

This change modifies Shipwright's delivery tools, not an application screen. Drive the visual-check CLI and finalization verifier against isolated fixture repositories; exercise browser capture on a loopback fixture when Chromium is available.

## Internal Plan Review (opus-plan-reviewer)

- **Ran:** yes
- **Severity:** high
- **Summary:** Keep the reuse and proportionality, but make the evidence cover the actual merge candidate and close the capture and access boundaries.
- **Findings:** Merge-time enforcement and capture identity addressed in the plan by a commit-pinned post-CI check and a bundle digest. Ambiguous visual scope needs an independent decision. Private designs and their captures never go to an external code reviewer.
- **Known limitations:** The gate covers Shipwright-controlled delivery. A code host that allows a person to bypass Shipwright needs a required host-side check for the same guarantee on its own merge paths.
- **Status:** 4 addressed in the plan

## Internal Architecture Review (architecture-internal-reviewer)

- **Ran:** yes
- **Severity:** high
- **Summary:** Reuse capture and enforce against what can actually merge; do not treat an Artifact read as consent to publish or distribute.
- **Findings:** Require a fresh application revision, reject stale merge candidates, restrict mockup rendering and require independent scope evidence rather than accepting a missing manifest.
- **Known limitations:** Unavailable or non-renderable referenced Artifact content requires an authorized export, not a successful skip.
- **Status:** 3 addressed in the plan

## External Plan and Architecture Reviews

- **Plan:** GLM approved; the second leg requested revisions. Use a fresh worktree server, explicit state/readiness checks, a versioned shared receipt, unavailable-design failure, and synthetic data in the authorized image-capable session only. No external image-review fallback is introduced.
- **Architecture:** Both reviewers proposed a smaller implementation. One receipt format serves local finalization and GitHub; use one browser-local HTML input for all mockups. One reviewer handles both scope and visual quality.
- **Operator decision after spec review:** Keep normal GitHub Auto-Merge. A trusted base workflow posts one visual status per exact head; nonvisual PRs pass without screenshots or a verdict. Pilot before requiring the status (with up-to-date branches) in each repository separately. No branch protection change in this iterate. Campaign pre-merge also checks its pinned head against the current base.

## Doubt Review Disposition

- **Scope and freshness:** Published Markdown under `content/`, `pages/` and `public/` participates in scope and freshness. Tests and ordinary docs remain out of scope. Backend-only effects such as an API field displayed by unchanged code require a scope declaration from the requirements and diff. Treating every API edit as visual would force nonvisual PRs to submit evidence, contrary to the operator's instruction. Automatic inference of arbitrary backend dependencies is not proven; evaluate that gap in the advisory pilot before activation.
- **Browser readiness:** Reuse the existing Playwright setup before capture, independent of iterate size.
- **Host install:** Ship the monorepo pilot only. Other repositories need a trusted, pinned verifier installation. Mandatory host approval also requires reviewer provenance not supplied by the PR author.

## External Code Review Disposition

Both legs requested revisions. Restored browser setup, accepted trailing-slash normalization, required a declared scope for both receipt verdicts, isolated setup errors in the pilot status, turned off checkout credential persistence, and exercised a changed-base refusal. One iterate per PR remains the delivery contract; a stale head requires fresh evidence, not a choice among prior receipts. Capture states must show material below-viewport controls. Offline design containment is deliberate: unpack dependencies within the allowed local design directory rather than exposing unrelated files. GitHub-owned checkout tags follow ADR-118. The API-only scope gap and reviewer provenance remain activation prerequisites, not pilot guarantees.

## Full-suite Integration Corrections

Keep Browser Verify named in the runner, retain the 300-line skill limit, and use the shared counted-path predicate for displayed content. The GitHub workflow declares Python 3.11 explicitly. The agent inherits the explicitly resolved review tier; the integration trace adds only the visual gate's `SKIP` result for its nonvisual scenario. The hooks reference stays below its existing ceiling.

## Pre-push Review Disposition

The configured PR preflight blocked on the workflow and delivery prompts, which require manual maintainer review, and on unconfined mockup file resolution. Rendering and receipt recording now reject resolved paths outside the worktree before reading. An outside source stays in place and is compared via its authorized copy. A regression test verifies that both checkers refuse a receipt from a different run. The GitHub-owned checkout tag follows ADR-118; the third-party setup action is SHA-pinned. The workflow uses the trusted base checkout, reads candidate Git objects without executing candidate code, and writes only the advisory status for the verified head. Full WSL verification was green on the containment fix `1b081ad57`.

The local preflight verdict is not a GitHub review result. The workflow and delivery prompts remain subject to maintainer review. This change does not alter GitHub branch protection.

## GitHub review repairs

CodeQL flagged a separate path-based stat followed by a read. The renderer now checks and reads one open file handle, bounds the read, checks the descriptor target on Linux, and checks name and identity in the trusted local worktree elsewhere. A Node regression checks that refusal closes the handle without reading. The existing `plugins-misc` CI leg installs the locked Playwright dependency and Chromium so the browser test for AC159 and AC160 executes; the acceptance gate is unchanged.
