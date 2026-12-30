# Requirements Traceability Matrix

Generated: 2026-12-30T11:24:17.827705+00:00
Source-State: run=iterate-2026-12-30-stale-plugin-mirrors base=51f19d1f687f release=v0.40.0
Consistency-audit: Audit for release v0.40.0 (base 51f19d1), ran 2026-12-30: 0 open findings; on demand: last run 2026-07-28 (155 days earlier) — FAIL

**23 of 33 requirements are tested and current; 10 need attention: 6 never verified, 4 tested with a gap in the test layers.**

## Needs attention

- [FR-01.04](../../.shipwright/planning/01-adopted/spec.md#fr-0104) Mockups from requirements — Tested, but no end-to-end test tagged to it
- [FR-01.12](../../.shipwright/planning/01-adopted/spec.md#fr-0112) Local project preview — Tested, but no end-to-end test tagged to it
- [FR-01.15](../../.shipwright/planning/01-adopted/spec.md#fr-0115) Cross-repo output contract — Tested, but no end-to-end test tagged to it
- [FR-01.21](../../.shipwright/planning/01-adopted/spec.md#fr-0121) Codex Plugin Distribution — Tested, but no end-to-end test tagged to it
- [FR-01.25](../../.shipwright/planning/01-adopted/spec.md#fr-0125) Technology profile selection — Never verified
- … and 5 more in the table below

## Requirements by capability

| Requirement | Status | Tests passing | Last verified | Scenario |
|-------------|--------|---------------|---------------|----------|
| **CAP-01 Build new** (5 of 8 tested) | | | | |
| [FR-01.01](../../.shipwright/planning/01-adopted/spec.md#fr-0101)<a id="rtm-fr-0101"></a> End-to-end delivery pipeline | Tested | 19538/19606 | 2026-12-06 ([iter](#evt-050ab19b32f84b41)) | SCN-02, SCN-14 |
| [FR-01.02](../../.shipwright/planning/01-adopted/spec.md#fr-0102)<a id="rtm-fr-0102"></a> Project decomposition into scoped units | Tested | 17264/17323 | 2026-12-05 ([iter](#evt-e1b9768645ea46b6)) | SCN-02 |
| [FR-01.03](../../.shipwright/planning/01-adopted/spec.md#fr-0103)<a id="rtm-fr-0103"></a> Implementation planning with independent review | Tested | 25593/25701 | 2026-11-11 ([iter](#evt-c18bcb5a57a242b9)) | SCN-02 |
| [FR-01.04](../../.shipwright/planning/01-adopted/spec.md#fr-0104)<a id="rtm-fr-0104"></a> Mockups from requirements | Tested, but no end-to-end test tagged to it | 17264/17323 | 2026-12-05 ([iter](#evt-e1b9768645ea46b6)) | SCN-02, SCN-15 |
| [FR-01.05](../../.shipwright/planning/01-adopted/spec.md#fr-0105)<a id="rtm-fr-0105"></a> Test-driven build of planned sections | Tested | 18419/18465 (diff run) | 2026-12-09 ([iter](#evt-d017d42ddc4a47da)) | SCN-02 |
| [FR-01.12](../../.shipwright/planning/01-adopted/spec.md#fr-0112)<a id="rtm-fr-0112"></a> Local project preview | Tested, but no end-to-end test tagged to it | 463/463 | 2026-10-31 ([iter](#evt-6e3151fd)) | SCN-02 |
| [FR-01.16](../../.shipwright/planning/01-adopted/spec.md#fr-0116)<a id="rtm-fr-0116"></a> Guided requirement elicitation | Tested | 18856/18921 | 2026-11-29 ([iter](#evt-50a3e4713ecb4985)) | SCN-02 |
| [FR-01.25](../../.shipwright/planning/01-adopted/spec.md#fr-0125)<a id="rtm-fr-0125"></a> Technology profile selection | Never verified | — | — | SCN-02, SCN-05 |
| **CAP-02 Verify** (5 of 9 tested) | | | | |
| [FR-01.06](../../.shipwright/planning/01-adopted/spec.md#fr-0106)<a id="rtm-fr-0106"></a> Multi-level project testing | Tested | 32492/32588 | 2026-12-08 ([iter](#evt-374c93657d3444ac)) | SCN-02 |
| [FR-01.07](../../.shipwright/planning/01-adopted/spec.md#fr-0107)<a id="rtm-fr-0107"></a> Security scanning and remediation | Tested | 46/46 | 2026-12-05 ([iter](#evt-49f5112144724cc0)) | SCN-06 |
| [FR-01.15](../../.shipwright/planning/01-adopted/spec.md#fr-0115)<a id="rtm-fr-0115"></a> Cross-repo output contract | Tested, but no end-to-end test tagged to it | 12433/12433 | 2026-09-15 ([iter](#evt-0bf72871)) | SCN-17 |
| [FR-01.17](../../.shipwright/planning/01-adopted/spec.md#fr-0117)<a id="rtm-fr-0117"></a> Independent re-check on the code host | Tested | 33184/33292 (diff run) | 2026-12-25 ([iter](#evt-2328b9fb14854a8c)) | SCN-07 |
| [FR-01.19](../../.shipwright/planning/01-adopted/spec.md#fr-0119)<a id="rtm-fr-0119"></a> Recovery of a broken shared branch | Tested | 32872/32968 (diff run) | 2026-12-09 ([iter](#evt-f637e6df95de4879)) | SCN-07 |
| [FR-01.29](../../.shipwright/planning/01-adopted/spec.md#fr-0129)<a id="rtm-fr-0129"></a> Independent review of ongoing changes | Tested | 34333/34441 | 2026-12-25 ([iter](#evt-845180ef89da4c0e)) | SCN-01 |
| [FR-01.30](../../.shipwright/planning/01-adopted/spec.md#fr-0130)<a id="rtm-fr-0130"></a> Deliver finished changes | Never verified | — | — | SCN-01, SCN-07 |
| [FR-01.31](../../.shipwright/planning/01-adopted/spec.md#fr-0131)<a id="rtm-fr-0131"></a> Verify ongoing changes with local tests | Never verified | — | — | SCN-01 |
| [FR-01.33](../../.shipwright/planning/01-adopted/spec.md#fr-0133)<a id="rtm-fr-0133"></a> Apply project quality controls | Never verified | — | — | — |
| **CAP-03 Ship** (2 of 2 tested) | | | | |
| [FR-01.08](../../.shipwright/planning/01-adopted/spec.md#fr-0108)<a id="rtm-fr-0108"></a> Deployment and rollback | Tested | 463/463 | 2026-10-31 ([iter](#evt-6e3151fd)) | SCN-03 |
| [FR-01.09](../../.shipwright/planning/01-adopted/spec.md#fr-0109)<a id="rtm-fr-0109"></a> Release notes and changelog | Tested | 33184/33292 (diff run) | 2026-12-25 ([iter](#evt-2328b9fb14854a8c)) | SCN-03 |
| **CAP-04 Prove** (4 of 4 tested) | | | | |
| [FR-01.10](../../.shipwright/planning/01-adopted/spec.md#fr-0110)<a id="rtm-fr-0110"></a> Audit-ready compliance evidence | Tested | 34356/34464 | 2026-12-25 ([iter](#evt-ea2dd53e940b4a3f)) | SCN-10 |
| [FR-01.18](../../.shipwright/planning/01-adopted/spec.md#fr-0118)<a id="rtm-fr-0118"></a> /shipwright-grade | Tested | 33223/33319 | 2026-12-09 ([iter](#evt-8d547bff62284c1a)) | SCN-08 |
| [FR-01.20](../../.shipwright/planning/01-adopted/spec.md#fr-0120)<a id="rtm-fr-0120"></a> Context-Cost Meter | Tested | 32990/33086 | 2026-12-08 ([iter](#evt-2d722ce1ec4a4fb0)) | SCN-16 |
| [FR-01.32](../../.shipwright/planning/01-adopted/spec.md#fr-0132)<a id="rtm-fr-0132"></a> Curate decision records and agent guidance | Tested | 120/120 | 2026-12-30 ([iter](#evt-37fcfab199b147e4)) | — |
| **CAP-05 Evolve** (4 of 4 tested) | | | | |
| [FR-01.11](../../.shipwright/planning/01-adopted/spec.md#fr-0111)<a id="rtm-fr-0111"></a> Ongoing change at the depth it deserves | Tested | 33169/33275 (diff run) | 2026-12-24 ([iter](#evt-2d30ea9132024917)) | SCN-01, SCN-12 |
| [FR-01.14](../../.shipwright/planning/01-adopted/spec.md#fr-0114)<a id="rtm-fr-0114"></a> Triage Inbox | Tested | 32352/32448 | 2026-12-07 ([iter](#evt-00a571a52f9849a2)) | SCN-06 |
| [FR-01.22](../../.shipwright/planning/01-adopted/spec.md#fr-0122)<a id="rtm-fr-0122"></a> Operator reminders | Tested | 15207/15266 | 2026-11-21 ([iter](#evt-88cd0d3182234b44)) | SCN-16 |
| [FR-01.28](../../.shipwright/planning/01-adopted/spec.md#fr-0128)<a id="rtm-fr-0128"></a> Run unattended campaigns | Tested | 34145/34252 | 2026-12-16 ([iter](#evt-41253d47528d4e2b)) | SCN-13, SCN-14 |
| **CAP-06 Extend** (0 of 1 tested) | | | | |
| [FR-01.26](../../.shipwright/planning/01-adopted/spec.md#fr-0126)<a id="rtm-fr-0126"></a> Architecture rules per technology profile | Never verified | — | — | SCN-05 |
| **CAP-07 Install** (2 of 2 tested) | | | | |
| [FR-01.23](../../.shipwright/planning/01-adopted/spec.md#fr-0123)<a id="rtm-fr-0123"></a> Install with a built-in setup check | Tested | 19538/19606 | 2026-12-06 ([iter](#evt-050ab19b32f84b41)) | SCN-09 |
| [FR-01.24](../../.shipwright/planning/01-adopted/spec.md#fr-0124)<a id="rtm-fr-0124"></a> Update the marketplace install | Tested | 20720/20801 (diff run) | 2026-12-30 ([iter](#evt-8165bb3e1e0e4e3d)) | SCN-17 |
| **CAP-08 Take over** (1 of 1 tested) | | | | |
| [FR-01.13](../../.shipwright/planning/01-adopted/spec.md#fr-0113)<a id="rtm-fr-0113"></a> Onboarding an existing codebase | Tested | 32492/32588 | 2026-12-08 ([iter](#evt-374c93657d3444ac)) | SCN-04 |
| **CAP-09 Enforce** (0 of 2 tested) | | | | |
| [FR-01.21](../../.shipwright/planning/01-adopted/spec.md#fr-0121)<a id="rtm-fr-0121"></a> Codex Plugin Distribution | Tested, but no end-to-end test tagged to it | 33227/33323 | 2026-12-09 ([iter](#evt-655dbfdce3e546a2)) | SCN-11 |
| [FR-01.27](../../.shipwright/planning/01-adopted/spec.md#fr-0127)<a id="rtm-fr-0127"></a> Deterministic-first plugin conversion | Never verified | — | — | — |

> **How to read this** — *Status* is one phrase per requirement. Status words: Tested · Failing (the latest run recorded failed tests) · Needs re-verification (behaviour changed since the last test run) · Never verified · Work recorded, no test run · Tested, but <gap> (a required test layer has no tagged or no passing test) · Open finding (links the inbox card). *Tests passing* is `passed/total` of the latest run that executed tests (unless the status says Failing, a gap to the total means skipped tests; `(diff run)` means that run executed only part of the tests). *Last verified* is that run's date; age is informational, not a penalty. *Scenario* lists the key scenarios whose path passes the requirement (from `## Scenario paths`).

## Verification Timeline

Per requirement, the 10 most recent work events that touched it (plus the run its Last verified date points at, listed last); the event log keeps the rest.

<details>
<summary>FR-01.01 End-to-end delivery pipeline — 43 events (showing 10 of 43)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-050ab19b32f84b41"></a>Two more key scenarios (describe a product and get a running app, install on a fresh machine) now have tests, and Shipwright own release stops when a key scenario is red or the suite is slower than 30 minutes. | iterate | feature | 19538/19606 | — | 2026-12-06 |
| <a id="evt-765e171312f846e0"></a>The requirement for the delivery pipeline no longer also carries the rules for choosing and checking a technology profile: those now have requirements of their own. | iterate | change | 19025/19094 | — | 2026-12-05 |
| <a id="evt-363a64065e944e5b"></a>shipwright-run: a phase-runner result may report waiting_for_merge with the PR URL; the loop then holds the changelog task (nothing failed, run not complete, deploy not planned), next and resume show a card with the link and what to do, the Stop hook prints PIPELINE WAITING, and on Resume the same task is dispatched again; a later ok result moves on to deploy or ends the run. Inert until U6. FR-01.01 AC39. | iterate | feature | 28204/28318 | — | 2026-11-28 |
| <a id="evt-82d1b312e2594355"></a>Two criteria moved to the ongoing-change requirement as AC53 and AC54; the never-bypass-hooks criterion is now a scan of the iterate plugin and campaign loop. | iterate | change | 1455/1456 | — | 2026-11-16 |
| <a id="evt-645f6f0c09354121"></a>Rendered architecture rules no longer claim a linter check that a project may not have, the review record now keeps the code reviewer's notes, and the runner contract forbids bypassing git hooks. | iterate | change | 26110/26222 | — | 2026-11-16 |
| <a id="evt-c9ed2b76fd1f4961"></a>The Supabase app's two architecture lint rules are now checked at the end of the build phase and can be restored with one command if create-next-app replaced the lint configuration. | iterate | bug | 12254/12305 | — | 2026-11-16 |
| <a id="evt-945b846672d44a5e"></a>The code reviewer now reads the rules block in the conventions file and checks every change against it, and the building guide explains how to add a rule. | iterate | feature | 26214/26214 | — | 2026-11-16 |
| <a id="evt-ea2dde7ae30e4970"></a>This repository now has its own stack profile with the plugin-project rules plus the rules that only exist here, and agents working in it read them in the conventions file. | iterate | feature | 14807/14862 | — | 2026-11-16 |
| <a id="evt-21bf92fa80334e6d"></a>Projects that are Claude Code plugins now get their own stack profile with architecture rules, and adopt picks it for Python plugin repos while other repos keep the profile they had. | iterate | feature | 26102/26214 | — | 2026-11-16 |
| <a id="evt-70f45bb4ae594a29"></a>ESLint config template for supabase-nextjs scaffolds carrying the profile's two architecture lint rules; project skill step writes it; real ESLint test replaces the Python emulation | iterate | feature | 15560/15620 | — | 2026-11-16 |

</details>

<details>
<summary>FR-01.02 Project decomposition into scoped units — 18 events (showing 10 of 18)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-e1b9768645ea46b6"></a>The project phase now writes down what the product is for, what it is not, its capabilities and key scenarios before any requirement, and shows them on a page. | iterate | feature | 17264/17323 | — | 2026-12-05 |
| <a id="evt-82392988"></a>Requirements are now checked for whether they can still be split into separate capabilities, and the project skill refuses to finish a requirement that fails the scope test. | iterate | feature | 17182/17244 | — | 2026-11-08 |
| <a id="evt-6e3151fd"></a>Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-87a41018"></a>Brief-package intake runs the Project content check and warns on missing kit tokens (E4, F6) | iterate | feature | 13590/13645 | — | 2026-10-29 |
| <a id="evt-873cdc7a"></a>Brief intake from a package directory and Project brief mode | iterate | feature | 13321/13321 | — | 2026-10-25 |
| <a id="evt-a3b055e4"></a>For every requirement in the checklist that a human still has to judge (no automatic check possible), we added a test that fails if the underlying instruction text is ever changed or deleted, so silent drift gets caught -- without building any AI judge or scoring gate, which the campaign explicitly ruled out. | iterate | change | 10987/10987 | — | 2026-09-16 |
| <a id="evt-767b12ed"></a>Pre-existing spec content written before two new project-elicitation checks existed no longer hard-fails those checks; only genuinely new content is judged strictly. | iterate | change | 11273/11308 | — | 2026-09-12 |
| <a id="evt-dc1ab311"></a>Added tests that prove 21 of 25 requirement checkpoints for the project-requirements skill and the shared guided-elicitation method actually work as described; the other 4 are either an agent's own live judgement call with no coded gate, or already proven by pre-existing tests that live outside this unit's two declared test roots. | iterate | change | 10759/10793 | — | 2026-09-12 |
| <a id="evt-c7218ecd"></a>Added automatic checks that block /shipwright-project from finishing if requirements skip a stated basis, contain implementation detail, are grouped emptily, or are missing starting guidance; cited already-shipped elicitation checks for the other three lines. | iterate | change | 10637/10669 | — | 2026-09-11 |
| <a id="evt-4e540ccf"></a>the review cascade is a standing request in CLAUDE.md; workflows are not | iterate | change | 7815/7831 | — | 2026-07-28 |

</details>

<details>
<summary>FR-01.03 Implementation planning with independent review — 15 events (showing 10 of 15)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-c18bcb5a57a242b9"></a>The GPT reviewer can now be given an ordered list of routes (codex, openrouter, direct) and moves on to the next one when a route is missing or fails, instead of ending without a review. | iterate | feature | 25593/25701 | — | 2026-11-11 |
| <a id="evt-a39a3926f8b4455b"></a>External review: reviews_expected/missing_legs, opt-in require_all_legs/--min-reviews strictness, partial marker in the review state (issue #1035) | iterate | feature | 25571/25679 | — | 2026-11-11 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-990d13d9"></a>Both /shipwright-plan and /shipwright-iterate now ask, before any outside review, whether the work should be built at all. | iterate | feature | 12021/12066 | — | 2026-09-28 |
| <a id="evt-0d846734"></a>Marked 28 of FR-01.03 (plan review) and FR-01.04 (design) requirements as proven by existing or newly-added tests, and recorded why the other 5 (two DeepSeek-specific ACs superseded by GLM, one design AC whose full 'others untouched' claim the production gate does not enforce, and two plan-review ACs with no artifact a deterministic check can observe mid-session) cannot be bound. | iterate | change | 19317/19375 | — | 2026-09-12 |
| <a id="evt-cc678519"></a>The plan reviewer's Claude model can now be set per project (defaulting to the session model), the same way the other three review roles already work, instead of always being locked to Opus. | iterate | feature | 8804/8804 | — | 2026-08-08 |
| <a id="evt-60cd7b75"></a>The plan-review step now always gets an independent AI reviewer to check the plan before it can be approved, instead of sometimes relying only on the plan author checking their own work. | iterate | change | 18/18 | — | 2026-08-07 |
| <a id="evt-3f30a713"></a>architecture review pass — a second external call asking whether a change should be built at all | iterate | change | 8615/8615 | — | 2026-08-06 |
| <a id="evt-c42985a5"></a>External reviews now use DeepSeek and GPT with verified zero-retention routing, while older Gemini records still work. | iterate | change | 18/18 | — | 2026-08-04 |
| <a id="evt-368b0d6c"></a>name the blocker instead of reporting a weaker signal | iterate | change | — | — | 2026-07-27 |

</details>

<details>
<summary>FR-01.04 Mockups from requirements — 19 events (showing 10 of 19)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| The project phase now writes down what the product is for, what it is not, its capabilities and key scenarios before any requirement, and shows them on a page. | iterate | feature | 17264/17323 | — | 2026-12-05 |
| <a id="evt-7929a8c8"></a>A run that follows an approved brief now compares each screen at its own size, fixes plain style and seed-data differences itself, and records capabilities marked as having no screen without asking. | iterate | feature | 1893/1900 | — | 2026-11-04 |
| <a id="evt-92494dd7"></a>A finished change that found no matching acceptance criterion must now add one or give the one allowed reason, and 11 earlier gaps now have plain criteria. | iterate | change | 1263/1269 | — | 2026-10-31 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-71b18dc3"></a>The design kit can now build a reply board: threads with nested comments, a list beside one selected item, counts on tabs, a highlighted draft with a copy button. | iterate | feature | 224/225 | — | 2026-10-29 |
| <a id="evt-3092ab7f"></a>The design phase's check for files it should not touch now keeps its start-of-session record when commits land, ignores records from other runs, and refuses to pass silently from a subdirectory. | iterate | change | 221/222 | — | 2026-10-29 |
| <a id="evt-4454be2c"></a>Design composes Brief-package screens from the Untitled UI kit (prose only, Option B) | iterate | change | 1108/1108 | — | 2026-10-28 |
| <a id="evt-e712f71d"></a>The Design phase no longer stops to ask you to commit the previous phase output first. | iterate | bug | 194/194 | — | 2026-10-28 |
| <a id="evt-043381e0"></a>The design phase can now take the brand from the operator's Design System on claude.ai, map it to the Untitled UI kit tokens, check readability and fix weak colours, without shipping any brand in the plugin. | iterate | feature | 184/184 | — | 2026-10-28 |
| <a id="evt-9dedfde3"></a>The design phase now has a complete, accessible Untitled UI component kit where colours, fonts and shadows come only from a token set, so a brand guideline can change the look without touching components. | iterate | feature | 182/182 | — | 2026-10-27 |

</details>

<details>
<summary>FR-01.05 Test-driven build of planned sections — 19 events (showing 10 of 19)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-d017d42ddc4a47da"></a>The command guard no longer lets a large dangerous command through at random when its precise check cannot decide. | iterate | bug | 18419/18465 | — | 2026-12-09 |
| <a id="evt-15b0ae399cc84ada"></a>Command guard reads substitutions and keeps no recursive-delete rule | iterate | bug | 33022/33118 | — | 2026-12-08 |
| <a id="evt-3cf489cfcb6c441b"></a>New projects are now told to keep undo files in their own folder, and the rulebook lists all blocked commands. | iterate | bug | 33013/33109 | — | 2026-12-08 |
| <a id="evt-f29acbad05be4ef7"></a>Shell guards and compliance gates cover PowerShell and say why they block | iterate | change | 32887/32983 | — | 2026-12-08 |
| <a id="evt-d3c957e057cb44ec"></a>Assistants are now stopped from throwing away uncommitted work or skipping git's checks. | iterate | feature | 31984/32080 | — | 2026-12-08 |
| <a id="evt-1e9df950d4e442aa"></a>The design and plan readers stop treating a finished project as an autonomous run. | iterate | bug | 3/3 | — | 2026-12-05 |
| <a id="evt-a8a0cc28"></a>The requirement for the dangerous-command guard no longer claims it can never block harmless work; it now says that when the precise check cannot decide, a stricter fallback applies. | iterate | change | 173/173 | — | 2026-11-08 |
| <a id="evt-2a5004a8"></a>In unattended runs the plan now settles disagreements between approved screens and written sections by a fixed rule instead of asking a person, and the build follows the recorded decision. | iterate | feature | 471/471 | — | 2026-11-04 |
| A finished change that found no matching acceptance criterion must now add one or give the one allowed reason, and 11 earlier gaps now have plain criteria. | iterate | change | 1263/1269 | — | 2026-10-31 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |

</details>

<details>
<summary>FR-01.06 Multi-level project testing — 25 events (showing 10 of 25)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-374c93657d3444ac"></a>The boundary coverage report now works when it is run from the installed plugins inside your own project. | iterate | bug | 32492/32588 | — | 2026-12-08 |
| <a id="evt-89025cfaaa1b4a0e"></a>Five functions stop skipping a whole project that sits under a skip-named folder. | iterate | bug | 2/2 | — | 2026-12-05 |
| <a id="evt-3d84514bf75d4534"></a>The performance-check tool's dependencies were updated so two known denial-of-service advisories no longer apply. | iterate | bug | 16618/16704 | — | 2026-12-02 |
| A run that follows an approved brief now compares each screen at its own size, fixes plain style and seed-data differences itself, and records capabilities marked as having no screen without asking. | iterate | feature | 1893/1900 | — | 2026-11-04 |
| <a id="evt-3dcbcf92"></a>The end-to-end run can hand the launch command over again after the modal navigated, because the command is now captured reliably. | iterate | change | 88/88 | — | 2026-11-01 |
| <a id="evt-c2b8b3ac"></a>The end-to-end run now goes on when the modal already launched the task instead of dying for a Launch button that never shows. | iterate | change | 85/85 | — | 2026-11-01 |
| <a id="evt-34211c87"></a>The end-to-end check now fails a build that replaced, changed or added to the recorded answers the package ships. | iterate | change | 100/100 | — | 2026-11-01 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-d9f806c4"></a>The end-to-end test harness can now check a skill-plus-board app through its API and board page, and a stopped run can be resumed. | iterate | feature | 667/667 | — | 2026-10-29 |
| <a id="evt-4a925f7f"></a>Screenshot check for a served board (route plus steps) and CSP-safe capture (E5, F2, F3) | iterate | bug | 404/405 | — | 2026-10-29 |

</details>

<details>
<summary>FR-01.07 Security scanning and remediation — 19 events (showing 10 of 19)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-49f5112144724cc0"></a>The diff scan keeps changed files when --path is a repo subfolder or a name has non-ASCII characters. | iterate | bug | 46/46 | — | 2026-12-05 |
| <a id="evt-2ab85e2800564ae2"></a>The security merge check now fails when the scan for hidden instructions crashed or left no usable report, instead of counting zero findings; a scan switched off on purpose only warns. | iterate | change | 26735/26847 | — | 2026-11-20 |
| <a id="evt-db04dcbc41f84c39"></a>The security scan now also warns about package-source redirects, data-sending hooks, hidden padding, safety-removing wording, unlimited tool grants and programs disguised as documents, without ever blocking a release. | iterate | feature | 26711/26823 | — | 2026-11-20 |
| <a id="evt-85780aa8"></a>The security scan now ignores only its own reports folder and warns when an older scan already ignored the whole .shipwright directory. | iterate | bug | 1086/1093 | — | 2026-11-03 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-7a0ca222"></a>Installed Shipwright can now find its compliance plugin after a security scan, so the compliance refresh and snapshot commit actually happen. | iterate | bug | 23920/23920 | — | 2026-10-27 |
| <a id="evt-a10cb7a9"></a>Added automated checks for three test-quality promises and honestly downgraded four promises that had no way to verify them automatically. | iterate | change | 12566/12610 | — | 2026-09-12 |
| <a id="evt-636423bf"></a>Marked 25 of FR-01.06 (testing) and FR-01.07 (security scanning) requirements as proven by existing or newly-strengthened tests, and recorded why the other 7 (conjunctive ACs whose second clause has no code seam yet, and one policy-only guarantee) cannot be bound. | iterate | change | 11897/11936 | [3c2dafc](https://github.com/svenroth-ai/shipwright/commit/3c2dafc6) | 2026-09-12 |
| <a id="evt-9a0bf475"></a>Every existing acceptance criterion in this repo's own requirements document now has a permanent id, and about 4.5% of this repo's own tests are now linked to the specific criterion they prove -- up from roughly zero before. | iterate | feature | 18099/18157 | — | 2026-09-07 |
| <a id="evt-bf6245fb"></a>Behaviour-affecting FR-declaring work_completed events must now carry test evidence (tests.total>0) or a stated no_tests_reason, mirroring the change_type/none_reason no-FR discipline; wired into both record_event.py CLI and finalize_iterate.py F5b via one run_fr_gates() call. This run's own event references the 9 reconcilable FRs with real test evidence, closing the reconciliation backlog for them. | iterate | change | 16160/16212 | — | 2026-08-16 |

</details>

<details>
<summary>FR-01.08 Deployment and rollback — 12 events (showing 10 of 12)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-56d701df"></a>Profile-aware preview/test/dev_server; honor deploy_target none | iterate | change | — | — | 2026-10-10 |
| <a id="evt-c23558cf"></a>A new command-line tool now enforces two release rules in code instead of only telling an AI agent to follow them: it refuses to release when tests are failing unless a person confirms, and it automatically restores the previous version when a health check fails and enough time was given for the app to start. | iterate | change | 19376/19446 | — | 2026-09-16 |
| For every requirement in the checklist that a human still has to judge (no automatic check possible), we added a test that fails if the underlying instruction text is ever changed or deleted, so silent drift gets caught -- without building any AI judge or scoring gate, which the campaign explicitly ruled out. | iterate | change | 10987/10987 | — | 2026-09-16 |
| <a id="evt-012eb43e"></a>Deploys now keep a durable record of every rollback and refuse to release when tests or liveness checks failed, until a person explicitly says to proceed anyway; the changelog tool refuses to tag a version that was never actually released. | iterate | change | 19191/19260 | — | 2026-09-15 |
| <a id="evt-025addb1"></a>Added tests that prove 23 of 30 requirement checkpoints for deploy and changelog actually work as described; the other 7 are steps an agent does by hand, not code, so no test can prove them yet. | iterate | change | 18814/18872 | — | 2026-09-12 |
| Behaviour-affecting FR-declaring work_completed events must now carry test evidence (tests.total>0) or a stated no_tests_reason, mirroring the change_type/none_reason no-FR discipline; wired into both record_event.py CLI and finalize_iterate.py F5b via one run_fr_gates() call. This run's own event references the 9 reconcilable FRs with real test evidence, closing the reconciliation backlog for them. | iterate | change | 16160/16212 | — | 2026-08-16 |
| <a id="evt-a345a59f"></a>hosting rollback uses the target ref, polls liveness to the target's deadline, gates on stored-data drift, and halts loudly when the way back fails | iterate | change | — | — | 2026-07-27 |
| <a id="evt-ea7203ec"></a>REQ-3 Phase 2 content round - all 18 requirements walked or minted | iterate | change | — | — | 2026-07-26 |
| <a id="evt-ddb23fe7"></a>compliance reconciliation: D1 spec-FR coverage — multi-FR event covering FR-01.03/04/05/06/07/08/09/12 (post-2026-05-04 watermark gap; no source/test/spec changes) | iterate | change | — | [1ca566a](https://github.com/svenroth-ai/shipwright/commit/1ca566a0f7c73b8166cb526e6acaf4af880191fc) | 2026-05-22 |

</details>

<details>
<summary>FR-01.09 Release notes and changelog — 51 events (showing 10 of 51)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-2328b9fb14854a8c"></a>The next release is no longer blocked by a dated rule or an unreviewable pull request. | iterate | bug | 33184/33292 | — | 2026-12-25 |
| <a id="evt-08319114146c4464"></a>A release on a large repository no longer fails while writing its evidence documents. | iterate | bug | 33170/33276 | — | 2026-12-24 |
| <a id="evt-bb602e4cf2764350"></a>A release can now continue after you approve a much shorter report, and is no longer stopped by its own lock files. | iterate | bug | 34240/34347 | — | 2026-12-24 |
| <a id="evt-64c0b8e112ec4078"></a>A release routes waiting doc notes on an answer instead of folding them into the agent docs | iterate | change | 31989/32084 | — | 2026-12-07 |
| <a id="evt-8f9f72bd04e8413b"></a>A release is now tested on a project whose config files have moved, and the resolver's behaviour for linked folders is pinned by tests. | iterate | change | 7/7 | — | 2026-12-05 |
| <a id="evt-46c9bc28f56241bd"></a>A second autonomous release started on a detached checkout is now refused instead of silently replacing the running one, and the release record says truthfully whether the merge switch came from the call, the pipeline or the default. | iterate | bug | 29197/29304 | — | 2026-12-02 |
| <a id="evt-dba3e1f000524755"></a>The release stops instead of releasing part of the commits when your local main is behind, no longer trips over the compliance audit report, and merges itself only when you start it with --autonomous. | iterate | change | 18406/18468 | — | 2026-12-02 |
| <a id="evt-8eced5623c1a4d92"></a>A changelog note written with --breaking makes the next release a major one and is listed under Breaking Changes; nothing is guessed from the note's wording and older notes read as before. | iterate | feature | 29006/29113 | — | 2026-12-02 |
| <a id="evt-cb72d4cba2814bfd"></a>Starting a release by hand is now refused while an automatic release is still running or waiting for its merge, and says which one; the operator can take over on purpose. | iterate | feature | 28754/29085 | — | 2026-12-02 |
| <a id="evt-29e9fa85996f4483"></a>The release rehearsal now runs the same merge step the real release runs, and the rule that a release merges only the checked version is tested end to end. | iterate | change | 28955/29062 | — | 2026-12-02 |

</details>

<details>
<summary>FR-01.10 Audit-ready compliance evidence — 78 events (showing 10 of 78)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-ea2dd53e940b4a3f"></a>Opt-in # @covers tags in shell scripts, understood by the collector, gates and split tool. | iterate | feature | 34356/34464 | — | 2026-12-25 |
| <a id="evt-0175ccccc72646a8"></a>The test results of an iterate run are now built by a script from the real report files instead of being typed by the agent. | iterate | change | 34089/34196 | — | 2026-12-15 |
| <a id="evt-398dc5ccc5224fcc"></a>Commit and deploy checks, shared test discovery and startup notices now have their own requirement; how they work is unchanged. | iterate | change | 33661/33768 | — | 2026-12-12 |
| <a id="evt-66d0b7a759094a2e"></a>The compliance audit now accepts past changes that name a retired requirement. | iterate | bug | 32884/32980 | — | 2026-12-08 |
| <a id="evt-2d722ce1ec4a4fb0"></a>Shipwright's automatic messages now say what really happens, and some outdated stops and suggestions are gone. | iterate | change | 32990/33086 | — | 2026-12-08 |
| Shell guards and compliance gates cover PowerShell and say why they block | iterate | change | 32887/32983 | — | 2026-12-08 |
| <a id="evt-0d994d0c68cd4112"></a>Documented script calls bring their packages when run inside a target project | iterate | bug | 32439/32535 | — | 2026-12-08 |
| <a id="evt-fa59c28162f9416b"></a>A release can no longer record evidence that says the history was unreadable, and reports now name failed tests and say whether all tests ran. | iterate | change | 32359/32455 | — | 2026-12-07 |
| <a id="evt-18cf19009002455a"></a>The drift reviewer no longer leaves the compliance plugin's modules behind when run inside another process, so tests no longer fail depending on file order. | iterate | bug | 13617/13691 | — | 2026-12-06 |
| <a id="evt-693ba502c1d7425b"></a>A release now carries the audit taken before its commit, so its documents name the release itself; if the audit after the commit finds different open findings the release is tagged anyway and marked unverified with a card. | iterate | change | 19766/19825 | — | 2026-12-06 |

</details>

<details>
<summary>FR-01.11 Ongoing change at the depth it deserves — 201 events (showing 10 of 201)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-2d30ea9132024917"></a>Adopted projects no longer report requirements as having no acceptance criteria. | iterate | bug | 33169/33275 | — | 2026-12-24 |
| <a id="evt-2af2646e52bb4e0b"></a>The visual check of a UI change now works in automated campaign runs, says why it refuses a result, and ships a helper file that type-checks. | iterate | bug | 34203/34310 | — | 2026-12-23 |
| <a id="evt-252bc2d550774a84"></a>A test now checks every command line in the iterate skill text against the script it names, so a session no longer has to learn an input shape from an error. | iterate | feature | 34093/34200 | — | 2026-12-16 |
| <a id="evt-1e45d978bfe343b7"></a>One command now confirms the open product intent elements from any open session and delivers the confirmed mark as its own pull request. | iterate | feature | 33972/34079 | — | 2026-12-15 |
| <a id="evt-1316f43059e14eee"></a>A Git placeholder in a Python docstring no longer makes a change without user interface count as visual; real HTML in Python still does. | iterate | bug | 32883/32989 | — | 2026-12-15 |
| <a id="evt-33478dd2cf4849b2"></a>Shipwright now tells you if an acceptance criterion is missing its required sentence form before the build starts. | iterate | bug | 33914/34021 | — | 2026-12-13 |
| <a id="evt-48fbdffc08084a32"></a>Existing criteria and their test links now have a dedicated catalogue owner. | iterate | change | 33851/33958 | — | 2026-12-12 |
| <a id="evt-349b9721e0174f8c"></a>Local verification of ongoing changes has its own requirement; the promises and their test bindings stay the same. | iterate | change | 33851/33958 | — | 2026-12-12 |
| <a id="evt-0ed169780f524f60"></a>Finished-change delivery and merge now have a separate requirements entry; the nine criteria and test links are unchanged. | iterate | change | 33650/33757 | — | 2026-12-12 |
| <a id="evt-fbb1239d15e34ebb"></a>Count passing browser cases in F11 without changing traceability identities. | iterate | bug | 32786/32892 | — | 2026-12-12 |

</details>

<details>
<summary>FR-01.12 Local project preview — 9 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| Profile-aware preview/test/dev_server; honor deploy_target none | iterate | change | — | — | 2026-10-10 |
| For every requirement in the checklist that a human still has to judge (no automatic check possible), we added a test that fails if the underlying instruction text is ever changed or deleted, so silent drift gets caught -- without building any AI judge or scoring gate, which the campaign explicitly ruled out. | iterate | change | 10987/10987 | — | 2026-09-16 |
| <a id="evt-481698d1"></a>Tagged existing (and 3 new) tests so 16 more requirement checkboxes are provably backed by real tests; the other 14 are recorded as genuinely untestable with a written reason instead of being faked. | iterate | change | 12295/12295 | — | 2026-09-15 |
| Behaviour-affecting FR-declaring work_completed events must now carry test evidence (tests.total>0) or a stated no_tests_reason, mirroring the change_type/none_reason no-FR discipline; wired into both record_event.py CLI and finalize_iterate.py F5b via one run_fr_gates() call. This run's own event references the 9 reconcilable FRs with real test evidence, closing the reconciliation backlog for them. | iterate | change | 16160/16212 | — | 2026-08-16 |
| REQ-3 Phase 2 content round - all 18 requirements walked or minted | iterate | change | — | — | 2026-07-26 |
| compliance reconciliation: D1 spec-FR coverage — multi-FR event covering FR-01.03/04/05/06/07/08/09/12 (post-2026-05-04 watermark gap; no source/test/spec changes) | iterate | change | — | [1ca566a](https://github.com/svenroth-ai/shipwright/commit/1ca566a0f7c73b8166cb526e6acaf4af880191fc) | 2026-05-22 |
| <a id="evt-ca7b7d64"></a>hooks.json quoting (deferred from ADR-020) | iterate | bug | 13/13 | [6ca369d](https://github.com/svenroth-ai/shipwright/commit/6ca369d948c052719cfa5b950deff1c450bac746) | 2026-05-03 |
| <a id="evt-e3d2949e"></a>post-adoption framework cleanup (Sub-1A through 1D) | iterate | change | 225/225 | [3db485b](https://github.com/svenroth-ai/shipwright/commit/3db485b243059b313adaee3c8094f0fc79d383cc) | 2026-05-02 |

</details>

<details>
<summary>FR-01.13 Onboarding an existing codebase — 29 events (showing 10 of 29)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| The boundary coverage report now works when it is run from the installed plugins inside your own project. | iterate | bug | 32492/32588 | — | 2026-12-08 |
| <a id="evt-42bb7ea1b51c4efe"></a>Onboarding an existing project no longer fails on missing packages, and it says so when evidence is incomplete. | iterate | bug | 32333/32429 | — | 2026-12-07 |
| <a id="evt-bb9601646bd948c7"></a>Adopt no longer loses the component inventory and the line counts of a project that lives under a folder named build, dist or .cache. | iterate | bug | 4/4 | — | 2026-12-05 |
| <a id="evt-adc8b15907d3488f"></a>When a codebase is taken over, Shipwright can now also write down what the product seems to be for and what it offers, every line marked as an assumption for a person to confirm later. | iterate | feature | 29967/30062 | — | 2026-12-05 |
| <a id="evt-36a97c25215f41c9"></a>The brownfield analyzer no longer crashes when an excluded folder contains a path that is too long for Windows. | iterate | bug | 799/799 | — | 2026-12-05 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-447c7067"></a>Reviews can now run through an operator-owned gateway end to end, with clearer records of what ran and fewer silent adopt failures. | iterate | change | 22481/22578 | — | 2026-10-09 |
| Tagged existing (and 3 new) tests so 16 more requirement checkboxes are provably backed by real tests; the other 14 are recorded as genuinely untestable with a written reason instead of being faked. | iterate | change | 12295/12295 | — | 2026-09-15 |
| Every existing acceptance criterion in this repo's own requirements document now has a permanent id, and about 4.5% of this repo's own tests are now linked to the specific criterion they prove -- up from roughly zero before. | iterate | feature | 18099/18157 | — | 2026-09-07 |
| Behaviour-affecting FR-declaring work_completed events must now carry test evidence (tests.total>0) or a stated no_tests_reason, mirroring the change_type/none_reason no-FR discipline; wired into both record_event.py CLI and finalize_iterate.py F5b via one run_fr_gates() call. This run's own event references the 9 reconcilable FRs with real test evidence, closing the reconciliation backlog for them. | iterate | change | 16160/16212 | — | 2026-08-16 |

</details>

<details>
<summary>FR-01.14 Triage Inbox — 32 events (showing 10 of 32)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-00a571a52f9849a2"></a>You can now close a backlog card as fixed and name the change that fixed it. If the problem comes back, a new card appears. | iterate | feature | 32352/32448 | — | 2026-12-07 |
| <a id="evt-8dfcaf68f27c4440"></a>The injection scan and the behavior snapshot stop skipping a project that sits under a skip-named folder. | iterate | bug | 2/2 | — | 2026-12-05 |
| <a id="evt-59556abf01444ce2"></a>The sync that files GitHub findings no longer creates duplicate cards when a checkout is behind origin, and tests written as it.skipIf(cond)(title) are now counted. | iterate | change | 25780/25890 | — | 2026-11-13 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-b5d4e3a2"></a>Triage stops reporting a pull request as failing when its only red check runs were cancelled and replaced by a newer run. | iterate | bug | 29/29 | — | 2026-10-18 |
| <a id="evt-9b2b5075"></a>Open high-severity security findings now show up in the Triage one by one, and show up again if they come back. | iterate | bug | 22653/22653 | — | 2026-10-09 |
| <a id="evt-4f2fb9b7"></a>Added an automated check that catches any new code that writes triage items the unsafe way (which could create duplicates) instead of the safe, duplicate-proof way. | iterate | change | 10976/10976 | — | 2026-09-16 |
| <a id="evt-094c4e4a"></a>The triage CLI now tells you whether dismissing/snoozing/amending/promoting an item saved it locally or recorded it on your branch, instead of staying silent about where the decision went. | iterate | bug | 10712/10747 | — | 2026-09-12 |
| <a id="evt-a3ef2960"></a>Marked 28 of the Triage Inbox's 29 requirements as already proven by existing tests, and recorded why the 29th cannot be tested automatically. | iterate | change | 11604/11647 | — | 2026-09-11 |
| <a id="evt-0bbcf4b6"></a>Shows when a card correction has not yet reached the shared branch. | iterate | change | 18/18 | — | 2026-08-09 |

</details>

<details>
<summary>FR-01.15 Cross-repo output contract — 4 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-0bf72871"></a>Added tests proving 24 existing behaviors already work as specified, across four requirement areas; the remaining 7 are documented as having no test seam yet, with the reason recorded. | iterate | change | 12433/12433 | — | 2026-09-15 |
| Behaviour-affecting FR-declaring work_completed events must now carry test evidence (tests.total>0) or a stated no_tests_reason, mirroring the change_type/none_reason no-FR discipline; wired into both record_event.py CLI and finalize_iterate.py F5b via one run_fr_gates() call. This run's own event references the 9 reconcilable FRs with real test evidence, closing the reconciliation backlog for them. | iterate | change | 16160/16212 | — | 2026-08-16 |
| REQ-3 Phase 2 content round - all 18 requirements walked or minted | iterate | change | — | — | 2026-07-26 |
| <a id="evt-6a61ac10"></a>reconcile compliance D1/D3 (FR-01.15 mint coverage) + H2 bloat ratchet | iterate | change | 6452/6452 | — | 2026-07-21 |

</details>

<details>
<summary>FR-01.16 Guided requirement elicitation — 12 events (showing 10 of 12)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-50a3e4713ecb4985"></a>The product intent file and the scenario-to-requirement links can now be read, and a new advisory compliance check reports where they disagree with the requirement table. It never fails a run. | iterate | change | 18856/18921 | — | 2026-11-29 |
| <a id="evt-35d4773e78004a11"></a>The requirements table may now carry a Capability column; every tool that reads the table works with and without it, and no value is filled in yet. | iterate | change | 23247/23343 | — | 2026-11-28 |
| <a id="evt-904cf534f0234277"></a>Adds the shared words and file format for a short, human-owned product intent, and states that a requirement is one function while a capability groups requirements. | iterate | change | 15648/15709 | — | 2026-11-28 |
| <a id="evt-a4f43bf9"></a>A project can no longer get past the requirements check without a recorded interview (or a signed-off brief) and a trace for each requirement, and an unreadable brief file is refused instead of silently replaced by the interview. | iterate | change | 24884/24990 | — | 2026-10-29 |
| For every requirement in the checklist that a human still has to judge (no automatic check possible), we added a test that fails if the underlying instruction text is ever changed or deleted, so silent drift gets caught -- without building any AI judge or scoring gate, which the campaign explicitly ruled out. | iterate | change | 10987/10987 | — | 2026-09-16 |
| Added tests that prove 21 of 25 requirement checkpoints for the project-requirements skill and the shared guided-elicitation method actually work as described; the other 4 are either an agent's own live judgement call with no coded gate, or already proven by pre-existing tests that live outside this unit's two declared test roots. | iterate | change | 10759/10793 | — | 2026-09-12 |
| Added automatic checks that block /shipwright-project from finishing if requirements skip a stated basis, contain implementation detail, are grouped emptily, or are missing starting guidance; cited already-shipped elicitation checks for the other three lines. | iterate | change | 10637/10669 | — | 2026-09-11 |
| <a id="evt-d3ed36c9"></a>Three of the requirement-gathering rulebook's newest rules (the fixed run order, the glossary-check trigger, and the two-scenario minimum) now have their own tests, so deleting or softening any of them will make a test fail instead of going unnoticed. | iterate | feature | 18860/18918 | — | 2026-09-10 |
| <a id="evt-df7899b9"></a>The list of docs that must mention how to gather requirements is no longer hand-maintained -- the test suite now finds them itself by scanning for a shared marker phrase. | iterate | feature | 18856/18914 | — | 2026-09-10 |
| <a id="evt-2c233d6a"></a>When /shipwright-project runs an interview, it now actually saves a checkable record proving each requirement was fully questioned, and refuses to finish the project phase if a requirement's record is missing or incomplete -- instead of only promising this in a prompt. | iterate | feature | 10840/10872 | — | 2026-09-10 |

</details>

<details>
<summary>FR-01.17 Independent re-check on the code host — 17 events (showing 10 of 17)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| The next release is no longer blocked by a dated rule or an unreviewable pull request. | iterate | bug | 33184/33292 | — | 2026-12-25 |
| <a id="evt-a7059a8765104ffd"></a>An authorized iterate push no longer waits for a local PR review. GitHub still requires its review for merge. | iterate | bug | 32605/32704 | — | 2026-12-11 |
| <a id="evt-312dadea1e9b4887"></a>This repository now refuses badly formed commit messages and committed secret files. | iterate | feature | 32843/32939 | — | 2026-12-08 |
| <a id="evt-0a296a5528d0431f"></a>Commit hook and CI size check refuse files newly over their limit without a baseline entry | iterate | change | 32754/32850 | — | 2026-12-08 |
| <a id="evt-25eed20bc21a403a"></a>The local test gate picks its test groups before it reserves processors and reserves only what they need; it always runs the groups holding tests of the change's own acceptance criteria and says which groups it skipped when a coverage check fails; its own switches no longer leak into tests; two flaky Windows tests wait on events; the CI report merge refuses unsafe XML. | iterate | change | 28653/28768 | — | 2026-11-30 |
| <a id="evt-9f1b87340c9e4030"></a>The shared tests finish faster, and the Windows test check now runs in parallel pieces instead of one 33-minute job. | iterate | change | 28580/28695 | — | 2026-11-30 |
| <a id="evt-4a9fbacc5589422e"></a>Fix the ten known-broken CI tests and retire the known_broken list, its report-only job and its list gate (lane ratchet kept) | iterate | change | 28550/28665 | — | 2026-11-30 |
| <a id="evt-e7044d6c2c8d4aa2"></a>Every pull request now runs all tests, including the slow ones, in several jobs side by side, so checks finish in about half the time. | iterate | change | 28517/28631 | — | 2026-11-29 |
| <a id="evt-11288c50e9d7438f"></a>On Windows the local PR-review diff and the required-checks drift detector no longer garble non-ASCII text or turn a lone carriage return into a line break. | iterate | bug | 15665/15728 | — | 2026-11-12 |
| <a id="evt-f79e099a"></a>Read repo-declared advisory check names from run config and feed them to the required-checks drift comparison | iterate | change | 12156/12161 | — | 2026-09-29 |

</details>

<details>
<summary>FR-01.18 /shipwright-grade — 28 events (showing 10 of 28)</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-8d547bff62284c1a"></a>The compliance reader's git log now runs through the grader's hardened, capped and time-limited git runner, the JSON output strips control characters like the other forms, and the safety reference and skill text say so; the grade requirement names it and tests run each statement against the code. | iterate | bug | 33223/33319 | — | 2026-12-09 |
| <a id="evt-b2a6b32b58a34636"></a>shipwright-grade finding F-16: a consent matrix test records every outgoing call for each consent case (dfp-grade Wf-F-16) | iterate | change | 26087/26162 | — | 2026-12-09 |
| <a id="evt-20d03a3fea1b4180"></a>An input shaped name/name that is no folder where the command runs now stops with an error and fetches nothing; only full web addresses are cloned, the texts and help say so, and tests record every outgoing call. | iterate | change | 33176/33272 | — | 2026-12-09 |
| <a id="evt-2570015a72b34a70"></a>The skill text, its safety reference, the command help and the code headers now say what the grader does (remote targets, the one git call outside the hardened runner, the first consent, where the records may be kept, when a grade is an estimate); the grade requirement names it and a test runs each statement against the code. | iterate | change | 33148/33244 | — | 2026-12-09 |
| <a id="evt-b089ba1ec6544fe3"></a>The grade skill no longer lets a session ask two optional questions, because the grading command has no input that takes an answer; the grade requirement says a session asks none and a test holds it. | iterate | change | 32941/33037 | — | 2026-12-09 |
| <a id="evt-b592c1dee43845eb"></a>The skill text says that the grading script runs in the folder the session is in, so a dot is the project to grade, and what a relative path means there; a test holds it. | iterate | change | 32920/33016 | — | 2026-12-09 |
| <a id="evt-161cb75c332342d4"></a>The text that tells users what the grade report is keeps its section on the outside reader, and a test holds it there. | iterate | change | 32916/33012 | — | 2026-12-09 |
| <a id="evt-ab29f40eedd94ed8"></a>A project with an old and a newer event log is graded from the same records in a folder and in a clone. | iterate | bug | 564/567 | — | 2026-12-09 |
| <a id="evt-0b50b874ddc44917"></a>Only what the commit holds is graded now, and both ways of grading read the same history. | iterate | bug | 33098/33194 | — | 2026-12-09 |
| <a id="evt-0df3cf9676544878"></a>A grade that used GitHub data now says that another run can come out differently. | iterate | change | 33075/33171 | — | 2026-12-09 |

</details>

<details>
<summary>FR-01.19 Recovery of a broken shared branch — 4 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-f637e6df95de4879"></a>The grade's promises about its own limits are now filed under the grade and tested. | iterate | change | 32872/32968 | — | 2026-12-09 |
| Added tests proving 24 existing behaviors already work as specified, across four requirement areas; the remaining 7 are documented as having no test seam yet, with the reason recorded. | iterate | change | 12433/12433 | — | 2026-09-15 |
| <a id="evt-b186118f"></a>The main-repair safety gate no longer blanket-blocks every repair that touches a .test.ts/.spec.ts file; it now analyzes JS/TS tests the same way it already analyzed Python tests. | iterate | bug | 17363/17422 | — | 2026-09-07 |
| <a id="evt-057de78a"></a>main repairs itself — attribution, diagnosis package, repair procedure | iterate | change | 1488/1488 | — | 2026-07-28 |

</details>

<details>
<summary>FR-01.20 Context-Cost Meter — 3 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| Shipwright's automatic messages now say what really happens, and some outdated stops and suggestions are gone. | iterate | change | 32990/33086 | — | 2026-12-08 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| Added tests proving 24 existing behaviors already work as specified, across four requirement areas; the remaining 7 are documented as having no test seam yet, with the reason recorded. | iterate | change | 12433/12433 | — | 2026-09-15 |

</details>

<details>
<summary>FR-01.21 Codex Plugin Distribution — 3 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-655dbfdce3e546a2"></a>In the Codex bundle a skill's own command line now points at the command inside the bundle, so the grade skill can run as written. | iterate | bug | 33227/33323 | — | 2026-12-09 |
| Requirements now state what the product promises without naming today's tools, and thirteen requirement titles name a capability instead of a command. | iterate | change | 463/463 | — | 2026-10-31 |
| <a id="evt-6793fcb6"></a>When Codex starts an iterate, its very first action is now nudged to run the required setup step before anything else, and every existing hook across the whole toolkit was catalogued for how safe it is to run automatically. | iterate | feature | 20098/20175 | — | 2026-09-23 |

</details>

<details>
<summary>FR-01.22 Operator reminders — 1 event</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-88cd0d3182234b44"></a>One call now lists every reminder and every parked triage entry that is due, with secrets masked, for the WebUI to show and mail. | iterate | feature | 15207/15266 | — | 2026-11-21 |

</details>

<details>
<summary>FR-01.23 Install with a built-in setup check — 1 event</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| Two more key scenarios (describe a product and get a running app, install on a fresh machine) now have tests, and Shipwright own release stops when a key scenario is red or the suite is slower than 30 minutes. | iterate | feature | 19538/19606 | — | 2026-12-06 |

</details>

<details>
<summary>FR-01.24 Update the marketplace install — 1 event</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-8165bb3e1e0e4e3d"></a>Session-start self-heal refreshes stale plugin mirrors, links and shared/ by release | iterate | bug | 20720/20801 | — | 2026-12-30 |

</details>

<details>
<summary>FR-01.28 Run unattended campaigns — 2 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-41253d47528d4e2b"></a>A campaign runner can now renew its own test-result record after a fix round, may not alter the checks that gate it, and a unit whose lease was revoked is handed to a new attempt instead of continuing. | iterate | change | 34145/34252 | — | 2026-12-16 |
| <a id="evt-a7c1a011eaf34ceb"></a>A review that was rejected can now be followed by a fixed and re-reviewed round without a manual override, and every earlier rejection stays on record. | iterate | bug | 34049/34156 | — | 2026-12-15 |

</details>

<details>
<summary>FR-01.29 Independent review of ongoing changes — 5 events</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-845180ef89da4c0e"></a>Confirm an escalated unit's size or record a hand merge; both reopen the loop (#1345 items 3-5). | iterate | bug | 34333/34441 | — | 2026-12-25 |
| <a id="evt-63df0de27fda42d6"></a>Campaign units get reviewed again and can recover from a stuck reviewer reply. | iterate | bug | 34305/34413 | — | 2026-12-25 |
| <a id="evt-8d07744762f14503"></a>The reviews that use Opus now run on the newer Opus 5.6 model instead of 5.5. | iterate | change | 34182/34289 | — | 2026-12-22 |
| <a id="evt-fc562aca8bc645f8"></a>Fix review salvage for handback-only reviewers and keep a per-run iterate pointer | iterate | bug | 33115/33221 | — | 2026-12-18 |
| A review that was rejected can now be followed by a fixed and re-reviewed round without a manual override, and every earlier rejection stays on record. | iterate | bug | 34049/34156 | — | 2026-12-15 |

</details>

<details>
<summary>FR-01.32 Curate decision records and agent guidance — 1 event</summary>

| Event | Source | Type | Tests | Commit | Date |
|-------|--------|------|-------|--------|------|
| <a id="evt-37fcfab199b147e4"></a>Routing records write run_id so secret scans pass | iterate | bug | 120/120 | — | 2026-12-30 |

</details>

