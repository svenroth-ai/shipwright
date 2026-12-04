# Commit Change Log

Generated: 2026-12-04T14:36:26.596535+00:00
Source-State: run=iterate-2026-12-04-r3-flip4-final base=8f2b4576f9e1 release=v0.38.0
Consistency-audit: last run 2026-07-28 (129 days earlier) — FAIL
Total commits: 1947

## Commit Distribution

```mermaid
pie title Commit Types
    "fix" : 641
    "feat" : 580
    "chore" : 299
    "docs" : 207
    "refactor" : 113
    "test" : 69
    "ci" : 22
    "other" : 12
    "perf" : 3
    "build" : 1
```

## Changes by Type

### Fixes (fix) — 641 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-12-02 | paths | the pre-commit bloat check reads the staged baseline; two copies are a fix text (R1e-3) (#1170) | f2729037d904 |
| 2026-12-02 | paths | close the LayoutError gaps before R3 (R1e-2c) (#1168) | ee2318ead082 |
| 2026-12-02 | changelog | detached checkout cannot own a release state; autonomy_source says default (D181) (#1167) | b8624ee45ff1 |
| 2026-12-02 | deps | bump lighthouse and ws in the perf runner to close ws/zod advisories (#1166) | 6f636d4648c6 |
| 2026-12-02 | paths | each module answers LayoutError by its role (R1e-2) (#1164) | 119b19ae99b7 |
| 2026-11-30 | ci | run the ten known-broken tests in their normal CI jobs and retire the list (#1146) | 6b06de6d522a |
| 2026-11-28 | compliance | one source for the last audit run date (R4) (#1131) | e3e1540a05d1 |
| 2026-11-28 | compliance | dashboard and SBOM share one unresolved-license count (R3) (#1125) | 7022e510cef6 |
| 2026-11-28 | compliance | control-grade ratchet delta wording follows the sign (R2) (#1126) | fa20cc834360 |
| 2026-11-28 | compliance | count AI-assisted commits by co-author trailer (R1) (#1127) | 91c3490b5b0a |
| 2026-11-27 | changelog | tag-only pushes after a merge, Step 6 commits what the release wrote and stops on unrelated changes (stop 3) (#1112) | c2ff04d57e0e |
| 2026-11-26 | changelog | hand-written entries, SemVer boundary, PR body from a file, clean index after a refused refresh (P8b) (#1110) | f73a33d8a38a |
| 2026-11-25 | changelog | preview writes nothing, push before PR, default branch from the remote (P8a) (#1109) | 7dd3791d5756 |
| 2026-11-25 | security | refuse DTD-bearing JUnit reports in junit_promises (#1108) | f85c444a9c62 |
| 2026-11-23 | iterate | campaign finalize writes the board status to the main tree (#1098) | db7bfd8e3604 |
| 2026-11-20 | security | critical gate fails closed on the prompt-injection report (#1086) | ae34275c5e5c |
| 2026-11-16 | build | the profile's architecture-rule ESLint blocks are checked after the app is created and can be restored (#1071) | 4b0655039f65 |
| 2026-11-16 | iterate | a campaign unit's declared complexity is a floor for sizing (#1070) | be8ee16bfef5 |
| 2026-11-15 | compliance | trim CLAUDE.md under the 200-line cap and baseline 29 oversize files (F6, H1) (#1061) | 4ea418276d1e |
| 2026-11-13 | gates | origin-aware finding dedup and curried test declarations (#1053) | edd75e1ff0cb |
| 2026-11-12 | compliance | leadwright follow-ups - G2 stoplist match, G4 card ids, honest tags, lexer one-line describe (#1051) | 5f38ef07e992 |
| 2026-11-12 | windows | pr_review_local and check_required_checks decode git/gh output as UTF-8; verifier text names the unrecoverable case (U4) (#1050) | 69fd477ff4e0 |
| 2026-11-12 | compliance | audit G2 judges each part of a comma-joined scope; no automatic skip promised (U3) (#1049) | 38c2618f29f9 |
| 2026-11-12 | tests | the three-way convergence test's child-process bridges speak UTF-8 explicitly (#1047) | 0268eced56b3 |
| 2026-11-12 | tools | the finalization verifier and release-notes tools carry their own packages (#1046) | 22dcf93b2285 |
| 2026-11-12 | compliance | lexer-based suite brace depth, unbound covers warning, untagged-modified text (U1) (#1043) | b74ab085f739 |
| 2026-11-11 | tests | give the fold tests' git hooks the executable bit so Linux CI runs them (#1044) | 073c72cdb5af |
| 2026-11-11 | events | one drop-file name rule, order across a rotation, no append to a torn file (#1039) | 7321174ac524 |
| 2026-11-09 | iterate | the AC record's order check reads branches with several commits correctly (#1029) | 62a36252b30c |
| 2026-11-08 | iterate | pass the AC claims to the spec-reviewer on the campaign and Codex review paths (ac-at-start Q2 follow-up) (#1023) | 6f0ca949414c |
| 2026-11-07 | events | harden the per-run event file writer before the flip (#1018) | 6654dde12e1d |
| 2026-11-07 | build,plan,test | four rules from e2e run 27 (local server tests, brief wording, brief element vs screenshot, test findings) (#1019) | aa52190beb46 |
| 2026-11-07 | events | harden the drop-files layout before the flip (#1013) | 544363ffe249 |
| 2026-11-06 | tests | loosen the no-wait bound of a Windows-flaky claim test (#1006) | 72781dca69cb |
| 2026-11-04 | iterate | bare-python guard denies python - fed by an empty heredoc (#993) | 1b79e7d35fb9 |
| 2026-11-03 | e2e | correct the baseline fixture checks after run 20, add npm run recheck (#987) | c152ccc1bbc7 |
| 2026-11-03 | phase-quality | W3 skips a session id instead of failing it as a missing iterate run (#988) | 6aec85a52cc9 |
| 2026-11-03 | security | OSS scan ignores only its reports folder, not all of .shipwright/ (#986) | 0d47c2659a6e |
| 2026-11-02 | gitattributes | say that merge=union only applies to local merges (#982) | e28d27e31b5a |
| 2026-11-02 | compliance | say when the test collector finds no test folder (#980) | 6a41c2c8d211 |
| 2026-11-02 | compliance | Playwright evidence honours config.rootDir (#979) | ff07b1150795 |
| 2026-11-02 | run | plan completion no longer asks a false 'No sections found' when the build config is unseeded (#977) | 239398468fee |
| 2026-11-02 | e2e | read the modal's launch command inside a route so it survives the navigation (#975) | 6be9a50e1b93 |
| 2026-11-02 | e2e | the harness no longer reloads the task page after the modal launched the task (#974) | c4a475771949 |
| 2026-11-01 | e2e-webui | harness fixes from run 14 (S02 visible-row click, S05 scope, fixture from env file, launch retry) (#967) | d8ac458c55c9 |
| 2026-10-31 | plan | bump transitive pyasn1 0.6.4 to 0.6.5 (Trivy CVE-2026-119194..119197) (#958) | 2fe4c9828a65 |
| 2026-10-29 | e2e | run-12 learnings - harness checks, Plan initial state, build repair wording, bare python - guard (#954) | 0d7c523a3c98 |
| 2026-10-29 | project | grill-trace gate requires an interview or signed-off equivalent for every entry channel (#953) | dd4e9a09c664 |
| 2026-10-29 | security | harden junit_failures XML parse in BL0b probes (#952) | b02625884063 |
| 2026-10-29 | design | harden the boundary baseline (E1 follow-ups) (#950) | 4c0d1b889cfa |
| 2026-10-29 | test | screenshot check captures a CSP-restricted board and compares page states (E5) (#947) | 05b100b65346 |
| 2026-10-28 | iterate | deliver_pr imports without PyYAML; carry skipped count into the event tests block (#942) | c802b6512eb5 |
| 2026-10-28 | design | boundary gate judges this session's changes, not earlier-phase uncommitted output (E1) (#941) | 2a2c6e6cee9b |
| 2026-10-28 | changelog | propose the version from suggest_version_bump, per FR-01.09 AC04 (#937) | 79878eaef38e |
| 2026-10-27 | changelog | never push main untagged when recording the release event, and test the command blocks (#935) | 14d194cc0222 |
| 2026-10-27 | security,run,grade | find sibling plugins in the plugin cache, not only the repo layout (#934) | 065d2c607842 |
| 2026-10-27 | quality,audit | Q2 counts archived splits; F4 bounds an ADR at the next heading (#933) | 39bce37b9138 |
| 2026-10-26 | run | a stack profile named in the wizard brief is validated and taken over (B2b) (#923) | 7fc60e2a32f2 |
| 2026-10-25 | test | Windows-safe npx spawn, Browser Verify URL and chat-first host spelling (B4b) (#921) | 054d9992de7c |
| 2026-10-25 | run | gate hardening leftovers (archived-split build gate, typed override refusal, cap marker) (#917) | 3e18563ee20f |
| 2026-10-25 | layer-promotion | skip the advisory adopted spec before escalating on ambiguous evidence (#915) | eaaea4119ffe |
| 2026-10-25 | run | complete a blocked run once its last open task is skipped (#913) | 5b6686ae50f7 |
| 2026-10-25 | compliance | fold nested-bracket JUnit parameter ids to the function id (#914) | 85c1eb1cafc3 |
| 2026-10-25 | project | write the project config to the project root, not into .shipwright (#910) | 98ce96c97c24 |
| 2026-10-25 | iterate | stop-guard counts a SendMessage-resumed agent as pending work (#912) | 6625147ee9e4 |
| 2026-10-25 | run | bind state before the retry loop in phase_gate.retry_state (#911) | 080c7c1c85c3 |
| 2026-10-24 | run | phase validators use the split authority and surface degraded canon checks (campaign A3) (#904) | f8dcdfe961d7 |
| 2026-10-24 | iterate | arm the worktree gate for adopted projects (#892) | 35dd16d88b75 |
| 2026-10-23 | deps | bump certifi to 2026.10.23 (GHSA-6q48-6c7w-9gw2) (#893) | 1611202d63fd |
| 2026-10-18 | triage | ignore cancelled check runs superseded by a later run (#891) | cd42e187b044 |
| 2026-10-18 | changelog | ship the release phase_completed event in the release PR (#890) | 837dfda6337b |
| 2026-10-10 | promotion | layer promotion skips the advisory adopted spec (#886) | 27a9e00fef3c |
| 2026-10-10 | phases | honor the project's profile and deploy_target none (#883) | 14d5cee59d54 |
| 2026-10-10 | iterate | stop guard stays silent while a reviewer or background task runs (#882) | d3c2ec8641bb |
| 2026-10-10 | triage | raise one card per critical/high security finding and re-raise returning ones (#879) | 3d082d111122 |
| 2026-10-10 | iterate | stop guard releases a run whose PR is already merged (#878) | a1dd883cdff4 |
| 2026-10-10 | security | clear the 5 open High findings (urllib3 2.8.0, hardened JUnit parse) (#877) | 5accb5d8215b |
| 2026-10-09 | review | close the U0/U3/U4/U10 review-record follow-ups (#874) | 6ae44444f5b2 |
| 2026-10-09 | iterate | recorder warns on unread reviewer replies; F0.5 surface check counts pytest cases (#870) | bea31d3749a7 |
| 2026-10-09 | iterate | reports-older-than-code guard skips gitignored scratch trees (#865) | e5436a5913bf |
| 2026-10-09 | iterate | campaign runner passes the lease token and spawns its own internal reviews (#860) | 4dd27c8b5fc9 |
| 2026-10-09 | compliance | collector and gate share one TS lexer; trees scanned without git archive (#863) | d55b3986e0b1 |
| 2026-10-09 | build | dangerous-command guard only blocks a real force flag aimed at main/master (#859) | cb27a0e6ee18 |
| 2026-10-09 | compliance | commit hooks read more shell shapes; one override per hook run, restore-proof (#862) | 1ce340f1ff71 |
| 2026-10-09 | compliance | test-tag gate sees data-driven tests, lexes regex and JSX, counts decorator edits (#861) | d0505137c11b |
| 2026-10-08 | compliance | a logged override lets the coverage or security block through once; the gate measures the commit's repo (#847) | e45426f79eb2 |
| 2026-10-08 | compliance | commit-time coverage hook measures requirement coverage, not build sections (#839) | b7e09d354465 |
| 2026-10-01 | test | pin a short pytest --basetemp per F0 unit (#828) | 98461479815e |
| 2026-10-01 | review | enforce external-review driver=codex under Codextender (#826) | 403493b9bc34 |
| 2026-09-29 | compliance | repo-declared advisory checks silence required-checks drift (#824) | 2a1eb244fc09 |
| 2026-09-29 | compliance | conditional PR jobs are possible checks, not phantoms (#823) | db47e3d16524 |
| 2026-09-29 | review | opus claude_cli leg drops review under subscription login (#819) | a1ae4ff35f6f |
| 2026-09-29 | review | driver-aware {glm,opus} roster in shared llm_review for Codex-driven adopt reviews (#820) | b563826e40b7 |
| 2026-09-29 | compliance | make audit D5 advisory so FR-01.10/AC06 holds (#818) | aef386f2b48b |
| 2026-09-29 | test | make the fan-out join barrier test independent of wall-clock timing (#817) | b9469ef08ee9 |
| 2026-09-28 | hooks | SessionStart phase-quality banner reports only the newest run per phase (#815) | a23ed3aabdc3 |
| 2026-09-28 | main | use malformed TOML for the uv-project-isolation negative control (#814) | 4bfad84b703e |
| 2026-09-28 | hooks | pin every hooks.json uv run invocation with --no-project (#810) | a6bb2537457f |
| 2026-09-28 | compliance | trim CLAUDE.md under 200-line cap, sync bloat baseline (F6, H1) (#806) | f3dc44fd90fa |
| 2026-09-28 | hooks | walk up to the git root when resolving project_root (#807) | 8f6859351021 |
| 2026-09-25 | shared | exclude node_modules from the Codex plugin bundle copy (#800) | 88351a4ac3d7 |
| 2026-09-25 | scripts | make marketplace cache sync an atomic directory swap (#796) | 3e7e95fccc62 |
| 2026-09-24 | events | correct R5a's mis-stamped campaign field in the events log (#797) | 6bbc4f747610 |
| 2026-09-23 | tests | split two test files that crossed the 300-line bloat gate (#793) | 2ecf06f1df79 |
| 2026-09-23 | iterate | unit-scoped review-attribution pin for campaign 3f-bis/3g (campaign-dag-scheduler R3) (#787) | b844a0ad8de7 |
| 2026-09-22 | iterate | correct wrong campaign slug in R1/R2 work_completed events (#785) | 7dad240e2bd2 |
| 2026-09-20 | security | suppress CodeQL non-literal-import false positive in fr_table_reader (#777) | 25504bef7578 |
| 2026-09-20 | test | require per-journey E2E coverage (#775) | 374522776110 |
| 2026-09-19 | security | clear 4 prompt-scan false positives from CI run 35192496967 (#774) | 53d577996f5f |
| 2026-09-19 | deps | bump anyio to 4.15.1 across uv.lock files (#773) | 02df53f3530b |
| 2026-09-16 | compliance | restrict AC-evidence ledger status counting to table rows (#767) | 8daa50b22c2f |
| 2026-09-16 | shared | corroborated-trunk-ancestry check for check_binding_completeness rollout grace (#765) | d1915724ca13 |
| 2026-09-16 | shipwright-adopt | filter mined acceptance criteria through FR-01.02's hygiene gate (#766) | 4c7142fbffe5 |
| 2026-09-16 | security | stop normalizing whitespace in is_generated_path (#764) | 355ba97ea8ef |
| 2026-09-16 | triage | report mark_status's write-target route (outbox vs tracked) (#754) | 5b241e50a348 |
| 2026-09-16 | shared | session-scope phase_completed dedup to unblock cross-session detection (#761) | b749be455f1b |
| 2026-09-13 | shipwright-project | rollout-transition grace for FR-01.02 gates #5/#10 (#755) | 39ae269c0372 |
| 2026-09-12 | iterate | sweep retention's evidence-file sibling, not just the entry (#752) | de46f3c71cfe |
| 2026-09-12 | security | anchor or remove is_safe_to_skip_review's _GENERATED_PREFIXES skip-safety per prefix (#746) | e27a63a0c0f5 |
| 2026-09-12 | iterate | address 5 non-blocking review follow-ups on the glossary CLI (#722) | 48584514c96e |
| 2026-09-12 | security | canonical review-evidence basenames per artifact kind (#742) | 8a96649b2b70 |
| 2026-09-12 | security | name keystone-carrying layer-coverage helpers in SENSITIVE_PATH_RE (#739) | c20db8c2b384 |
| 2026-09-12 | iterate | agent-doc-budget entry_anchor() incidental bold false-match (#740) | 5b72c3e603fe |
| 2026-09-12 | security | close PR-review evidence filter gap for reply/external transcripts (#727) | e9fa734bba0b |
| 2026-09-11 | main | split campaign-mode.md's Step 3.4 section under the 400-LOC reference budget (#733) | db85167271b3 |
| 2026-09-11 | iterate | mechanically gate CI supply-chain ack authorship (#732) | 0b13b7ef7f00 |
| 2026-09-11 | triage | local status always outranks a foreign status in read_all_items (#724) | 8492d65b5946 |
| 2026-09-11 | compliance | widen P3.7 feeder (a) AC ratchet gate to run on push (#723) | 7c53a46b20ec |
| 2026-09-11 | compliance | one-time rollout transition rule for check_binding_completeness (#721) | c6bf0805c7dc |
| 2026-09-11 | security | post success, not fail-closed, on all-generated PR-review gate (#712) | 58393a4e768c |
| 2026-09-10 | iterate | warn on individually-unread spec paths in keystone AC gate (#713) | 67c6436b1d81 |
| 2026-09-10 | security | close keystone gate verifier sensitive-path parity gap (#715) | c9db09c192a9 |
| 2026-09-10 | project | address external review findings on grill-trace gate (P4.2) (#705) | 4a37d59474dc |
| 2026-09-10 | adopt | backfill phase_tasks[] into already-adopted configs (P4.04 s2b) (#701) | 05b79bb3ddc9 |
| 2026-09-09 | main | update PR-review canary literal for the new backtick-wrapped render shape (#698) | 40d1e8ce30ff |
| 2026-09-09 | security | normalize object-shaped PR-review findings before rendering (#690) (#694) | 657f1ea69171 |
| 2026-09-09 | compliance | H2 must not suggest tightening below what trunk already has (#692) | a188983f3378 |
| 2026-09-07 | hooks | isolate bloat-gate markers per (session, agent) (#688) | 680f46f0b9cb |
| 2026-09-07 | safety-gate | analyze JS/TS test files in the main-repair safety gate (#685) | fb0abde2b3dc |
| 2026-09-07 | triage | fold sibling-worktree decisions into main's own read (#684) | 9c71110a46c8 |
| 2026-09-06 | compliance | reconcile D1/D3 for FR-01.18 (/shipwright-grade) (#682) | 7e106939fbf8 |
| 2026-09-06 | hygiene | sync bloat baseline, trim CLAUDE.md, recover FR-01.19 evidence (#681) | eccfc8538ef7 |
| 2026-09-06 | deps | bump vulnerable lighthouse in shipwright-test perf runner (#680) | d178992794c7 |
| 2026-09-05 | main | tighten, don't reject, host-lease paths a caller creates (#678) | 9f7b1c168f92 |
| 2026-09-05 | review | resolve bash/Python /tmp path divergence in the review-scratch handoff (#676) | 66c671d538f1 |
| 2026-09-05 | external-review | stop sending codex-exec-only flags to `codex login status` (#677) | 9b4fb791210d |
| 2026-09-04 | pr-review | swap PR-review gate default model from GLM 5.3 to GPT-5.6 Luna (#675) | fb2528e0a2d0 |
| 2026-09-03 | pr-review | log every decision to CI stderr, not just unknown ones (#674) | 8b4246bd7c56 |
| 2026-09-02 | review | swap DeepSeek for GLM 5.3 as the plan/code-review cascade's second external reviewer (#671) | 753aa2191596 |
| 2026-09-02 | external-review | retry degraded reply budgeted by max_retries, report partial degradation loudly (#670) | 218dfb4687d0 |
| 2026-09-01 | pr-review | swap PR-review gate default model from DeepSeek to GLM 5.3 (#669) | 8a15587787a4 |
| 2026-09-01 | changelog | dogfood release-manifest sync + add marketplace_json format (#668) | 43e8969b252b |
| 2026-08-31 | compliance | surface update_compliance.py's generator-error diagnostic (#665) | a6a6b58fa2a9 |
| 2026-08-29 | compliance | launch update_compliance.py via the compliance plugin's own uv environment (#664) | 073916063a28 |
| 2026-08-28 | changelog | decode subprocess stdout as UTF-8 with replacement in release-notes tooling (#662) | 3b337b2a6a60 |
| 2026-08-27 | compliance | title_cell() tries genuine title columns before Name fallback (#659) | c23172a640c5 |
| 2026-08-27 | compliance | text_from_named_col replaces value-equality in FR-table description exemption (#656) | 2e77f1c76c7f |
| 2026-08-27 | iterate | campaign worktree session lock release + full-path identity compare (#658) | 860f19990a7e |
| 2026-08-26 | discovery | converge require/sort behavior at the 15 planning-discovery call sites (#655) | 9e98a45d514b |
| 2026-08-26 | discovery | extract review_runner walk into a tracked target; recursive guard/require now raise (#652) | 44136e09da9f |
| 2026-08-26 | iterate | isolate campaign sub-iterate-runner in its own worktree (#653) | a9e3a3b74302 |
| 2026-08-26 | iterate | mint campaign sub-iterate run_ids pre-lowercased, fail fast at Step 3.4 (#651) | 4f1cda2c715a |
| 2026-08-25 | compliance | stage JUnit reports from every pytest test-root, not just one (#649) | 39a82af81392 |
| 2026-08-25 | spec | converge FR-criteria readers on the shipped heading+bullet shape (#648) | 53458aa836e3 |
| 2026-08-23 | iterate | treat a null commit/sibling field as missing in update_build_dashboard.py (#647) | 22f522115358 |
| 2026-08-23 | design | preserve Non-UI FRs section across manifest regeneration (#646) | 8ccd2410a488 |
| 2026-08-21 | compliance | correct B5 phaseTaskId field mismatch and C1 column-brittle Screens parser (#645) | d337483399b8 |
| 2026-08-18 | iterate | thread uv's --project into every external_review.py call site (#644) | 839b70d7cac2 |
| 2026-08-17 | profiles | raise vite-hono's hono floor to the CVE fix line (#643) | cec3b3b7971f |
| 2026-08-16 | gitignore-canon | retract SUPERSEDED rules found before the managed block (#641) | 33460060d53c |
| 2026-08-16 | iterate | document retention cap as approximately 50 under parallel merges (#640) | b7082c4c2b50 |
| 2026-08-14 | adopt | seed canonical ADR folder; fail closed on hollow retroactive ADR (#639) | a6630d7cc740 |
| 2026-08-14 | project | retire QR-/C- id spaces from spec-generation reference (#637) | 869ac1df47c0 |
| 2026-08-14 | adopt | fold quality requirements into FR-table rows, not prose (#638) | cbb7dd5e581d |
| 2026-08-14 | scripts | port 4 fail-open defects in install-hooks.ps1 from leadwright (#636) | b8299e40f448 |
| 2026-08-13 | triage | self-cap detail at 4 unbounded triage-producer call sites (#635) | 8458b565fc16 |
| 2026-08-12 | iterate | capture scope and implementation timing marks deterministically (#632) | 65f9827ed799 |
| 2026-08-10 | compliance | verify test evidence by phase source (#630) | 0c2c0079365f |
| 2026-08-10 | iterate | verify F11 tree before push (#629) | a06a7227952a |
| 2026-08-10 | security | harden PR review verdict (#627) | ffd4060b970d |
| 2026-08-10 | compliance | separate branch feedback from merge and release authority (#625) | 45207eeeba0b |
| 2026-08-09 | security | require review evidence for PR waiver (#622) | 9679b820dc83 |
| 2026-08-09 | compliance | make test-evidence freshness source-state based (#620) | acd82c9f74e7 |
| 2026-08-09 | iterate | make an interrupted iterate resumable from disk alone (#619) | dd3d39a2580d |
| 2026-08-09 | triage | preserve recurring operator decisions (#618) | 70b22cdf0ef8 |
| 2026-08-09 | iterate | make timing coverage trustworthy (#617) | c09ac6af7600 |
| 2026-08-09 | shared | harden probe, decision-drop and claim handling (#615) | 52d0d1fd5292 |
| 2026-08-09 | iterate | harden fragile review and reader sites (#614) | ce65a88f435e |
| 2026-08-09 | iterate | retain pinned F5c summaries (#613) | d9ad6acc2aa9 |
| 2026-08-08 | tests | normalize a benign dynamic-import in a test mock (#611) | 7a01ee66b247 |
| 2026-08-08 | iterate,project | declare mandated-load truncation instead of silently proceeding (TC3.2) (#610) | c222d46dc940 |
| 2026-08-08 | iterate | index-first decision_log.md reads; ADR spec files named by run_id (#608) | bf2efc95ccaa |
| 2026-08-08 | config | pin review model tier to opus, not sonnet (#607) | 2274c1825c09 |
| 2026-08-08 | events-context | split coverage envelope unavailable into not_applicable / missing (#604) | bcd79a6eef27 |
| 2026-08-08 | update-marketplace | verify clone reaches origin/main's tip before syncing (#603) | dd3d85ff53ed |
| 2026-08-08 | triage | name the escape in the adoption gate's glued-line refusal (#595) | e6dae94f9129 |
| 2026-08-08 | iterate | retire pointers by run_id at F11; re-audit stale phase-quality verdicts (#600) | 8b1418efc67e |
| 2026-08-08 | lock-primitives | retry byte-range-locked reads; delegate phase-tasks lock to shared FileLock (#598) | 76be4674b432 |
| 2026-08-08 | triage | widen RecursionError/TypeError guards in the triage/churn dedup parse boundary (#593) | 7b2fbe07687f |
| 2026-08-08 | gate-policy | close the read-leg retry-parity gap (P2.41a) (#592) | 5e124d9a1739 |
| 2026-08-07 | triage | absorb a dirty triage.jsonl before the pre-merge refresh (#589) | 4ee334f07801 |
| 2026-08-06 | ci | fork PRs actually reach the Tier-3 PR review, not just a red status (#569) | b88430c03a22 |
| 2026-08-06 | triage | decode both sides of the triage-log seam the same way (#587) | a33fc6d203a2 |
| 2026-08-06 | triage | stop the tracked-store write path disabling delivery in silence (#588) | 546659156aec |
| 2026-08-06 | phase-quality | resolve the iterate's own run id for the Stop audits (#586) | 0fc714351667 |
| 2026-08-06 | gate-policy | the gate-mode reader answers instead of crashing its caller (#585) | b84cc84d3205 |
| 2026-08-06 | hooks | wait while the SessionStart fan-out is still arriving (#583) | c1bcc6d9b41f |
| 2026-08-06 | shared | carry the file mode, bound the lock, let a lib leaf import a sibling (#580) | 02f8585e2149 |
| 2026-08-06 | triage | give every un-deliverable outbox line a proportional disposition (#581) | 5bad6c3105d1 |
| 2026-08-06 | triage | corruption stops reading as absence; buffered stops reading as delivered (#579) | da669e86e846 |
| 2026-08-06 | triage | GC the outbox by record, not by id (audit findings 14/26/27) (#578) | 7118ddf6ae3d |
| 2026-08-06 | run | an unusable run config stops a run instead of silently demoting it (#577) | 83d159891010 |
| 2026-08-06 | iterate | guard S9/S10 against inheriting an unrelated run's category (#576) | a2b52cefa8df |
| 2026-08-06 | iterate | the run's handover note survives its own finalization (#575) | b7e1b99571b0 |
| 2026-08-05 | triage | add --launch-payload/--no-launch-payload to triage_add.py (#570) | ef7dae4c6849 |
| 2026-08-05 | security | normalize __import__ literals to clear a prompt-scan false positive (#566) | 65ae6d4537da |
| 2026-08-05 | iterate | fail closed the iterate-entry tail fallback for a corrupt current run (#565) | 4126f74e8e70 |
| 2026-08-05 | iterate | guard F0's console report against non-cp1252 captured output (#564) | fa2f4619e165 |
| 2026-08-05 | iterate | synthesize a missing iterate_timings ancestor from its children (#562) | 7dbbb2418ce6 |
| 2026-08-05 | iterate | enforce F5c honors Step 3.4's recorded complexity (#560) | 922fa3355d00 |
| 2026-08-05 | iterate | close the git_available conflation for its last 7 callers (#559) | 53b73a242819 |
| 2026-08-05 | iterate | tolerate WebUI's string-shaped iterate_latest test-status layers (#558) | e8adafcc34c4 |
| 2026-08-05 | iterate | recover post-backfill test evidence from retained worktrees (#554) | 5566ff466074 |
| 2026-08-05 | shared | trim bloat-gate-crossing docstrings, grandfather the rest (#557) | 2bda4d44e0da |
| 2026-08-05 | security | skip code spans in prompt-scan Unicode detector (#555) | c33292e7e6ab |
| 2026-08-05 | shared | a SemVer release now outranks a prerelease of the same version (#556) | 66d98dcd08bc |
| 2026-08-05 | events | scope by-commit dedup to work_completed events (#553) | 120d17779170 |
| 2026-08-05 | security | patch vulnerable transitive deps, clean up 2 CodeQL findings (#552) | 62ab8239b999 |
| 2026-08-04 | verifier | retire producerless runtime PID check (#550) | d5b61f10491c |
| 2026-08-04 | test | restore F0 fleet throughput (#549) | fbe41e66f4e3 |
| 2026-08-04 | main | publish cache claim tokens completely (#546) | 0c8348b3b67e |
| 2026-08-04 | hooks | join active cache repair fanout (#543) | 1cbe2dc53cf2 |
| 2026-08-03 | hooks | serialize shared cache SessionStart fan-out (#541) | 64c8c334e132 |
| 2026-08-03 | iterate | preserve immutable test evidence (#540) | b248ed9a4d54 |
| 2026-08-03 | iterate | collect pytest node ids at absolute verbosity (#535) | 57728860b4b5 |
| 2026-08-02 | review | fail closed on incomplete LLM replies (#533) | 39d36f943ab0 |
| 2026-08-02 | iterate | align build filename token boundaries (#532) | 564b383f2005 |
| 2026-08-02 | compliance | capture snapshot dirtiness before writes (#534) | 981c3f7cbd3d |
| 2026-08-02 | triage | ignore deleted workflow failures (#530) | 6fdb8fcbc5ee |
| 2026-08-02 | shared | the plugin-cache healer checks completeness, not liveness (#524) | 6bb9cfbf1a9e |
| 2026-08-02 | iterate | the cache check reads the version dir the sync writes to (#527) | a76f238e4f73 |
| 2026-08-01 | iterate | two F11 readers stop lying about why they stood down (#526) | d5026200b7a7 |
| 2026-08-01 | iterate | a campaign unit finally looks at the code it wrote (#521) | 62c92866770e |
| 2026-08-01 | iterate | a file the sync refuses to copy is not cache drift (#522) | 65efb5013c33 |
| 2026-08-01 | iterate | the coverage gates ask the diff, not the recorded complexity (#520) | 458600672fbb |
| 2026-08-01 | iterate | the F0 gate runs the interpreter CI judges the push with (#519) | cccd7da2e5d8 |
| 2026-08-01 | iterate | the cache check reads the shared tree, and reads it from the index (#518) | 4146a610295e |
| 2026-08-01 | shared | a plugin's own folder no longer reads as a moved artifact path (#517) | ac3bf5a24640 |
| 2026-08-01 | iterate | the spec-impact gate reads the iterate's work, not the tip commit (#516) | 76d7c115400e |
| 2026-08-01 | iterate | the delegate ADR-029 named finally gets a step (#514) | 6d2b2013ba0f |
| 2026-08-01 | iterate | an automatic closer no longer overwrites a person's decision (#513) | 749b75834630 |
| 2026-07-31 | iterate | parallel ADR iterates no longer block each other on the index (#511) | dd2c3019cf65 |
| 2026-07-31 | iterate | the triage store fails closed, and says so (#509) | 6a845a42281e |
| 2026-07-31 | iterate | F11 delivers the change, or says plainly that it did not (#510) | 9dab368f619c |
| 2026-07-31 | iterate | a fall-through may lower a tier, never buy one (#506) | 3763701ba436 |
| 2026-07-31 | security | a passing Tier-3 review retracts its own superseded verdicts (#508) | a87085b168fe |
| 2026-07-31 | security | the accepted-risk gate asks what is suppressed, not whether a file exists (#507) | 987e49c6ed29 |
| 2026-07-31 | iterate | the ADR index refreshes when an ADR is written, not only at release (#505) | cc4598557347 |
| 2026-07-31 | dev-server | the lazy resolver stops doing path work on a faked platform (#504) | f6e0fd834fdd |
| 2026-07-31 | iterate | the derived-snapshot gate sees the branch, not the tip (#503) | dcf85f874e8e |
| 2026-07-30 | iterate | the run's own ledger survives finalization (#502) | a3e625fc2e16 |
| 2026-07-29 | iterate | F11 verifies the run it is checking, and Stage 1 records itself (#498) | c1caa23d86bb |
| 2026-07-29 | iterate | the CI supply-chain ack leaves the snapshot that erased it, and binds content for every filename (#499) | c6ce9b2e1bee |
| 2026-07-28 | security | the sanitiser spells its alphabet in escapes, not in the characters it strips (#495) | 0fdf875c2c38 |
| 2026-07-28 | iterate | the iterate ledger stamps the clock C3 reads, and no prose speaks for a maintainer by name (#494) | 841761cc79f7 |
| 2026-07-28 | compliance | a gate named for security reads the security scan, and F5b records the run's test totals (#492) | 8b7b6eb7e759 |
| 2026-07-28 | iterate | the phase canon asks whether THIS phase left the note (#491) | d03c300c3ecf |
| 2026-07-28 | compliance | a grade snapshot tells the truth about its own subject (#490) | 3ed41047c2f4 |
| 2026-07-28 | iterate | "cannot run" must not mean "was never asked" (#489) | bcc7a5901d53 |
| 2026-07-28 | iterate | the revert check stops accusing an edit and a deletion it did not make (#488) | e4db51544224 |
| 2026-07-28 | security | the reviewer ends a diff line where git does, and nowhere else (#487) | d9bc7d90cc07 |
| 2026-07-28 | compliance | a grade snapshot names the tree it was measured in (#485) | ee07a3b57337 |
| 2026-07-28 | triage | anchor the listing row token; retract three false claims (#479) | 80647cc924db |
| 2026-07-28 | changelog | the release aggregator writes a version once, or says why not (#472) | 23329f571dde |
| 2026-07-28 | tests | a scanner finding is cleared at its source, not muted (#484) | e95db7a809c2 |
| 2026-07-28 | security | the vulnerability with a fix gets fixed, the one without gets a deadline (#483) | 78be49fd00ea |
| 2026-07-28 | iterate | the reviewer cascade gets an owner, not a forwarding address (#482) | 00ff394972de |
| 2026-07-28 | iterate | a derived view is produced where its inputs are complete (#480) | e21a7b71689c |
| 2026-07-28 | ci | three checks that ran, reported, and gated nothing (#475) | 1786fc599063 |
| 2026-07-28 | adr | renumber the requirement-writeback ADR off a collided number (#481) | f890bb215527 |
| 2026-07-27 | iterate | the code review becomes a floor, not a chain (#476) | 7c116c035480 |
| 2026-07-27 | security | the test suite stops leaking a triage store into the plugin dir (#474) | 6ba177083769 |
| 2026-07-27 | run | report against what will exist, and assert only what you can prove (#468) | 3c13001aafeb |
| 2026-07-27 | iterate | the merge state is a vocabulary, not a BLOCKED flag (#473) | 159953eec378 |
| 2026-07-27 | shared | a multi-root pytest session names its own cause (#469) | bd7121b79d53 |
| 2026-07-27 | compliance | an audit that checked nothing is not recorded (#466) | 968578b9de35 |
| 2026-07-27 | shared | a reader and a writer stop defeating each other on Windows (#471) | 0b4c9b8b4ae6 |
| 2026-07-27 | security | the PR reviewer stops being defeated by the size of the change (#470) | 17ca76d7f413 |
| 2026-07-27 | iterate | the phase canon asks whether the handoff belongs to this run (#467) | 3c82d6332678 |
| 2026-07-27 | security | the PR reviewer stops reviewing its own prior reviews (#461) | 273e3ef7ab56 |
| 2026-07-27 | changelog | the release-note writer preserves the history it read (#452) | 97392eeacfa2 |
| 2026-07-27 | deploy | rollback uses the version it was given, and stops overclaiming the rest (#441) | ce149b07dd04 |
| 2026-07-27 | run | an override overrides the verdict, never the check (#438) | f6179f6e1ed5 |
| 2026-07-27 | ci | the PR review gate stops being bypassable (#437) | ec0c7055046f |
| 2026-07-23 | deps | bump pyasn1 0.6.3 -> 0.6.4 (CVE-2026-59885, CVE-2026-59886) (#432) | 9ffbae764acd |
| 2026-07-23 | compliance | design verifier C1 skips projects that never ran the design phase (#429) | c841751a7a8e |
| 2026-07-22 | compliance | count a tested mint as coverage and delivery (D1/D3) + tighten bloat ratchet (H2) (#427) | 4a93b8a7c023 |
| 2026-07-22 | security | bump brace-expansion to 2.1.2 to close CVE-2026-13149 (#425) | b104974978da |
| 2026-07-21 | security | close the five open code-scanning alerts, root-fixing where a root fix exists (#424) | 1cfdbbd951a2 |
| 2026-07-21 | traceability | fail loud on shallow clone instead of skipping fr-history checks (#422) | d45974db8ab6 |
| 2026-07-21 | iterate | run F3+F5c reliably in the sub-iterate-runner and forbid direct decision_log writes (#421) | bb4c8fd886a9 |
| 2026-07-21 | events | recover record boundaries in the remaining event-log authority readers (#419) | 0cd30df86818 |
| 2026-07-21 | finalize | stop flaky idempotency test reddening PRs across a UTC minute boundary (#418) | 4062797efa16 |
| 2026-07-20 | adopt | roll FR-id group over past 99 so generated ids stay canonical (FR-01.13) (#416) | 5c9c4b316f05 |
| 2026-07-19 | events | recover concatenated records across the audit read path (#409) | 1fceca45a7e3 |
| 2026-07-19 | events | recover concatenated records on the append-only event log (#405) | 94d0332831d5 |
| 2026-07-18 | triage | enforce record termination and recover concatenated records (#399) | 7a34d1adc132 |
| 2026-07-18 | fr-gate | reject declared requirement ids that exist in no spec (#398) | cad7dd0152be |
| 2026-07-18 | churn | admit test-traceability.json to the merge-conflict allowlist (#394) | 7b771b962d41 |
| 2026-07-17 | churn | stage ci-security.json in the regenerate follow-up commit (#389) | fe29df0b7683 |
| 2026-07-15 | iterate | pin finalize_iterate.py stdio to UTF-8 (cp1252 Windows crash aborted the finalize bundle) (#376) | c25d681a72ce |
| 2026-07-15 | churn | admit ci-security.json to the merge allowlist so iterate merges don't abort (#375) | fc3e48c3de7f |
| 2026-07-15 | test | stop the perf-check integration test leaking triage into tracked fixtures (#373) | af0187a9a981 |
| 2026-07-14 | sweep | stop the triage sweep silently destroying operator dismisses (#370) | 0d4a2026b925 |
| 2026-07-14 | sweep | drop the Python 3.13-only read_text(newline=) that broke every iterate on 3.11/3.12 (#367) | 88b520208cab |
| 2026-07-11 | run | record phase_completed per split for accurate multi-split durations (#362) | 70652aef7ed4 |
| 2026-07-08 | review | external-review gate fails loud on degradation + gpt-5.x param (#351) | 515d65086ccc |
| 2026-07-08 | iterate | remove stale hardcoded version from intro banner (#350) | f36a656208b5 |
| 2026-07-08 | scripts | update-marketplace.sh installs registered-but-missing plugins (#347) | 9ae9551f16f0 |
| 2026-07-07 | grade | change_traceability is n/a in local-only mode (no more false F) (#344) | 5357ad26a74f |
| 2026-07-07 | hooks | guard phase_session_start + self-heal the plugins/ cross-link cache (#341) | 458b4aa78751 |
| 2026-07-07 | security | drop accepted-risk GH-owned action-tags at the SARIF artifact producer (#336) | ab114c8c5cce |
| 2026-07-07 | run | surface-aware hand-off banner (CLAUDE_CODE_ENTRYPOINT) (#334) | 3f81def08667 |
| 2026-07-06 | grade | cap cold-repo Control Grade at B — A is authoritative-only (#333) | ea0e58a72ee6 |
| 2026-07-06 | compliance | diff-coverage is a graded/gated control, not "informational" on the dashboard (#332) | 5ce743a110a5 |
| 2026-07-06 | grade | calibrate the cold-repo projector so well-run OSS repos no longer grade F (G6) (#331) | 5c20a269b710 |
| 2026-07-06 | hooks | self-heal the shared/ plugin cache on marketplace installs (#326) | 130df1e1922d |
| 2026-07-06 | grade,adopt | strip surrounding quotes from path/URL input seams (#325) | c1280089588f |
| 2026-07-05 | grade | mode-aware honest-ceiling note; drop BP-2 codename (#323) | 79819b0afc30 |
| 2026-07-04 | grade | CTA explains adopt + next step, one hardened link (drop "certify") (#317) | 17afe47ffa25 |
| 2026-07-04 | security | prompt-scan matches code, not string/comment token text (#316) | 354cca7e0669 |
| 2026-07-04 | security | pr_review excludes generated artifacts from the diff before truncation (#314) | 913261ff68cd |
| 2026-07-04 | grade | tighten test-health tier-2 + URL-encode ref + stronger golden (G2 review follow-up) (#313) | fbc9bdce9e8f |
| 2026-07-03 | triage | route GitHub-triage appends to the outbox on idle main (#308) | e04a61d2a5d6 |
| 2026-07-02 | triage | surface prompt-injection regardless of Code Scanning + scan main on push (#306) | 01f43bfcbcfd |
| 2026-07-01 | compliance | make the Control Grade composition-neutral (drop the FR-tag-decline gate) (#304) | 9597c9b8ba80 |
| 2026-07-01 | triage | drop inline-suppressed SARIF results at the ingest layer (#302) | d2be654546c0 |
| 2026-06-30 | triage | quarantine orphan-status in the outbox sweep instead of hard-blocking (#303) | 33234ef43c90 |
| 2026-06-30 | security | strip zero-width Unicode (U+200B) from a planning note flagged by the prompt-injection scan (#300) | e04991c66e81 |
| 2026-06-30 | ci | pin ossf/scorecard-action by tag so publish stops failing (#297) | efca5737b380 |
| 2026-06-30 | compliance | UTC-normalize the RTM Verification Timeline Date column (#295) | 64f89aa45cb7 |
| 2026-06-29 | compliance | exempt items no longer flagged as deficits (bloat/tests/audit) (#292) | e8a9e53c1a75 |
| 2026-06-28 | compliance | maintainability grade anchor describes the check, not the label (#290) | e96a989ab04c |
| 2026-06-28 | compliance | SBOM dedup by installed version + honest license verdict (AR-04) (#286) | f4498bb30ccc |
| 2026-06-28 | compliance | fail-open + robust invocation for PreToolUse Bash gates (#278) | 01059128d910 |
| 2026-06-27 | security | remediate CodeQL findings + tailor the query suite to this repo (#276) | 6e7d956f1297 |
| 2026-06-22 | security | bump cryptography + ws to clear 3 high-severity dependency CVEs (#272) | d7cd255c7214 |
| 2026-06-20 | bloat | dedup bloat-gate Stop block across the plugin fan-out (#269) | 05992f878e7c |
| 2026-06-17 | bloat | anti-ratchet gate fails closed on a corrupt baseline (#264) | 045962260896 |
| 2026-06-17 | security | Tier-3 PR review fails closed on a truncated diff (#263) | 84aa059dbd1c |
| 2026-06-17 | compliance | clean Type column, skip-aware status, dashboard links (#258) | dab9c2fd7ea7 |
| 2026-06-15 | hooks | filter sentinel-run FAILs at the SessionStart phase-quality read path (#253) | e379c8cb1712 |
| 2026-06-14 | compliance | exclude degenerate sentinel-run snapshots from phase-quality rollups (#251) | 33cf8da31ef7 |
| 2026-06-13 | verifiers | pin CLI stdout to UTF-8 so reports don't crash on Windows cp1252 (#244) | 0dfae42697ea |
| 2026-06-13 | audit-3 | low-risk hardening — event-commit, report-escape, CI pipefail, test-discipline (WP11b) (#236) | 172e39d9ec5b |
| 2026-06-13 | bloat | marker writer keys delta off the worktree baseline, SSoT with the Stop gate (trg-537334f1) (#237) | 517ae21b73ab |
| 2026-06-13 | atomic-writes | fsync before os.replace in a shared durable-write primitive (#234) | 2c183c3b3c90 |
| 2026-06-13 | run | read run-config standalone flag without the unlocked legacy migration (#233) | ea51ffe55982 |
| 2026-06-13 | hooks | deliver block reason on the channel the event reads (WP4) (#229) | 7940d67bfd8b |
| 2026-06-13 | pipeline | atomic + lock-coordinated run_config writes; Stop-fallback timeout headroom (WP2) (#226) | de2df18ab60f |
| 2026-06-13 | pipeline | phase hooks resolve identity from stdin payload; atomic event dedup; failure event types (WP1) (#224) | a683d75bb779 |
| 2026-06-12 | compliance | coerce explicit-null affected_frs/new_frs in WorkEvent.from_dict (#220) | 332b64728fa1 |
| 2026-06-12 | compliance | W2 SKIPs on unresolvable run_id, mirroring the S2/S3 guard (#217) | 768c2a9c625a |
| 2026-06-12 | install | test-run python3 probe so Windows MS Store stub doesn't abort marketplace sync (#216) | 2da047b7c24a |
| 2026-06-12 | merge | merge=union for curated agent-docs (close the structural gap) (#213) | 9d2239c6b033 |
| 2026-06-12 | triage | union-residence GC recompute + source-derived drift meta-test (a1-6/F19 follow-up) (#208) | 6a3b4b0ea343 |
| 2026-06-12 | compliance | scope arch-drift checkers to event-owned drops (#207) | 2d983794d565 |
| 2026-06-12 | config | BOM-tolerant read_config + integrate_main commit-failure tests (#210) | 1cbc1ff0163e |
| 2026-06-12 | iterate | serial integrate_main merge for campaign/parallel iterates (auto-merge churn fix, Option A) (#212) | 49cef1b1bd4f |
| 2026-06-12 | utf8 | pin UTF-8 on git-reading subprocess decodes (deep-audit WP7) (#202) | 9e39bfb2b89d |
| 2026-06-12 | hooks | canonical project-root/worktree resolvers + drift project guard (deep-audit WP5) (#200) | 99fd75ef3bc8 |
| 2026-06-12 | iterate | UTF-8 config readers + errors=replace on F0.5 runner decode (deep-audit WP8) (#203) | d74530ffa79e |
| 2026-06-12 | churn | UTF-8-strict git I/O + structured commit-failure handling (deep-audit WP6) (#201) | 1752b9f985ea |
| 2026-06-12 | installer | POSIX shell-script fixes — set -e counters, uv PATH, alias, python resolver, dotenv parse (deep-audit WP10) (#205) | 1fd0c2e759f9 |
| 2026-06-12 | triage | harden GC tokens/TOCTOU, control-char sanitizer, outbox CLI (deep-audit WP9) (#204) | 312e2429176f |
| 2026-06-12 | compliance | make Group H + S4 FR-preservation gates fire (deep-audit WP3) (#199) | 6b16e8f42715 |
| 2026-06-12 | triage | route idle-main status flips to the outbox in mark_status (#198) | 57ee522ea55c |
| 2026-06-11 | security | tolerate markdown-fenced JSON in pr_review parser (#196) | e3b965569017 |
| 2026-06-11 | compliance | security-scan gate ignores trigger keywords in quoted args | 42c32a3159bf |
| 2026-06-11 | iterate | repo-relative campaign spec_path (N1, trg-196f4aa6) | 8f551bc25db8 |
| 2026-06-11 | iterate | bloat Stop-gate reads a file's ceiling from the worktree baseline it measures, not main | e1e555dc72cb |
| 2026-06-11 | iterate | tolerate markdown emphasis in campaign skeleton; backfill verify (campaign S4) | 20feee5b2c09 |
| 2026-06-10 | triage | pin triage_cli list stdout to UTF-8 — cp1252 console crash on non-ASCII items | 2d53d3960957 |
| 2026-06-10 | tests | exempt full generated agent-doc cache trio from canon lint | 3544da31e17d |
| 2026-06-10 | tests | gate D2V evidence write behind an opt-in env var | ef70f5cce30c |
| 2026-06-10 | triage | dedup_triage_lines collapses same-id appends keep-last | 6f8d0fc70482 |
| 2026-06-09 | gitignore | re-exclude transient external-review markers under planning/iterate/ | 1d0d67e70e9e |
| 2026-06-09 | compliance | relocate detective-audit JSON under .shipwright/compliance/ so the gitignore canon covers it | 79fcde8c865f |
| 2026-06-09 | infra | idle-main artifact hygiene — complete ADR-089 for two stragglers | 1f7f0ceff292 |
| 2026-06-08 | test | unset $CI for sweep/D2V suites so the real sweep runs in CI | 40cdf6f0e828 |
| 2026-06-08 | triage | D3 review cascade — seam test, fail-soft decode, sweep-skip observability | 45ce44900ed9 |
| 2026-06-08 | triage | harden D2 sweep/GC (LF outbox, GC-by-id, exactly-once proof, staged-diff gate) | b8fcf8ae0342 |
| 2026-06-08 | triage | residence-derived mark_status + reroute idle-main appenders (D1 review cascade) | 8b36e7dcecdb |
| 2026-06-08 | test | make the self-heal rollback hook executable for Linux CI | ec40d4adce90 |
| 2026-06-07 | triage | reconcile-and-commit main-tree triage.jsonl drift before FF/pull | 73eed9d41449 |
| 2026-06-07 | security | allowlist cafebabe:deadbeef in generated gitleaks config (GAP-3) | 22f78c572c80 |
| 2026-06-07 | compliance | distinguish SBOM 'not installed' from 'no declared license' | 1e09b96e2917 |
| 2026-06-07 | iterate | harden finalization/verification tooling (3 fixes from the prior run) (#165) | 4718f6c13921 |
| 2026-06-07 | adopt | scaffold .gitleaks.toml allowlist + harden security.yml.template | 418a81658f31 |
| 2026-06-07 | triage-gc | GC machine-churn complianceRefreshed backlog dismissals | 1338052864a7 |
| 2026-06-06 | compliance | F5 architecture-drift uses content reconciliation + canon F11 gate | c58e7aa02310 |
| 2026-06-05 | triage | C1 preservation tests assert no-reflow, not byte-level CRLF | c22ac1c3c06f |
| 2026-06-05 | triage | scaffolder self-heal preserves content + line endings (external review, C1) | 71c5577ff383 |
| 2026-06-05 | evidence | record A's unit suite as 617/617, not 617/627 (external review) | de77c5fc7e44 |
| 2026-06-05 | triage | two-pass triage validator — order-independent (external review, C2) | bad7d909325f |
| 2026-06-05 | triage | reword GC machine-set comment to satisfy artifact-path-canon (B) | 76b067bc9606 |
| 2026-06-05 | triage | scaffolder fallback also ignores triage.jsonl.bak (C1, Codex LOW) | 39ddc7c35410 |
| 2026-06-05 | triage | address Codex code-review findings on triage_gc (B) | 6334d902012f |
| 2026-06-05 | triage | address Codex code-review findings on the churn resolver (C2) | b7559a2ec639 |
| 2026-06-05 | security | fail closed on a degraded scanner leg via scan_errors marker | 4ec64a29fa47 |
| 2026-06-05 | compliance | SBOM cluster dedup-key = signature + manifest_type only | 53ccf300c5b2 |
| 2026-06-05 | compliance | B7 excludes non-functional commit types (Rule E) | a611fc8dd9fc |
| 2026-06-05 | hooks | make the bloat marker + Stop gate worktree-aware (trg-305e2aab) | 9282ef267871 |
| 2026-06-05 | security | read gitleaks report from a file, not stdout | 4a27c374ed3c |
| 2026-06-05 | iterate | enforce FR-gate on finalize write-path + same-event D3 (C3) | 2b0fb66cf115 |
| 2026-06-04 | hooks | scope bloat recorder to the project root (no cross-repo marker leak) | e1ce915dddf9 |
| 2026-06-04 | adopt | security-gate counts criticals by rule-level SARIF severity + blocks secrets, fail-closed | 41372faa7c63 |
| 2026-06-03 | compliance | B7 recognizes chore(release) as tracked-phase output (sub-iterate B) | 2fa549541b62 |
| 2026-06-03 | compliance | realign detective audit with Run-ID/release model + A5 invocation (C1+C2) | f688c391bcdb |
| 2026-06-02 | hooks | dedup SessionStart Phase-Quality injection to once-per-event (#140) | f75a03901ddc |
| 2026-06-01 | compliance | detective audit honors event_amended corrections | 470404c809a4 |
| 2026-06-01 | iterate | deterministic integrate merge + CI-robust integrate tests | 2f1687c1ec3b |
| 2026-06-01 | canon | drop legacy-path token from resolver docstring | 0ef2b7f0a195 |
| 2026-06-01 | iterate | auto-reconcile churn-artifact merge conflicts (events=union + resolver) | 7bbb6b57721a |
| 2026-06-01 | compliance | D5 change_type exemption + per-project disabled_checks gate | 7522a7081c2f |
| 2026-06-01 | security | diff-mode prompt-injection scan honors self-reference/skip excludes | 6c523b575a42 |
| 2026-06-01 | iterate | write plugin-sync Stop-hook triage item to durable main-repo log (#130) | 0c15e9a6df64 |
| 2026-05-31 | canon | mark triage_bundle.py compliance-word literals as non-path | 4c77369fa004 |
| 2026-05-31 | deploy | reject Windows absolute client.entrypoint on any host OS | ea0db8d24483 |
| 2026-05-31 | shared-tests | make shared/tests CI-green on Linux (cross_plugin marker + Windows-only skip) | 4d14ac96201d |
| 2026-05-31 | compliance | collapse compliance triage into one rolling backlog action-unit | 448b0580cdb7 |
| 2026-05-31 | shared-tests | unmask os.name-fake crashes on non-native CI + portable spawn flag | 2742e46a9350 |
| 2026-05-31 | ci | make arch-impact sanity test CI-aware (skip on clean checkout) | 81d840769752 |
| 2026-05-31 | compliance | render unengaged phases as SKIP on the phase-quality dashboard | 19cc2ca8ad1e |
| 2026-05-31 | compliance | collapse phase-quality triage into one rolling backlog action-unit | 527fc4b718f9 |
| 2026-05-31 | iterate | record spec_impact_justification on the work_completed event | b3ab00273b26 |
| 2026-05-31 | canon | resolve compliance + planning artifact-path-canon failures on main | 658198fbe220 |
| 2026-05-31 | iterate | point iterate-history adr field at the run_id so F11 resolves the decision-drop | 2ef5e0abcd6b |
| 2026-05-30 | iterate | use run_id as decision-drop ADR identity in iterate entry | 5fc34c27b756 |
| 2026-05-30 | compliance | resolve versioned CLAUDE_PLUGIN_ROOT so phase-keyed Stop hooks fire | b919f7db81de |
| 2026-05-30 | adopt,project | propagate canonical .shipwright gitignore block to consuming projects | 60120fbb1f30 |
| 2026-05-30 | compliance | RTM status from latest tested event; untested 0/0 events neutral | 76a3b12b4f9f |
| 2026-05-29 | hooks | suggest_iterate UserPromptSubmit output must set hookEventName | 6f79d47b9e9e |
| 2026-05-29 | hooks | clear bloat anti-ratchet at baseline current, not raw limit | 4adfd4441725 |
| 2026-05-29 | hooks | key bloat marker off stdin-payload session_id, not env | a447fc625b71 |
| 2026-05-29 | iterate | ship work_completed event in the PR via per-tree events.jsonl | 4eb6b1a90528 |
| 2026-05-29 | meta | refresh artifact-path-canon ALLOWLIST for Campaign A/B aftermath | 9d9b1e57c247 |
| 2026-05-27 | iterate | correct iterate_history adr field to run-id form | 36375a6408d3 |
| 2026-05-27 | iterate | runtime/snapshot split for agent-doc trio + hard-gated finalize repair | 54ecb17512c2 |
| 2026-05-25 | hooks | drop invalid hookSpecificOutput wrapper from Stop hook (#87) | f6bca09d9b57 |
| 2026-05-25 | bloat | skip tests/fixtures/ and __fixtures__/ in scan walker | ea2f6110eb12 |
| 2026-05-23 | compliance | pin SBOM Python-license resolver to per-manifest .venv METADATA | fc1a7a86cffb |
| 2026-05-23 | meta | resolve architecture.md merge-conflict + allowlist security helper | 9e26a9c5e41b |
| 2026-05-23 | architecture.md | forward-reference upcoming security-adopt follow-up | 93c0fcb75561 |
| 2026-05-23 | compliance | snapshot audit must walk worktree branch lineage | e178b7c657c1 |
| 2026-05-23 | verifier | F11 verifier multi-commit-aware via run_id lookup (#74) | 6fcffc01570d |
| 2026-05-23 | iterate | F7b seals tracked event-log appends to prevent silent reset wipe (#71) | e758ea876105 |
| 2026-05-22 | security | inline nosemgrep on shell=True line (semgrep flags kwarg, not call) | 69319684056a |
| 2026-05-22 | security | place nosemgrep directly adjacent to flagged line | eeab07c9d2e5 |
| 2026-05-22 | security | hoist github context to env in security workflow (semgrep run-shell-injection) | 81fdc7c0c687 |
| 2026-05-21 | meta | deterministic render timestamps from max(event.ts) (#66) | 8382ff90bbb2 |
| 2026-05-21 | triage | gate gh-security action-unit emit on artifact stub in test fixture (#54) | f4a1ff11636e |
| 2026-05-21 | build | section-builder.md JSON examples conform to result schema (#51) | 823225e0942c |
| 2026-05-21 | meta | post-#43 hygiene — promote escape-cell drift test + allowlist test_results.json (#45) | 3b34fcaeb502 |
| 2026-05-21 | shared | escape pipe and newline in markdown table cells (#43) | 46b9ac47da28 |
| 2026-05-19 | iterate | resolve decision-drop directory against the main repo (worktree-aware) | 0d4d3d61e3c0 |
| 2026-05-19 | hooks | make file-size guard a non-blocking crossing-only nudge | c76c9bec8451 |
| 2026-05-18 | verifiers | recognise drop-dir changelog, adopted spec path, iterate/adopt completion evidence | 40599dee30bf |
| 2026-05-18 | ci | harden activated workflows — scanners, CI-aware test, CodeQL guard | d85210f9cc36 |
| 2026-05-18 | hooks | resolve a real Python interpreter + fix 17 launch-blocker test failures | 21cef22325f6 |
| 2026-05-16 | triage | canonical drift dedup keys + drift/F0.5 auto-resolve | 2f6794b8af53 |
| 2026-05-16 | adopt | seed External Review on; drop dead plan-config key | 3f5777d8b94f |
| 2026-05-16 | iterate | worktree-aware event-log resolution | 34a79879a54d |
| 2026-05-15 | compliance | worktree-aware RTM data collection | ea24bf4284d2 |
| 2026-05-11 | triage | path-canon allowlist + use _AGENT_DOCS_DIRNAME constant | 734bba94d211 |
| 2026-05-11 | triage | address external code review HIGH + MED findings | 0229b4c3b9f2 |
| 2026-05-11 | test-hygiene | lazy pytest import so CLI runs without pytest installed | 905bbde7788c |
| 2026-05-10 | hooks | Stop and SubagentStop hooks emit schema-compliant stdout | 9c8f9aa16770 |
| 2026-05-09 | adopt | scanner requires comment-context; remove dead save_session_config | f8d44da5da28 |
| 2026-05-07 | plugins | convert PreToolUse/PostToolUse matcher to string form for Claude Code 2.1.132+ schema | 99fc87bdb26f |
| 2026-05-07 | plugins | wrap hooks.json under top-level hooks key for Claude Code 2.1.132+ schema | 276e8f650a40 |
| 2026-05-06 | test | hooks-consistency parser handles quoted-path commands | c5e6cb30c428 |
| 2026-05-06 | canon | post-migration cleanup — 9 canon tests now green | 7383c185a35c |
| 2026-05-06 | loader | external_review_config deep-merges per-project iterate config | 49eca252153b |
| 2026-05-05 | verifier | accept drop-directory entries and dashboard short-SHAs | f1f04478d613 |
| 2026-05-05 | adopt | write shipwright_iterate_config.json during onboarding | f4f7229a5d37 |
| 2026-05-05 | compliance | FR-table parser accepts 5-col adopt format (ADR-031) | 656f96f2fe0e |
| 2026-05-05 | iterate | suggest_iterate hook is plugin-owned, retire hook_installer (ADR-030) | a05ff22ccc6b |
| 2026-05-04 | iterate | runner contract mandates self-review + calibration (extends ADR-029) | fb466b0aeafa |
| 2026-05-04 | test | scan_specs comment uses canonical .shipwright/planning path | 932d7bd17ec5 |
| 2026-05-04 | iterate | review-driven hardening (ADR-028) | 5415ed68584d |
| 2026-05-03 | changelog | detect Git-Bash MSYS path-mangling in drop bullets (ADR-023) | a13fd64294f3 |
| 2026-05-03 | env | strip UTF-8 BOM in parse_env_file (Windows Notepad scenario, ADR-021) | 71c47c350763 |
| 2026-05-03 | hooks | quote ${CLAUDE_PLUGIN_ROOT} in plugins/*/hooks/hooks.json | 6ca369d948c0 |
| 2026-05-03 | env | strip inline `# comment` from parse_env_file values (latent bug, ADR-021) | 1a9c7f48079f |
| 2026-05-03 | adopt | quote suggest_iterate hook path + upgrade legacy entries (Shape + command) in place | b24f804b1d89 |
| 2026-05-02 | adopt | write canonical matcher-group shape for UserPromptSubmit hook | 1ddf9ae549c2 |
| 2026-05-02 | adopt | drift detection, test-fixture filter, compliance fallback (Iterate 2 of 2) | cffe191e793c |
| 2026-05-02 | adopt | brownfield ADR numbering + H3 canon for parser round-trip | 63352ff7e3ff |
| 2026-05-01 | ci | add canonical id to Critical-Findings step in security.yml | ca77b64b0736 |
| 2026-05-01 | tests | close 3 pre-existing canon-lint + assertion gaps from e273104 | b889c380cb94 |
| 2026-05-01 | iterate | close spec/architecture skip loophole for additive features | 5979d9d97ff4 |
| 2026-04-30 | crawler | page-isolation + smart API mock + locator timeouts | 631592956571 |
| 2026-04-30 | crawler | SPA-aware route discovery + screenshot stability | 2d65401b6a41 |
| 2026-04-30 | scripts | file-copy fallback when plugin mirror is a real dir (Windows) | 2d7a4758ac74 |
| 2026-04-30 | compliance-tests | use canonical .shipwright/compliance/ in fixture + assertion | 93fa8205df3c |
| 2026-04-28 | integration-tests | resolve sys.modules['lib'] collision in compliance test | 7e8c387742db |
| 2026-04-27 | plan | defensively validate planning_dir shape in generate-batch-tasks | 342143466686 |
| 2026-04-26 | adopt,shared | route_crawler spec path must use forward slashes | f5fd75042737 |
| 2026-04-26 | docs,templates,deploy | close 14 review findings from Replit-cascade | 48b1e56c49da |
| 2026-04-26 | adopt,shared | external-review fixes + realistic e2e verification | eb224df1e37a |
| 2026-04-26 | adopt | honest awareness — gitignore + additive merge + enrichment guards | fd0888553d19 |
| 2026-04-26 | adopt | never silently destroy load-bearing user files | 95b0df6ffeba |
| 2026-04-26 | adopt,shared | crawler robustness + failure observability | 675247ed3b82 |
| 2026-04-26 | adopt,shared | repair Windows + multi-service crawl pipeline | 48a7ca51a15c |
| 2026-04-26 | security,ci | grant actions:read for upload-sarif@v3 | 290a91c2d112 |
| 2026-04-25 | adopt | broaden Step B.5 crawl gate to admit profile + multi-service signals | f4642ae88181 |
| 2026-04-25 | run | post-merge banner + security-default polish for multi-session | a9396e113b7f |
| 2026-04-25 | run | code-review follow-ups for F4-F6 (internal + external review) | 086cdbda3634 |
| 2026-04-24 | webui | hono server — loud bind errors via formatBindError | d6136dc1f7e7 |
| 2026-04-24 | webui | dev-restart — computeKillTargets helper, drop hardcoded 5177 | 817a2cb4352a |
| 2026-04-24 | webui | tasklist-card-width — drop max-w-[90%] so it matches ToolCard | c3696e9a1d7c |
| 2026-04-24 | webui | hide last-prompt events from chat — pure noise | 864c9e7f521c |
| 2026-04-24 | webui | align changelog entry with v0.3.0 drop-pattern convention | efd020751a52 |
| 2026-04-24 | webui | system-pill-filter — hide custom-title/agent-name/permission-mode by default | b2dcc3cb5b49 |
| 2026-04-24 | webui | chat-bubble-padding — widen horizontal inset from 22px to 40px | 593cc2362bcd |
| 2026-04-24 | webui | status-stuck-on-awaiting-launch — re-launch flips back to active | 26f999f812e4 |
| 2026-04-23 | webui | tasklist-light-theme — switch TaskListCard from dark to light bg | 07850845b849 |
| 2026-04-23 | webui | skillcard-and-code-bg — unwrap array content + anthracite code | 6ae940bda7d6 |
| 2026-04-23 | webui | mermaid-render-loop-fix — stabilize ReactMarkdown config identity (real cause was poll-driven remount) | 23008e95b824 |
| 2026-04-23 | compliance | reference audit report path in Group C iterate suggestion | 74800735b621 |
| 2026-04-23 | webui | mermaid-flicker-fix — move content-hash memo to DOM dataset for StrictMode resilience | 478212e37eeb |
| 2026-04-23 | webui | resume-cwd-prefix — extend cd prefix to legacy buildCopyCommands (Resume/Fork parity with Launch) | b76ab77a7938 |
| 2026-04-23 | webui | mermaid-in-markdown — render language-mermaid fences as SVG diagrams | 8ea55e563f98 |
| 2026-04-23 | security | force UTF-8 subprocess IO so Semgrep SAST runs on Windows | 40c7164b6338 |
| 2026-04-23 | security | default scanner exclusions so OSS backend does not time out on node_modules/.venv (#10) | 7eeef2a234f3 |
| 2026-04-23 | webui | launch-cwd-prefix — shell-aware cd injection so pasted commands run in project root | a524ed207a35 |
| 2026-04-23 | webui | cli-flag-fix — command template used --project-root, not a real Claude CLI flag | 41e0d888d37a |
| 2026-04-23 | webui | shell-line-continuations — flatten copy command for PowerShell/cmd | 00b2bb828435 |
| 2026-04-23 | webui | launch-command-wiring — route copied stub command, phase not persisted | 1b65b2c057b8 |
| 2026-04-20 | webui | omit --session-id on plain resume (CLI 2.1+ rejects the combo) | 1ae0aaffea63 |
| 2026-04-18 | webui/chat | AskUserCard multi-select + notBlocked banner + switch timeout | 1058c73f1c05 |
| 2026-04-18 | webui/chat | UAT round 2 — new-task model, ghost bubble, resume UX, 409 retry | e742e79f0239 |
| 2026-04-18 | webui/chat | mid-task model switch UX + spawn indicator + empty-prompt guard | df364fa647a9 |
| 2026-04-18 | webui/e2e | correct TaskDetailPage URL in sub-iterate A spec | a752083636de |
| 2026-04-18 | webui/chat-settings | sub-iterate C — unify model state to concrete CLI ids | 9bd97d46964d |
| 2026-04-18 | iterate | ensure external review runs on Resume for medium+ iterates | ae42d6fcb1d5 |
| 2026-04-17 | iterate14.14 | post-14.13 bug sweep (4 bugs) | 2736734344f7 |
| 2026-04-17 | iterate14.13 | send concrete model id + spawn/switch UX indicators | 5452fb634438 |
| 2026-04-16 | iterate14.10 | opus 4.7 correct id + auto mode CLI mapping + askusercard pause resume | 1ff459c7d6ad |
| 2026-04-16 | iterate14.8.1 | filterbar phase drift + priority removal + modebadge inline | 611c079396c1 |
| 2026-04-16 | iterate14.8.0 | kanban phase mapping wire-through + sensible defaults | 901f860a59e1 |
| 2026-04-15 | iterate14.7.0 | task persistence + all-projects view + reload state | 722f96251c4f |
| 2026-04-14 | webui,shared | iterate 12.0b — zombie-task reconciliation | 444935ef844b |
| 2026-04-14 | webui,plugins | revert inbox filter to latest-pending + expand phase dropdown | 10c43bb51532 |
| 2026-04-14 | webui | drop /think slash prefixes — Claude CLI 2.1.1 removed them | 9f1080b77401 |
| 2026-04-14 | webui,iterate13.1 | suppress markdown fallback after resolved AskUserQuestion | 2a2d4cc9a404 |
| 2026-04-14 | webui,iterate | iterate 11.3 — first-pending inbox + replay timestamps + iterate-aware handoff | b41f68a582de |
| 2026-04-13 | webui | inbox shows latest pending per task (revert iterate 11.1 zombie filter) | d02a8ff72c8e |
| 2026-04-13 | webui | inbox dedupe by normalized question + zombie-task filter (ADR-024) | 527662c116f4 |
| 2026-04-13 | webui | revert iterate-7 tool_result stdin + inbox filter + model selector + finalization verifier | d3c57aad7ba5 |
| 2026-04-13 | webui | lock concurrent JSON writes (projects, pids, inbox, settings) | 81b5a12ad81e |
| 2026-04-13 | hooks | filter shipwright runtime-artifact dirs from drift check | 24cf717e06f7 |
| 2026-04-13 | webui | inbox projectId + chat-history replay + collapse AskUserQuestion noise + model/effort wire-through | 72512480cb46 |
| 2026-04-13 | webui | persist task_cancelled/work_completed/task_updated to events.jsonl | 3bc9f85ea557 |
| 2026-04-13 | webui | inbox answers send tool_result block + immediate Thinking + plugin scope + ADR budget | b589aaf4e7ae |
| 2026-04-13 | webui | TaskHeader redirects to kanban board after Close/Delete | 6366e7cd8ccd |
| 2026-04-13 | webui | fatal startup errors (EADDRINUSE) must exit for tsx watch to retry | 8f36d400bb90 |
| 2026-04-13 | webui | reset displayContent per turn + inbox id=toolUseId + dev-restart helper | ac5784772dc1 |
| 2026-04-13 | webui | correct AskUserQuestion schema + orange accent + thinking label + restart note | 314e8689d863 |
| 2026-04-13 | webui | kill chat duplication at the root + AskUserCard redesign + classifier tiebreak | ceb72a0bdedb |
| 2026-04-13 | webui | AskUserQuestion card renders schema + dedupe double-render | 5e27b1ef1cce |
| 2026-04-13 | webui | tool call cards transition Running→Done in place | 8502a0830a4d |
| 2026-04-13 | webui | phase dropdown now authoritative in both start paths | 37e7d1a978cb |
| 2026-04-12 | hooks | post-test iterate fallback + broken classify import path | 8611c5ce23e0 |
| 2026-04-12 | webui | compact task header + tighter chat top padding | 646475164d01 |
| 2026-04-12 | webui | permission popover closes on select, user bubble darker | 004ce3527a49 |
| 2026-04-12 | webui | white claude cards, grey user bubble, VS Code permission modes | 5a6bf4d942c7 |
| 2026-04-12 | webui | persistent Claude process via --input-format stream-json | ff4158a9f48d |
| 2026-04-12 | webui | flat chat, markdown tables, earlier streaming indicator | 09a5f92348cf |
| 2026-04-12 | webui | chat rendering matches mockup 11 — avatars, tool tiles, no horizontal scroll | ad24a33e2bd5 |
| 2026-04-12 | webui | interactive chat via re-spawn with --resume | b85830a8bc55 |
| 2026-04-12 | webui | task lifecycle events — start transitions kanban status, exit completes task | 5e9355e1c200 |
| 2026-04-12 | webui | kanban columns scroll vertically when tasks overflow | 032bc2e60524 |
| 2026-04-12 | webui | add min-h-0 to enable scroll on kanban board container | 6a7226922695 |
| 2026-04-12 | webui | enable page scrolling when tasks overflow viewport | c057ed40f142 |
| 2026-04-12 | webui | bridge hardening — cross-platform stability | 238437cfe98a |
| 2026-04-12 | webui | bridge working — Claude CLI spawns, responds, files created | 7eebcdde063b |
| 2026-04-12 | webui | CLI prompt sends title+desc, server crash fix, Windows auto-start | f61972b85a8f |
| 2026-04-12 | webui | test phase — title/desc split, autonomy refactor, model display, start button | 4c05570c3b36 |
| 2026-04-11 | webui | PATCH URL, card menu Close+Delete, chat error handling | ed1aa43d94b6 |
| 2026-04-11 | webui | task creation ENOENT fix + project delete button | f18d6e120a82 |
| 2026-04-11 | webui | task creation works, project dir initialized, keyboard shortcut fixed | 82917adf40ea |
| 2026-04-11 | webui | task creation resilience + install.sh + guide + CRUD tests | 23c78e799575 |
| 2026-04-11 | webui | UI test findings — logo, naming, wizard, shadows, dropdown, shortcuts | 4a468d094cd7 |
| 2026-04-11 | e2e | use precise locators and handle backend-absent state | 55f34e63a0d6 |
| 2026-04-11 | webui | resolve visual mockup deviations and 10 dead-write persistence gaps | 00798cb9dd7d |
| 2026-04-11 | — | visual_compare parsing, pipeline order, compliance logging, preview hints | 7d436c53fdba |
| 2026-04-11 | build | derive branch name from session-id instead of section name | a642df423493 |
| 2026-04-11 | iterate | add design mockup references to early pipeline steps | 3ad1881b00fc |
| 2026-04-11 | iterate | add design mockup references to early pipeline steps | c8c792fd9d3d |
| 2026-04-11 | server | replace __dirname with ESM-compatible import.meta.url | 7cb6436fbc81 |
| 2026-04-11 | plan | add Design Reference blocks to section specs and batch generator | a335bc649152 |
| 2026-04-11 | build | section-aware event dedup and dashboard config fallback | e64e1bdb8cdb |
| 2026-04-10 | — | cross-plugin symlinks in cache + iterate compliance path | 1451bb06a389 |
| 2026-04-10 | — | cross-plugin symlinks in cache + iterate compliance path | b49460fb64ec |
| 2026-04-10 | — | sync shared/ directory to plugin cache in marketplace update | 495626be6af9 |
| 2026-04-10 | pipeline | add consistency fixes for Project, Plan, Design phases | cec3137fb485 |
| 2026-04-10 | design | make review viewer localStorage keys project-specific | d1d94c2dac95 |
| 2026-04-09 | compliance | add baseline failure support to test evidence report | eaa466ac893b |
| 2026-04-08 | i18n | replace German text with English in all user-facing files | 6adf34864402 |
| 2026-04-06 | compliance,dashboard | stale test status, evidence order, baseline failures | e80214fb1319 |
| 2026-04-05 | iterate | add CHANGELOG, build dashboard, auto-merge, and verification gate to finalization | e167d1fd0d31 |
| 2026-04-05 | scripts | update-marketplace.sh uses full file sync instead of version check | 67f0fe4d7c34 |
| 2026-04-04 | — | test evidence Playwright section after Full Suite Runs + config JSONL skip | 1d38cd05e414 |
| 2026-04-04 | — | add HTTPS fallback to update-marketplace.sh for SSH failures | 1359f8e5092c |
| 2026-04-04 | — | revert skill dir rename, keep install.sh security+preview fix | 105209a7e151 |
| 2026-04-04 | — | rename skill dirs to full plugin name for clean slash-command display | 8d90e9aa64d9 |
| 2026-04-03 | — | migrate all hooks.json to new Claude Code format + rename skill dirs | 1683eba7ae94 |
| 2026-04-02 | readme | remove hallucinated URL from constitution attribution | 082a4daf5664 |
| 2026-04-02 | shared | tag archived sections with split name for dashboard grouping | e71771442bf5 |
| 2026-04-02 | shared | use run_config as authoritative source for phase and split state | 519107f1746a |
| 2026-04-02 | docs | correct hook filenames, add missing security plugin and session configs | a91f437bfb4c |
| 2026-04-02 | hooks | only track tool calls in Shipwright projects | e8788174ebc7 |
| 2026-04-02 | supabase | fix migration push failures and add setup guardrails | 195f06a49a53 |
| 2026-04-01 | pipeline | stale artifacts, pipeline order, and pipeline constants | ac464712c73b |
| 2026-04-01 | plugins | add --project flag to uv run for correct dependency resolution | 025a04feb557 |
| 2026-04-01 | hooks | set SHIPWRIGHT_PROJECT_ROOT in session hooks, add test phase detection | a592b30b8448 |
| 2026-03-31 | pipeline | test completion gate, counter reset, and pipeline constants | e9b68e0dae23 |
| 2026-03-31 | pipeline | stale artifacts, pipeline order, and toolcall counter path | 0322a77d866c |
| 2026-03-30 | build,compliance | persist test results and read all splits in compliance | dca957000529 |
| 2026-03-30 | compliance | fix dashboard links, remove traceability flow and cost summary | b37b9f59c12f |
| 2026-03-30 | env | ensure .env.local is gitignored before creation | eb30a6554d80 |
| 2026-03-28 | — | unignore plugins/shipwright-build/skills/build/ directory | 39899c7ada95 |
| 2026-03-28 | compliance | read pipeline phases dynamically from run config | 45d9483ce6c6 |
| 2026-03-28 | — | add missing design phase to orchestrator pipeline in SKILL.md | d020dfe87328 |
| 2026-03-21 | — | use descriptive skill folder names to avoid slash command stuttering | 9a55e863cac8 |
| 2026-03-21 | — | revert skill folders to skills/shipwright-{name}/ (matching upstream) | a01be3c8bb13 |
| 2026-03-21 | — | use short skill names in SKILL.md frontmatter | f02346755760 |
| 2026-03-21 | — | rename skill folders for clean slash commands | 5a8d77658fab |
| 2026-03-20 | — | update README attribution to svenroth.ai | dd5de7f7d6ab |

### Features (feat) — 580 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-12-04 | layout | flip the root files into .shipwright/config in release 0.38.0 (R3-4) (#1191) | 3dea35ce3164 |
| 2026-12-04 | testkit | run harness build, collect and report moved into shared/testkit (G10a) (#1190) | 711d0fed0663 |
| 2026-12-04 | conversion | stop rules, fix-wave checker, closure and final report of a generated conversion (G9) (#1189) | fe2187d60f4b |
| 2026-12-03 | intent | recompute-equality gate and record hardening for Stop 2 (U2b-2) (#1188) | 4adae9f2ba20 |
| 2026-12-03 | conversion | extend appends the units after gate 1 to the held campaign loop (G8) (#1187) | 6a81c30df3b1 |
| 2026-12-03 | layout | close and harden the new place before it holds real files (R3-3) (#1186) | 12a8f39a1c32 |
| 2026-12-03 | layout | the writers of the moving project files create their new folder (R3-2) (#1185) | 4d99d0811cb5 |
| 2026-12-03 | conversion | gate-1 document and decisions file for a generated plugin conversion (G7) (#1184) | cbda1c136113 |
| 2026-12-03 | layout | off-by-default writer switch and the post-flip abort in the path resolver (R3-0) (#1183) | 4f4d32fe0bf6 |
| 2026-12-03 | conversion | generator init starts T0 only and holds the loop at gate 1 (G6) (#1182) | 4040dc7105b8 |
| 2026-12-03 | conversion | generic inventory, coverage, prose-pin search, break-the-prose command and weight inventory (G5) (#1181) | f6c8c1b43863 |
| 2026-12-03 | compliance | the release audit reports its failing findings without blocking the release (#1180) | eff7d63733bb |
| 2026-12-03 | conversion | plugin definition schema, validator and loader, grade and changelog-P0 fixtures (G4) (#1179) | 4be4f4b3ce50 |
| 2026-12-03 | conversion | findings disposition format, pilot FINDINGS migrated, check_findings_closed (G3) (#1178) | 8782e4c666ec |
| 2026-12-03 | iterate | review refresh reports per-review attestation state (G2) (#1177) | fcd1ad08948c |
| 2026-12-03 | migrate | migrate_root_files, the gated mover for the root files, with rollback and page (R2) (#1175) | e35f41727034 |
| 2026-12-03 | campaign | merge readiness verdict and a thin close for campaign PRs (G1) (#1176) | 5b04d54d4d2a |
| 2026-12-03 | intent | draft Shipwright intent.md, visible-text and German confirmation, run pointer (U2b; records move to U2b-2) (#1171) | 3c1e18c35f31 |
| 2026-12-02 | compliance | audit check I11 finds acceptance criteria that drift from their requirement (intent pyramid U3a) (#1165) | f8cdd0f545e8 |
| 2026-12-02 | changelog | stale trunk stops a release, audit-report no longer blocks it, merge autonomy is per call (U11) (#1162) | 5133c9a05e5b |
| 2026-12-02 | f0 | WSL hardening: cleanup of dead runs, --collect, single entry f0.py (#1159) | 874484e3365f |
| 2026-12-02 | changelog | a pending note can be marked breaking and raises the major version (U10, Q9) (#1158) | 9a977ef41330 |
| 2026-12-02 | intent | change level by code, what changed for you, F11 guard for changed confirmed elements (U2c) (#1155) | 7aa60709b802 |
| 2026-12-02 | f0 | run F0 in WSL for our own repos (maintainer tool) (#1153) | c9929f6a311a |
| 2026-12-02 | changelog | a hand release is refused while an automatic one runs; --take-over-release overrides (U9, Q3) (#1157) | fbc7537dae45 |
| 2026-12-02 | changelog | small follow-ups — no empty indexes, readable upgrade note, S12a trace, conversion check exit 2 (U8) (#1154) | c5bf655c211c |
| 2026-12-02 | changelog | the release guard reads its trunk from the run state and judges what a push really sends (U7, D89) (#1152) | 5b92e10b7e09 |
| 2026-12-01 | f0 | admit test blocks fairly and reuse CI shared partitions (#1151) | e6b20347e8e3 |
| 2026-12-01 | intent | build the confirmation question, read page and capability map by code (U2a2) (#1150) | ac601975ebdd |
| 2026-12-01 | intent | record each human confirmation of an intent.md element and check it in F11 (U2a1) (#1142) | 8096b2d25e5e |
| 2026-11-30 | f0 | select before leasing, run the run's AC tests, name skipped units; fix Windows flakes and unsafe XML parse (#1149) | c8babe963dd2 |
| 2026-11-30 | f0 | run only the test roots a change can reach; heavy runs share F0's host pool (#1147) | d87954fce0e6 |
| 2026-11-30 | ci | every test runs on each PR in parallel groups from one map (#1144) | 9c64ff58581d |
| 2026-11-29 | f0 | slow test groups run locally only when the change could break them (#1143) | 8684c43419c6 |
| 2026-11-29 | compliance | intent.md parser, Scenario paths parser and advisory audit group P (U1b) (#1139) | bebe10d3cbd0 |
| 2026-11-29 | spec | mint FR-01.23 install with a built-in setup check (U1c) (#1138) | 776cf7978e08 |
| 2026-11-29 | paths | moved config files stay trackable; the last silent gates speak up (R1d-2) (#1141) | 70f1c328ede7 |
| 2026-11-29 | changelog | a driven release waits for its PR merge and resumes at push-tag (U6, D113(7)) (#1137) | 0f533d308677 |
| 2026-11-28 | fr-table | optional Capability column, every reader tolerant (U1a) (#1133) | e8d5320110a2 |
| 2026-11-28 | run | a phase can wait for the release PR merge; the loop holds it until resume (U5) (#1136) | 0dde197a315a |
| 2026-11-28 | paths | silent-failure gates read a moving file per commit (R1d-1) (#1135) | 293dfd4000cd |
| 2026-11-28 | changelog | merge-ready picks the autonomous merge method, pins the head, stops when the base moved (U4, D110) (#1134) | b616353bc19e |
| 2026-11-28 | paths | recognisers see a moving root file in both places (R1c-3) (#1132) | 345a629787af |
| 2026-11-28 | paths | route frozen root-file names of moving files through path() (R1c-2) (#1128) | f075a5733fd1 |
| 2026-11-28 | intent | intent pyramid terms and format (U0, Stop 1) (#1130) | 2a52faed7251 |
| 2026-11-28 | changelog | push-tag proves a squash or rebase merge commit (U3, D110, D112) (#1129) | 60684406eeea |
| 2026-11-28 | paths | new-then-old lookup in path(), loud error on a broken layout (R1c-1) (#1123) | 36c56660bfc8 |
| 2026-11-28 | changelog | guard and close-phase accept a proven merge commit (U2, D110) (#1122) | cf5707fe569c |
| 2026-11-28 | changelog | root pyproject.toml and uv.lock as release manifests (U1, D111) (#1121) | 2a0dcadc517f |
| 2026-11-25 | changelog | conversion check, junit passing check, retire inventory and coverage checks (P7) (#1107) | a0ab342efe02 |
| 2026-11-24 | constitution | flaky-test NEVER rule and property/differential test guidance (#1104) | 05402f731f6c |
| 2026-11-24 | changelog | prompt-mechanics ratchet, registry, gate step and lowered bloat entry (P6) (#1103) | 21be63f97ef1 |
| 2026-11-24 | changelog | thin SKILL.md, release.py push-tag decision, pins moved, F7 prose removed (P5) (#1102) | d513d05ef106 |
| 2026-11-24 | changelog | release guard hook before push, merge and release page (P4b) (#1101) | 1dd5420beea7 |
| 2026-11-23 | changelog | release.py sync, commit-and-tag, record-event and close-phase (P4) (#1100) | 4643ac5a25ed |
| 2026-11-23 | changelog | release.py prepare and aggregate (P3) (#1099) | 2ebdc5a5a4c2 |
| 2026-11-21 | reminders | the one due answer, reminders and expired triage parks (E1b) (#1093) | cd28107be0ea |
| 2026-11-21 | reminders | reminder store and CLI (E1a) (#1092) | 6842e7f38b80 |
| 2026-11-20 | security | advisory skill-surface scan rules in the prompt-injection scanner (#1085) | dd77e0de7b4e |
| 2026-11-19 | test-tag-gate | seed the infra test catalog, show real compliance failures, document WSL2 runs (#1083) | 1ab8012ac268 |
| 2026-11-19 | test-tag-gate | infrastructure class for harness tests (covers_none) (#1082) | 15efc66cf9ed |
| 2026-11-17 | changelog | replay driver, oracle and scenarios S1-S9 with committed golden traces (P2b1) (#1078) | c286dfcaf902 |
| 2026-11-17 | changelog | golden-trace harness - scratch project, gh stub, trace recorder, freeze check (P2a) (#1077) | 74cff4851898 |
| 2026-11-17 | changelog | release-path test seams and offline release-audit proof (P1) (#1076) | b63036a970a9 |
| 2026-11-16 | reviewers | honest rendered rule wording, reviewer notes kept in the review record, runners never bypass hooks (#1072) | f0ecf30c97b9 |
| 2026-11-16 | reviewers | code reviewer checks the diff against the architecture rules, how-to-add-a-rule docs (U6) (#1069) | cd775fa3ecc3 |
| 2026-11-16 | profiles | Shipwright's own project profile shipwright-monorepo with repo-only architecture rules (U5) (#1068) | 153a45f7e380 |
| 2026-11-16 | profiles | ESLint config template for supabase-nextjs scaffolds with a real ESLint check (U3b) (#1066) | 709ee4c20a2b |
| 2026-11-16 | profiles | claude-plugin stack profile with plugin-project architecture rules and an adopt signal (U4) (#1067) | 6301464aa497 |
| 2026-11-16 | profiles | supabase-nextjs architecture rules as rule objects, lint fragments and compliant template examples (U3a) (#1065) | 3e41277676ab |
| 2026-11-16 | profiles | render a profile's architecture rules into conventions.md for new and adopted projects (U2) (#1064) | 501128bba3cd |
| 2026-11-16 | profiles | architecture rules as structured entries in stack profiles (U1) (#1063) | 6a3eec1cd07c |
| 2026-11-15 | constitution | declare per rule how it is enforced, with a drift test (#1059) | 9a64e333af16 |
| 2026-11-15 | conventions | link the skill-building rule from the agent entry points, add conventions.json and a skill-authoring checker (#1058) | def8fe6b4b9e |
| 2026-11-12 | triage | G4 closing-token audit, project-root either side, status-less append reads as triage (U2) (#1048) | be73f19983de |
| 2026-11-12 | events | warn at 150+ open event files, name both locations in A7, LF in adopt seeder (#1042) | 5c1977f7d746 |
| 2026-11-11 | events | fold old per-run event files automatically at release, in a commit of their own (#1041) | 1ddf4bbdecd9 |
| 2026-11-11 | external-review | ordered route list for the GPT reviewer leg that falls through on failure (#1040) | 51fb38671e35 |
| 2026-11-11 | external-review | opt-in signal when fewer reviewers answered than configured (#1038) | 0dd39a748ee8 |
| 2026-11-10 | events | record this repo's events one file per run (#1033) | 7b561994bcbe |
| 2026-11-10 | requirements | the gates and readers follow the AC-Move-Map so a cut criterion is not removed + added (atomic-frs U2b-prep) (#1031) | d326f024636e |
| 2026-11-09 | e2e | fork an earlier run at a phase boundary and stop after a phase (E2E fork run) (#1026) | 2fce3a9b7ad0 |
| 2026-11-09 | requirements | fr_split cuts one requirement into several with a hard conservation check (atomic-frs U2) (#1027) | f0b146aad915 |
| 2026-11-08 | requirements | scope rule "can this FR still be split" with code-found seams (atomic-frs U1) (#1025) | f42a28f5de05 |
| 2026-11-08 | iterate | check each added or changed AC against the built code, warning only (ac-at-start Q2 phase 1) (#1022) | 8a575be301da |
| 2026-11-07 | iterate | decide the acceptance criterion before the build (ac-at-start Q1) (#1014) | 856f4b7cdac2 |
| 2026-11-07 | run | autonomous runs settle five more run-23 questions by rule (#1012) | dcb9d80b3664 |
| 2026-11-07 | build | a test of delete code runs only in a temp copy (#1011) | 199e5fbccd49 |
| 2026-11-07 | events | layout sentinel, evidence refusal and merge-base CI check for mixed versions (S7) (#1008) | bf4260dc7e3e |
| 2026-11-07 | events | fold, emergency fold, quarantine and merge-base integrity check (S6) (#1007) | 955f7d7a49e7 |
| 2026-11-06 | events | architecture and convention bullets as per-run drop files (S5) (#1005) | aacc3d002c5a |
| 2026-11-06 | events | writers and finalization for the per-run drops layout, dormant behind the flag (S4) (#1004) | c44fbd965948 |
| 2026-11-06 | events | readers, aliases, classifiers and reference guard for the drops layout (S3) (#1001) | a241a2575679 |
| 2026-11-06 | events | one assembling event reader with per-file status and absence primitive (S2) (#999) | 91402c8124f6 |
| 2026-11-06 | run | autonomous runs settle six run-22 questions by rule (#998) | 0e19d5c0fe6c |
| 2026-11-06 | events | dormant per-run event drops layout, harness and replay gate (S0) (#997) | 2e122be86579 |
| 2026-11-05 | changelog | package_lock_json format for release manifest sync (#996) | e6d00b820f52 |
| 2026-11-04 | run | autonomous runs decide viewport, seed data and non-UI capabilities by rule (#994) | a8db68748b36 |
| 2026-11-04 | plan | autonomous runs resolve screen-vs-section contradictions by rule (#992) | e21aec049be6 |
| 2026-11-04 | iterate | F0.5 surface=native for Expo / React Native projects (#990) | 25cd70303eac |
| 2026-11-03 | e2e | social-engagement-baseline fixture with brief-derived checklist (#983) | b9022ff72b5b |
| 2026-11-02 | compliance | stack profiles declare their test roots (#981) | c1e391379018 |
| 2026-11-01 | plan | copy design-defined detail from the screen; correct screenshot-check prose (#968) | b8673eb7d5a5 |
| 2026-10-31 | iterate | close catalog gaps in the same PR and backfill 11 ACs (baseline-package P2) (#961) | b560a7966bf9 |
| 2026-10-31 | iterate | spec chain - plan_path on the event, plan stubs, AC/FR lookup (baseline-package P3) (#962) | 987afe519373 |
| 2026-10-31 | iterate | affected_acs declaration on runtime-touching iterates (baseline-package P1) (#959) | 23d062456cdf |
| 2026-10-30 | design | reply-board parts for the Untitled UI kit (#956) | be98cb7389db |
| 2026-10-29 | e2e | fixture variant social-engagement-real with source adapter and variant checks (#955) | a68813934638 |
| 2026-10-29 | e2e | harness and fixture for the skill-backed board app class (E6) (#948) | b1aff7c67056 |
| 2026-10-29 | compliance | BL0b broader baseline measurement on blind labels - SHADOW-ONLY (BL0b) (#946) | 4d13f8dc1144 |
| 2026-10-29 | project | Brief-package intake runs the Project content check and warns on missing kit tokens (E4) (#945) | 750e104be146 |
| 2026-10-29 | design | Brief-package screens are composed from the kit and package tokens, prose only (E3) (#944) | 11308f9372bb |
| 2026-10-28 | profiles | bundled stack profile skill-companion-app (E2) (#943) | fd2aa8a60d9e |
| 2026-10-28 | compliance | baseline touched-set library and replay over 100 merged PRs (BL0) (#940) | 8f33b58b9829 |
| 2026-10-28 | design | take the brand from a claude.ai Design System, check it against the kit contract (#938) | 8b3ba79ac59c |
| 2026-10-28 | design | Untitled UI kit, a token-only component kit with three token sets (#936) | 31434cdb8ade |
| 2026-10-26 | test | operator-started real end-to-end run through the WebUI with a screenshot report (B7) (#927) | ec88451c32b1 |
| 2026-10-26 | run | unattended answers in the gate catalog, catalog completion and autonomy consumers (B5) (#926) | c9a1742d57d1 |
| 2026-10-26 | test | blocking screenshot check compares built screens with approved mockups (B3c) (#925) | 2cbb5f63097d |
| 2026-10-26 | design | chat-first design from the Brief package (B3b) (#924) | 08ce885960d7 |
| 2026-10-26 | design | Design takes the Brief package (B3a) (#922) | d53a7ede9876 |
| 2026-10-25 | run | brief intake from a package directory and Project brief mode (B2) (#920) | ec8091a2d471 |
| 2026-10-25 | profiles | bundle a chat-first-json stack profile for chat-first apps (#919) | fd42ae7717e8 |
| 2026-10-25 | profiles | declare optional ux_shape and ui_host in the stack profile schema (#918) | 79ceee6410c7 |
| 2026-10-25 | run | skip reason, durable gate pass record and re-dispatch fencing (#909) | fa1103679454 |
| 2026-10-25 | run | enforce the phase gate by default for driven runs (campaign A5) (#907) | 0fa5084334c2 |
| 2026-10-25 | run | phase gate seam, bounded retries and v2 override (campaign A4) (#906) | 6884c0924449 |
| 2026-10-25 | profiles | custom stack profiles in the interview, docs, python guard and end-to-end test (campaign S5) (#905) | 4d445f3e424e |
| 2026-10-24 | profiles | skill prose resolves stack profiles through the resolver (campaign S4) (#902) | 3684e391dadb |
| 2026-10-24 | adopt | adopt resolves stack profiles through the resolver (campaign S3) (#903) | bbfacca9f736 |
| 2026-10-24 | run | brief package library and dry-mode harness (campaign A1) (#901) | 59e822f3dc2e |
| 2026-10-24 | profiles | Python loaders use the stack-profile resolver, no silent fallback (campaign S2) (#899) | 1caabdcc67cc |
| 2026-10-24 | profiles | stack-profile resolver, schema and CLI (campaign S1) (#897) | 2e71e28f6f59 |
| 2026-10-24 | run | phase-runner can spawn reviewers and reports review_status (#896) | 6444627bb6c8 |
| 2026-10-10 | build | external code review (6c) default-on after the internal cascade, like iterate (#884) | 2c201cf0e36d |
| 2026-10-09 | review | finish the operator-owned review gateway route (#547) (#873) | 0ae5b8bbda15 |
| 2026-10-09 | iterate | Stop hook keeps an autonomous iterate running until its PR is merged (#871) | 22e633216953 |
| 2026-10-09 | iterate | campaign runner reviews use the resolved tier; 3f-bis skips a re-review only on a git-verified attestation (#869) | c4287504cd19 |
| 2026-10-09 | compliance | git pre-commit step runs the coverage gate at the real commit (#866) | 524588ba9c87 |
| 2026-10-08 | finalization | the F0.5 surface claim is re-derived from the diff and the staged evidence (#846) | a2f491a4ac69 |
| 2026-10-08 | finalization | the requirement record is enforced on every iterate path (#845) | 4518bfdd40c5 |
| 2026-10-08 | finalization | an external review that could not run is proven, announced and queued for a re-run (#844) | ca335b790388 |
| 2026-10-08 | pr-review | switch the PR-review gate default model to Claude Haiku 5.5 (#843) | b19939fd265b |
| 2026-10-08 | f11 | stop when an added or edited test names no requirement (#841) | be69e37589b1 |
| 2026-10-08 | finalization | a small iterate with a risk flag or a diff over 100 lines answers for its code review (#842) | 8f2700352e37 |
| 2026-10-08 | finalization | review record and test ledger are enforced at every complexity (#840) | b79a573cfe84 |
| 2026-10-08 | finalization | one F11 extension point and a shared closed reason-code vocabulary (#837) | b564270d5e7f |
| 2026-10-03 | f0 | tell reused from executed results of a resumed run downstream (#834) | c010b0ea7e3e |
| 2026-10-02 | f0 | resume a red unit across invocations instead of re-running it whole (#833) | 369a26d3a7f4 |
| 2026-10-02 | review | Codex Light runs the internal architecture review and plan review at high effort (#832) | fefd4cab8f52 |
| 2026-10-02 | f0 | mirror the AC coverage ratchet gate locally (#830) | 598406a465de |
| 2026-10-01 | iterate | enforce the worktree step on Claude Code with a PreToolUse gate (#829) | d061c584776b |
| 2026-09-29 | iterate | campaign runner runs the external architecture review (#821) | 8fc8e877893c |
| 2026-09-29 | campaign | loop_claim readiness — read-only per-unit launchability for the WebUI DAG view (#822) | 07aa70e32cf9 |
| 2026-09-28 | iterate | internal architecture-review arm for /shipwright-plan and /shipwright-iterate (#813) | 940759c2c706 |
| 2026-09-26 | iterate | R6 capstone integration test for campaign-dag-scheduler (#805) | ec10ab456716 |
| 2026-09-26 | iterate | campaign-dag-scheduler R5b serial merge lane hardening (#799) | 2d45a8949e2e |
| 2026-09-25 | adopt,project | generate AGENTS.md for Codex CLI alongside CLAUDE.md (#798) | ba72bd8dd484 |
| 2026-09-24 | iterate | campaign-mode wave-based concurrent sub-iterate build (campaign-dag-scheduler R5a) (#794) | 032d1ebbf0ef |
| 2026-09-23 | iterate | concurrent state mechanics — state machine, fencing, atomic claim (campaign-dag-scheduler R4) (#790) | ba65b33b4842 |
| 2026-09-23 | iterate | Codex first-eligible-call PreToolUse gate (M3, R2) (#792) | 8adb23ec1a7d |
| 2026-09-23 | review | route external-review driver selection through Codextender mode (#791) | 46d43188273d |
| 2026-09-22 | codex | config-layer Codex hooks sync via launcher scripts (R1b) (#786) | 42e45008dbd9 |
| 2026-09-22 | iterate | per-unit campaign worktree identity, path-safety, and lease heartbeat (campaign-dag-scheduler R2) (#784) | 777bfbe5e6c9 |
| 2026-09-22 | iterate | add depends_on dependency-graph schema for campaign sub-iterates (#783) | b826c7d1ae93 |
| 2026-09-21 | codex | plugin bundle + canonical plugin-root contract (#781) | b873968ef2f8 |
| 2026-09-19 | shared | session-scoped Codex reviewer model override (#772) | 8de60d898b62 |
| 2026-09-18 | shared | configurable Codex reviewer-identity axis; add fable to Claude TIERS (#771) | 3d5ac26651cd |
| 2026-09-18 | shared | Codex CLI as a fallback transport for the internal review cascade (#770) | 7f85b19bb7fc |
| 2026-09-17 | external-review | add opus reviewer identity and required --driver flag (#769) | b845591bed80 |
| 2026-09-16 | shipwright-deploy | coded release entry point mechanises FR-01.08 AC02/AC05 (#768) | 2c0bffdf9952 |
| 2026-09-16 | deploy,changelog | mechanise FR-01.08/FR-01.09 checks, downgrade 1 no-oracle line (req3-06 e4) (#758) | 3c88b32079b2 |
| 2026-09-12 | test,security | mechanise FR-01.06/FR-01.07 checks, downgrade 4 no-oracle lines (req3-06 e3) (#748) | 0e55f9d32d76 |
| 2026-09-12 | iterate | wire promote_required_layers.py into worktree setup (#725) | af64b8981032 |
| 2026-09-12 | security | add local PR-review preflight (--base/--diff-file) (#749) | 655c32c06ed5 |
| 2026-09-12 | project | mechanise 9 FR-01.02/FR-01.16 project + elicitation checks (#729) | c411c36ad7af |
| 2026-09-11 | compliance | M7 rewritability advisory check + bundled P3.7 test-body-suspects check (p3.8) (#718) | 59b95261d48a |
| 2026-09-11 | plan,design | mechanise 18 flagged FR-01.03/FR-01.04 checks with tests (#726) | b6af39e2811d |
| 2026-09-10 | compliance | keystone AC gate's post-merge detective arm (ruling Q5) (#716) | ef8e0357ddd2 |
| 2026-09-10 | compliance | P3.7 feeder AC-binding gates (ratchet + orphan-binding hard check) (#711) | 3da41105c489 |
| 2026-09-10 | compliance | keystone AC gate — a changed criterion must have re-run its tests green (P3.6) (#702) | 7d57df67c184 |
| 2026-09-10 | run | retarget v1 update_step onto phase_tasks[], drop write-once fields (#706) | 9c445b7f85ce |
| 2026-09-10 | project | write CONTEXT.md domain glossary as terms are sharpened (P4.1) (#699) | c80ef34047dd |
| 2026-09-10 | iterate | migrate design/compliance verifiers + config converter to phase_tasks[] (P4.04 s4) (#704) | feb6ebf0f7e3 |
| 2026-09-10 | iterate | migrate state.py + build dashboard + 2 hooks to phase_tasks[] (P4.04 s3) (#703) | a9ffdf11a719 |
| 2026-09-09 | adopt | seed phase_tasks[] entries marked established-at-adoption (P4.04 s2) (#700) | 5d76efcd498c |
| 2026-09-09 | compliance | bind per-FR Layers promotion to CI execution evidence (P3.5 restart) (#693) | 0348b8871086 |
| 2026-09-09 | compliance | dashboard phase strip reads phase_tasks[] instead of write-once fields (P4.04 s1) (#697) | 4d88b57f1af4 |
| 2026-09-09 | iterate | halt PR delivery on a non-converging PR-review loop (exit 8) (#696) | 106c01c69986 |
| 2026-09-09 | compliance | add unforgeable CI-provenance attestation for traceability manifests (P3.4c) | 093162664cd3 |
| 2026-09-08 | compliance | wire AC-identity mint + tagging backfill into spec.md (P3.4) (#689) | 545a4f32043b |
| 2026-09-07 | compliance | F11 binding-completeness gate + ledger/(E)-bullet reconciliation (P3.3) (#687) | 263c9197e642 |
| 2026-09-07 | compliance | AC-scoped @covers tag grammar + test-traceability manifest v4 (P3.2) (#686) | c0d1b38be277 |
| 2026-09-07 | compliance | mint/read tool-assigned per-criterion AC ids (P3.1) (#683) | 39562119357b |
| 2026-09-06 | compliance | add diff-scoped FR-row hygiene gate + I7/I8 checks (#679) | 985c5853d267 |
| 2026-09-03 | external-review | add Codex CLI as a second, config-driven GPT review-leg path (#672) | 07d42df65510 |
| 2026-08-27 | changelog | publish a condensed GitHub Release page for each tagged release (#657) | 8255aca2f148 |
| 2026-08-26 | compliance | add CI gate to regenerate and compare test-traceability.json (#654) | 3d5ae1c5ac9e |
| 2026-08-12 | changelog | sync published-package manifest versions at release (#633) | a81cd8004a67 |
| 2026-08-10 | triage | add machine-callable transitions (#631) | c9ce4ee1dd5a |
| 2026-08-09 | triage | expose pending amend delivery (#616) | 083d4c56f296 |
| 2026-08-08 | triage | add an amend event to correct a card in place (#609) | 569005eb6b02 |
| 2026-08-08 | shipwright-plan,shipwright-iterate | make the plan-reviewer's model configurable via a plan_review role (#606) | 74c97dbf5897 |
| 2026-08-08 | compliance | track decision-drops across worktree, template, and webui (#605) | b7615e640fef |
| 2026-08-08 | shipwright-plan | wire opus-plan-reviewer into Step 5 as a mandatory internal review (#601) | c2da189bc597 |
| 2026-08-08 | compliance | index decision_log.md and the decision-drops folder (#596) | 5987c47a7a3d |
| 2026-08-08 | iterate,build | resolve and record per-role model tiers for spawned subagents (#599) | fc69ddeb566a |
| 2026-08-07 | iterate | measure real per-token session cost from the transcript (#591) | 2983e553253d |
| 2026-08-07 | iterate-timings | decompose the test phase into attempts and per-unit spans (#590) | d507f4dd508e |
| 2026-08-06 | review | ask whether a change should be built at all, not just whether its plan is sound (#582) | 37572d7d687c |
| 2026-08-06 | adopt | onboarding stamps the evidence it seeds, and says it will age (#584) | 207ba7f449c5 |
| 2026-08-06 | ci | run the shared/ test suite on Windows so gated tests stop always skipping (#571) | 6efc73d68e03 |
| 2026-08-06 | security | ratchet inline nosemgrep suppressions instead of registering them (#573) | a9d601008144 |
| 2026-08-06 | iterate | wire verify_local.py into F0 and the required-checks producer into SessionStart (#574) | c732d4a72f9e |
| 2026-08-05 | shared | add operator-owned gateway route to external LLM review (#572) | 909b858d9a50 |
| 2026-08-05 | scripts | join the cross-plugin mirror to the cache drift check (#567) | 6972d2d47e99 |
| 2026-08-05 | iterate | add hierarchical wall-clock timing attribution (#551) | d6b2124a3843 |
| 2026-08-04 | review | route DeepSeek through verified ZDR providers (#548) | 2d940d998a9b |
| 2026-08-04 | iterate | bound event history context (#545) | 64720a0f8abd |
| 2026-08-04 | iterate | share F0 host resource budget (#544) | fd49aded3c68 |
| 2026-08-03 | triage | complete defer lifecycle (#539) | 8d3d08d0dde3 |
| 2026-08-03 | compliance | deduplicate unchanged grade snapshots (#537) | c91080327460 |
| 2026-08-03 | iterate | enforce local F0 diff coverage (#536) | aff197724d2c |
| 2026-08-02 | iterate | the Stage-1 spec review becomes a first-class row, and 65 old records stay readable (#515) | bfa6caa480a0 |
| 2026-08-01 | ci | the three gates that only ever ran in CI now run before the push (#525) | 3f1bb3192693 |
| 2026-07-31 | compliance | the evidence documents ship at release, not frozen on main (#512) | 95f390781a5d |
| 2026-07-29 | iterate | a red shared branch names the commit that broke it (#497) | 24a56158f38a |
| 2026-07-28 | review | the review cascade is a standing request; workflows still ask (#496) | bbdd2ada8f36 |
| 2026-07-28 | security | the coverage manifest decides, instead of being reported (Part 2 of 2) (#486) | d373ac400920 |
| 2026-07-27 | build | stop on a mockup-vs-section contradiction; allow a recorded shared touch (3/3) (#465) | ea2ad4bfab15 |
| 2026-07-27 | design | a feedback round declares what it changed about the requirements (2/3) (#464) | 4da3f66526b5 |
| 2026-07-27 | iterate | a branch may not quietly revert work that merged while it was open (#477) | 5b351ed4491d |
| 2026-07-27 | security | a scan records what it did not check (part 1/2) (#455) | 8154e1bcaf2b |
| 2026-07-27 | test | per-journey coverage, durable warning follow-ups, retry-passes (FR-01.06) (#446) | fbf93d01b55b |
| 2026-07-27 | shared | the requirement-impact declaration, one mechanism for two phases (#463) | 26dfefa7286e |
| 2026-07-27 | adopt | what the codebase arrived with is recorded as inherited (2/2) (#460) | 97b9878ed5b2 |
| 2026-07-27 | adopt | the derived requirements catalogue announces itself (1/2) (#454) | d02f97141669 |
| 2026-07-27 | iterate | name the blocker instead of reporting a weaker signal (#459) | 0e7e2b74a6ac |
| 2026-07-27 | plan | the Step-9 gates stop being instructions (#458) | d03bdb12f05c |
| 2026-07-27 | compliance | evidence documents disclose when the cross-check last ran (#443) | d769da83a84b |
| 2026-07-27 | plan | let a section name what it presupposes, so the order can be checked (#457) | 8a93f586a126 |
| 2026-07-27 | plan | record which way each reviewer came down, and notice disagreement (#456) | d30ee9688d16 |
| 2026-07-27 | shared | one reader for the accepted-baseline failures list (FR-01.06) (#453) | f918954ffcdf |
| 2026-07-27 | iterate | the F0 race warning becomes a tracked follow-up that outlives the run (#439) | ed0b0a346a12 |
| 2026-07-27 | compliance | produced artifacts name the state they describe (FR-01.10) (#448) | e869a02b60fb |
| 2026-07-27 | triage | defer from the terminal; cap the failing-check detail (#444) | 631e08055ebc |
| 2026-07-27 | project | give requirements a size rule, and stop the templates contradicting the basis rule (#442) | af72103d0e7a |
| 2026-07-27 | spec | REQ-3 Phase 2 — every requirement now states what it guarantees (#436) | 28491e1c9631 |
| 2026-07-23 | shared | shared requirement-elicitation method + FR-01.16 (REQ-3 Phase 1) (#431) | 601fafe55276 |
| 2026-07-23 | compliance | track skipped tests as a first-class field; key D4 on genuine failures (FR-01.10) (#430) | 355681bdcd4e |
| 2026-07-23 | iterate | record what every review pass found, per run (FR-01.11) (#428) | 578370ca2e9b |
| 2026-07-20 | iterate | extend the CI supply-chain ack gate to shipped CI templates (#417) | c6975f4e612c |
| 2026-07-20 | traceability | answer "which changes touched this requirement" from the event log (campaign S7) (#415) | 18905d576514 |
| 2026-07-19 | templates | ship the action-pinning posture RULE to adopters, gated both ways (#407) | e336197ca8e9 |
| 2026-07-19 | compliance | converge accepted risks onto the code-scanning surface (#406) | de9cd073b991 |
| 2026-07-18 | compliance | scanner-agnostic accepted-risk register, gated both directions (#404) | 4a948378b207 |
| 2026-07-18 | iterate | CI supply-chain risk flag with a recorded-acknowledgement gate (#401) | 7c303a8b3410 |
| 2026-07-18 | traceability | resolve tagged FR ids through the spec FR-Fold-Map (#397) | 4fe2d680ae1e |
| 2026-07-18 | fr-authoring | plain-language capability-level FR rules + advisory hygiene audit (#395) | 29d09188e1dd |
| 2026-07-17 | agent-docs | canonical run_id changelog anchor + shape gate; kill aggregator ADR dup (#391) | 00174d952230 |
| 2026-07-17 | traceability | backfill 189 plugin/shared @FR tags + config-aware TT5 gate (STEP 1) (#390) | a419ce461f8c |
| 2026-07-16 | compliance | config-driven test_roots for the test_links collector (#387) | 853a45217dc6 |
| 2026-07-16 | adopt | establish the requirement->test traceability baseline at onboarding (TT7) (#385) | a85c22cdbad6 |
| 2026-07-16 | traceability | shared backfill_test_links engine — map existing tests to FRs (TT6) (#384) | 0edb3dbcab46 |
| 2026-07-16 | iterate | enforcing F11 traceability gates — removal→orphan + change→cross-layer (TT5) (#383) | 0cec0f8e15b8 |
| 2026-07-16 | iterate | TS/JS silent-skip ban + quarantine-with-expiry hygiene gate (traceability TT4) (#382) | 2c70a4ba6653 |
| 2026-07-16 | compliance | layer-aware RTM + D-orphan/D-layer detectives + D1 hardening (traceability TT2) (#381) | 61646d3bd22f |
| 2026-07-16 | traceability | declare required_layers per FR + adopt surface-inference (TT3) (#380) | bbb19a1e7123 |
| 2026-07-16 | compliance | per-test execution-evidence reader -> execution-backed coverage (TT-EV) (#379) | 188af9ad5bbe |
| 2026-07-16 | compliance | test_links collector + test-traceability manifest + @FR tag convention (TT1) (#378) | c8767470fada |
| 2026-07-15 | traceability | freeze requirement->test contracts + panel-verified harness (P1) (#377) | e74d8090758e |
| 2026-07-15 | iterate | bundle the finalize F1/F3/F4/F5c/F5b LLM round-trips (#374) | d36f61dcf464 |
| 2026-07-14 | grade,adopt | version the two artifacts the Command Center renders, and anchor the bump gate in git (#368) | 9def63904619 |
| 2026-07-11 | iterate | fold per-phase durations into work_completed for the WebUI Iterate-Rail (M-Pre-1 iterate half) (#363) | a710b4167114 |
| 2026-07-11 | iterate | adopt brief-intake reuse + plain-language banner bank (B5) (#361) | 64f197ba0015 |
| 2026-07-11 | run | accept a pre-filled WebUI-wizard brief, ask only what's missing (K2c) (#360) | 0e55235aebf0 |
| 2026-07-11 | compliance | grade_snapshot event per Control-Grade regen for the WebUI grade trend (M-Pre-3) (#359) | 16b1da8888bd |
| 2026-07-11 | iterate | persist session plan as gitignored <run_id>.plan.json for the WebUI Plan-Card (#358) | 4c26a0debd2c |
| 2026-07-11 | run | emit phase_started + paired phase_completed at pipeline phase entry/exit (M-Pre-1) (#357) | a087173639e5 |
| 2026-07-10 | iterate | CLAUDE.md keep-it-lean rule + 30-line net-growth gate (#356) | 5b4bd3002805 |
| 2026-07-08 | run | single-session is the default + sole pipeline mode; deprecate multi-session (SS8) (#353) | 78603ae28f50 |
| 2026-07-08 | run | single-session resumability, recovery & observability (SS5) (#349) | abfb485bfb75 |
| 2026-07-07 | grade | public github.com URL defaults to network enrichment (#346) | 53cde056e42c |
| 2026-07-07 | run | phase-runner subagent + guaranteed artifact persistence + section-writer fix (SS4) (#345) | 9f06a01f045e |
| 2026-07-07 | run | single-session orchestrator loop + lifecycle integration + strict-stop (SS3) (#343) | 0e6f5186152d |
| 2026-07-07 | run | non-interactive phase-gate mode + gate catalog (SS2) (#342) | 8a7415384b72 |
| 2026-07-07 | run | scaffold single-session pipeline mode + phase-runner contracts (SS1) (#339) | 1f1ffedfb378 |
| 2026-07-07 | adopt | scaffold a warn-only diff-coverage gate into the vitest CI templates (#335) | 9b06a388e6f5 |
| 2026-07-06 | grade | empirical calibration suite — SHA-pinned real-OSS record/replay launch gate (G5) (#327) | b8d1b9a2eb74 |
| 2026-07-05 | coverage | diff-coverage feeds Control-Grade Test-Health (WARN, Phase 3) (#322) | 0532d4db632f |
| 2026-07-05 | grade | audience-facing plain-language report redesign (#320) | dba3daf56f28 |
| 2026-07-04 | coverage | monorepo diff-coverage combine + light W4 (Phase 2) (#318) | 5e9e502b223e |
| 2026-07-04 | grade | authoritative wiring + URL clone-and-grade + plugin registration (G4) (#319) | 04ae79af8ac5 |
| 2026-07-04 | grade | self-contained HTML report + hardened terminal card (G3) (#315) | 37374361d7d0 |
| 2026-07-04 | grade | security, deps, size + gh test-health signals (G2) (#312) | 440bfd1776f6 |
| 2026-07-04 | compliance | measure diff-coverage on the shared tier (roadmap Phase 1) (#310) | 635c2119f9c3 |
| 2026-07-04 | grade | cold-repo signal projector - shipwright-grade plugin (G1) (#311) | 6b4b60d32e6c |
| 2026-06-30 | compliance | honesty gate for the Control Grade + native Scorecard (#296) | 09b5a59f324a |
| 2026-06-30 | compliance | navigable test-evidence + traceability artifacts; plain-language Event labels (#294) | 7d8c9f6220bb |
| 2026-06-28 | compliance | AR-10 SARIF-ingestion fallback so adopted repos light the Security dimension (#291) | 27e1251be0b8 |
| 2026-06-28 | compliance | plain-language, open-standard-only Control-Grade anchors + dimensions guide (#289) | 9a4dbec16894 |
| 2026-06-28 | compliance | ingest CI security posture into the dashboard + light the Control-Grade Security dimension (AR-10) (#285) | 15a0af09fb55 |
| 2026-06-28 | compliance | RTM "Reconciled?" column + readability reuse the BP-2 grade helper (cc3/AR-05) (#284) | fb95a4765ef0 |
| 2026-06-28 | compliance | per-FR fr_impact map lights the Control-Grade reconciliation dimension (cc2/BP-2) (#283) | 9941383afecf |
| 2026-06-28 | compliance | BP-1 FR-mapping — credit satisfied no-FR, behavior-aware gate, traced-% metric (#280) | eb7bf10bf297 |
| 2026-06-28 | compliance | Control Grade verdict block + latest-full-suite + inline audit (AR-01/02/03) (#277) | fdab00716d26 |
| 2026-06-22 | security | add a Trivy accepted-risk register (.trivyignore.yaml) and accept the OTel medium (#273) | 64aef0de33b7 |
| 2026-06-14 | iterate | repo-agnostic agent-doc entry-budget gate + doc cleanup (#252) | c7ec0a62e892 |
| 2026-06-13 | iterate | behavior-preserving Simplify sub-mode + snapshot/verify gate (OS1/P3.2) (#238) | 561bf5a70640 |
| 2026-06-13 | adopt | scaffold profile-aware CodeQL + AUTOMERGE_SETUP for brownfield automerge-readiness (#227) | 279d7d6da5ef |
| 2026-06-12 | bloat | reducibility reviewer — LOC becomes a router, not the verdict (#222) | 13aa780d02aa |
| 2026-06-12 | iterate | cross_component risk flag + non-dodgeable integration-coverage gate (#218) | bf8cd8dd171f |
| 2026-06-12 | iterate | F11 Delivery-Watch — delivered = merged + green (no shoot-and-forget) (#214) | aeb8932746e2 |
| 2026-06-12 | iterate | compact agent-doc entries + impact-aware routing SSoT (#206) | 7643bad51c5f |
| 2026-06-11 | iterate | arm GitHub-native auto-merge in F11 for iterate/* PRs (B4.5 Phase 3) (#197) | 5beaa92f4b37 |
| 2026-06-11 | security | Tier-3 PR review via OpenRouter (B4.5 Phase 2) (#193) | b61e4011bcad |
| 2026-06-11 | triage | gh-pr-ci producer — failed hard-gates on open PRs → triage (B4.5 loop-closing) (#191) | f9cf3624c49a |
| 2026-06-11 | iterate | per-tree campaign status.json — F5b finalize wiring + scoped churn resolver | 57025c9b5d2a |
| 2026-06-10 | iterate | project campaign status from the event log (campaign S2) | 7d3b48d73ed1 |
| 2026-06-10 | iterate | campaign sub-iterates self-identify via event extras stamp | efa1dcfc3a5e |
| 2026-06-10 | iterate | history-calibrated complexity prior + cross-domain scope vocabulary | 9309f0b03c98 |
| 2026-06-10 | triage | add `triage_cli.py list --json` contract for the WebUI live-view | 2198a496c4f4 |
| 2026-06-08 | triage | propagate outbox gitignore to adopted repos (adopt + iterate self-heal) + docs | 8a0df7927e6d |
| 2026-06-08 | triage | sweep outbox into PR branch + abandoned-branch-safe GC; drop integrate_main reconcile | a728156f713c |
| 2026-06-08 | triage | gitignored per-tree outbox + reroute background producers + union reader | a7a0209395b6 |
| 2026-06-08 | churn | scaffold append-log union merge driver into managed repos | 368a2d7e34c9 |
| 2026-06-07 | compliance | A5.6 a5_phase_b_activated opt-in for deliberate Phase B | b382234c277f |
| 2026-06-07 | iterate | campaign_init --expands-triage / --from-triage (promote a triage item to a campaign anchor) (#162) | 0e924eddcc44 |
| 2026-06-05 | triage | merge-safety + leak-guard exemption for tracked triage.jsonl (C2) | d864828427a6 |
| 2026-06-05 | triage | git-track .shipwright/triage.jsonl — gitignore negation + scaffolder self-heal (C1) | 17af03c0e70b |
| 2026-06-05 | triage | machine-churn-only GC tool for the dismissed pile | bad895af4403 |
| 2026-06-05 | compliance | A5.8 behaviorally probes the deployed critical-gate | 387e1da8bae3 |
| 2026-06-03 | iterate | producer-owned campaign lifecycle status (draft->active->complete) | 3afe1fba71b1 |
| 2026-06-01 | triage | ingest prompt_risks.json as a gh-prompt producer source | fef7f67451ff |
| 2026-05-31 | iterate | add fail-closed Test Completeness Ledger gate | bde2812d0525 |
| 2026-05-30 | build,iterate | spec-reviewer + doubt-reviewer cascade in build Step 6 (trg-7c6137ed) | f93c273cc7ee |
| 2026-05-30 | compliance | auto emit/dismiss compliance triage on Stop with full-coverage gate | 9b31ce2956c2 |
| 2026-05-29 | iterate,project | reintegrate SP3 + OS2 after Campaign B | a4cb2a306fab |
| 2026-05-29 | hooks | add using-shipwright SessionStart bootstrap + plugin-cache Stop wave (P4.1) | e7888704a598 |
| 2026-05-25 | bloat | Campaign A.defense — pre-commit + CI + ADR template + glossary | ac02d7b24cf5 |
| 2026-05-25 | compliance | Campaign A.review — bloat reviewer prompts + Group H audit | 723c8afffa27 |
| 2026-05-25 | bloat | Loop-Gate (Campaign A.foundation — A1+A2+A3) | bfd4e63e4440 |
| 2026-05-24 | compliance | collapse SBOM triage items by common undeclared-signature | 6be7aaebaa60 |
| 2026-05-23 | compliance | extend snapshot producers to adopt + security | 96bbcfef1b77 |
| 2026-05-21 | compliance | empirical-verification follow-ups (B.4 producer + B.3 synthesis + path-canon) (#65) | 46d674542dc4 |
| 2026-05-21 | scripts | plugin-cache vs repo drift check (C.3) (#62) | 02eb08a6fdbb |
| 2026-05-21 | compliance | doc-hygiene audit detectors F4-F7 (C.2) (#61) | 9008cf4b6d0b |
| 2026-05-21 | record_event | hard-enforce FR-or-change-type gate at finalize (C.1) (#60) | 388fa55051b4 |
| 2026-05-21 | compliance | RTM ↔ Triage deep-link + Coverage Summary rewrite (B.4) (#59) | 48024b1684fa |
| 2026-05-21 | compliance | test-evidence Layer column + per-layer FAIL triage (B.3) (#58) | ccb2b987e77b |
| 2026-05-21 | compliance | SBOM undeclared-license triage producer (B.2) (#57) | 47ab03d033de |
| 2026-05-21 | compliance | mode-aware dashboard + Why-warn column + Triage open (B.1) (#53) | c24dd6eeb482 |
| 2026-05-21 | triage | producer contract schema + RTM-link fields + inbox polish (Iterate B0) (#52) | f2aaf89cfea2 |
| 2026-05-21 | handoff | 4-stage session-id fallback chain (Iterate A.4) (#50) | 822f5fae9f45 |
| 2026-05-21 | adr | hard-reject ADR field overflow + spec_ref + INDEX.md (A.3) (#49) | 9addb9a3b404 |
| 2026-05-21 | adopt | Mermaid architecture diagram + drift-sync marker (Iterate A.1) (#48) | 32448078c4cd |
| 2026-05-21 | compliance | SBOM lockfile + importlib.metadata + workspace-aware (Phase 0f) (#47) | 932e0d221ea1 |
| 2026-05-21 | triage | ingest shipwright-security artifact as gh-security action-unit (Iterate C) | 6f5dd5f23a1d |
| 2026-05-20 | triage | redesign Triage Inbox as launch-surface (action-units + launchPayload + CLI) | 7b67acf60d70 |
| 2026-05-19 | triage | import GitHub findings into the triage inbox | ff51a8cc80f1 |
| 2026-05-16 | spec | backfill FR-01.14 (Triage Inbox) + link 7 historical feature events | 805d268a9dc3 |
| 2026-05-16 | iterate | enforce spec-impact classification on every feature/change iterate | 5544ea3b6e38 |
| 2026-05-16 | iterate | unconditional worktree isolation for /shipwright-iterate | 42e65d7e0032 |
| 2026-05-14 | triage | producers iterate 2 — security + performance + F0.5 + drift wiring | aab9bd7dafb7 |
| 2026-05-11 | triage | promote CLI for non-webui repos (AC-7) | 7f131f9d940d |
| 2026-05-11 | triage | adopt-time scaffolder + Step E.16 in adopt skill (AC-6) | 719790d3e777 |
| 2026-05-11 | triage | emit Compliance audit findings to triage + auto-dismiss (AC-5) | d5b26710dfd9 |
| 2026-05-11 | triage | emit Phase-Quality Tier-1 FAILs to triage inbox (AC-4) | e78bb6b1179b |
| 2026-05-11 | triage | wire aggregate_triage Stop-hook (AC-3) | ca3b2b27849c |
| 2026-05-11 | triage | add aggregator + markdown renderer (AC-2) | d4c155162611 |
| 2026-05-11 | triage | add storage API + mapping helpers + drift tests (AC-1, AC-8) | 3a3b9a9edca8 |
| 2026-05-11 | adopt | scaffold profile-aware CI + Claude-Review workflows with cross-platform matrix default | 17feb1c05af4 |
| 2026-05-06 | iterate | add F0.5 surface_verification audit to iterate_checks | 17c8f9f945db |
| 2026-05-06 | iterate | add surface_verification.py F0.5 orchestrator | fb70a460e262 |
| 2026-05-04 | iterate | runner contract mandates reviews (ADR-029) | f6a14fc7fcc7 |
| 2026-05-03 | test | boundary coverage report (ADR-027) | 216f8b3f5f2b |
| 2026-05-03 | iterate | multi-session discipline (ADR-026) | 41cef18d6171 |
| 2026-05-03 | iterate | confidence calibration phase (ADR-025) | f27376626fda |
| 2026-05-03 | iterate | boundary tests foundation (ADR-024) | ba9874506700 |
| 2026-05-03 | adopt | scaffold .env.local with profile + framework keys (ADR-021) | 995300862e93 |
| 2026-05-02 | adopt | expand CLAUDE.md "Ongoing Changes" with iterate-workflow bullets | 8da26f338b05 |
| 2026-05-01 | compliance | add Group A5 — CI security workflow integrity audit | 66fc9ac1ed9d |
| 2026-05-01 | compliance | wire Group E + G + tuning (plan v7 Steps 7+8+13) | 423f7021bb4c |
| 2026-05-01 | compliance | wire Group B (config + event-log coherence) (plan v7 Step 5) | 0eb62a062f87 |
| 2026-05-01 | adopt | scaffold dormant security workflow into adopted repos | 3eff53b82dcc |
| 2026-05-01 | shared | add dormant security-workflow template + drift test | d7a413cc4f9c |
| 2026-05-01 | shared | add security-workflow convention lock module + pyyaml deps | d7958b43e264 |
| 2026-05-01 | compliance | wire Group A + Group D detective audits (plan v7 Step 4) | 40c1807218e0 |
| 2026-05-01 | test | add performance budgets (lighthouse + bundle-size) | 05dc2c09e72b |
| 2026-04-30 | adopt | visual-guidelines schema alignment + harvest existing knowledge | e273104f6c2b |
| 2026-04-26 | shared | artifact-relocation drift safety net (Sub-Iterate A of 7) | ad62e15c507f |
| 2026-04-26 | deploy | post-apply migration verification + two-phase pattern | e9433e5c0980 |
| 2026-04-26 | adopt | visual frontend documentation (Tier 5, new scope) | 76b669457993 |
| 2026-04-26 | templates,build,adopt | Vite DX templates for generated apps | 02e2d111cb0d |
| 2026-04-26 | security,ci | SARIF translator + dormant CI hardening (Iterate 2 of 2) | 4e679247707e |
| 2026-04-25 | security,run | persist reports + iterate handoff + decouple orchestrator | 8b06dc2a312f |
| 2026-04-25 | shared,build,iterate | add --mode code to external_review.py (Iterate B of A→B) | b386bbea203e |
| 2026-04-25 | run | F6 — integration tests, ADR-001, and docs for multi-session pipeline | 1bdf76c13661 |
| 2026-04-25 | run | F5 — Step 0 phase-session context recovery preamble in 8 phase skills | 5f9988abbb59 |
| 2026-04-25 | run | F4 — master skill rewrite to spec-and-stop coordinator | e0dad2694fe5 |
| 2026-04-25 | run | F3b — wire phase-session hooks live in all 9 plugins | 812e625230dd |
| 2026-04-25 | run | F3a — phase-session hook infrastructure (gated, not yet wired) | e63f435fc952 |
| 2026-04-25 | run | F2 — phase-task lifecycle subcommands with CAS + ownership | 2a89d1490209 |
| 2026-04-25 | run | F1 — v2 schema + phase state machine for multi-session pipeline | b58069a8fe55 |
| 2026-04-25 | adopt | multi-service dev-server support — v0.5.0 | aa228db59595 |
| 2026-04-24 | shared | list_iterate_branches — git-based classifier for iterate/* branches | 8e4f612d4839 |
| 2026-04-24 | webui,project | cross-repo contract versioning for run-config + actions + profiles | 879777263e6c |
| 2026-04-23 | iterate+changelog | iterate_history file-per-iterate + CHANGELOG-unreleased.d drop pattern | 1ff0bdf32046 |
| 2026-04-23 | webui | task-list-unified — VS Code-style task list for TodoWrite + TaskCreate + TaskUpdate | f057d459a81a |
| 2026-04-23 | webui | port-env-support — PORT/VITE_PORT for parallel dev-server stacks | 76f38a60b831 |
| 2026-04-23 | plugins | parallel-worktree-conventions — embed in iterate/build/changelog SKILLs + docs | 9bb88a2e6b84 |
| 2026-04-23 | webui | chat-rendering-polish — align BubbleTranscript with bubble-states.html mockup (6 ACs) | dceb98c8c874 |
| 2026-04-23 | webui | adopt-phase — expose /shipwright-adopt via New Task dropdown | 36b0cef9399a |
| 2026-04-22 | webui | iterate 3 — design overhaul, project-task wiring, configurable actions, 3-pane TaskDetail | 3306c37c65c9 |
| 2026-04-21 | build,iterate | make Browser Verify mandatory on frontend diff | e1b4f5093779 |
| 2026-04-20 | phase-quality | monorepo auto-descent guard for audit + injection | ddf75526d587 |
| 2026-04-20 | webui | iterate 2.3 — TaskBoard + Inbox UX + coverage gaps | 202aeceac8ba |
| 2026-04-20 | shared | Phase-Quality integration for adopt + Playwright route crawler | e5e92af3043d |
| 2026-04-20 | adopt | scaffold shipwright-adopt plugin for brownfield onboarding | acb793e2cf18 |
| 2026-04-19 | webui | iterate 2.2b — bubble layout + virtualization + auto-scroll | d4dc787c7095 |
| 2026-04-19 | webui | iterate 2.2a — markdown rendering + parser hardening | ef4c87e43b54 |
| 2026-04-19 | webui | iterate 2.1 — launch-command --name flag + title rename | 6741cb03c893 |
| 2026-04-19 | compliance | Steps 9 + 10 — audit report rendering + SKILL.md content swap | b60b90b8e533 |
| 2026-04-19 | compliance | Step 6 Groups C + F (preventive re-runs) + path-collision fix | ed4a2639594b |
| 2026-04-19 | compliance | Step 3 detective-audit skeleton + version gate | c4532b8e771b |
| 2026-04-19 | compliance | Step 2 staleness infrastructure (audit_staleness + --check) | d86bd0cf8308 |
| 2026-04-19 | webui | external-launch pivot (Plan D'' variant a, Sub-iterates 0-2) | 043d6415f78e |
| 2026-04-19 | phase-quality | flip SessionStart-Injection default ON, cap 3→5 | 3689d0b379f1 |
| 2026-04-18 | phase-quality | Spec-checks S1-S10 + SessionStart-Inject + Orchestrator-Gate (PR 4/4) | acec516c30be |
| 2026-04-18 | phase-quality | Infrastructure/Traceability/Quality validators I1-I4/T1-T2/Q1-Q2 (PR 3/4) | 6a5caf5d0670 |
| 2026-04-18 | phase-quality | Workflow-category validators W1-W7/Sec1-Sec2/Cmp1-Cmp2/D1-D2 (PR 2/4) | af103d33687e |
| 2026-04-18 | phase-quality | Stop-hook audit infrastructure + Canon C1-C5 (PR 1/4) | c9516f8fd327 |
| 2026-04-18 | webui/chat | sub-iterate B — AUQ as first-class tool UI + stall instrumentation | e6435af8ba61 |
| 2026-04-18 | webui/chat-rendering | sub-iterate 0 — contract foundation | 3bfdc14b12b7 |
| 2026-04-17 | iterate14.12 | mid-task model switching + settings.defaultMode wins over localStorage | 3fdecb329618 |
| 2026-04-16 | iterate14.11 | task detail header pause indicator + resume button | fbcb224ae97a |
| 2026-04-16 | iterate14.9 | bug fixes + opus 7 + auto mode | cfea7550b2fc |
| 2026-04-16 | autonomous-loops | phase 2 complete — iterate campaign mode | bff4c1907e44 |
| 2026-04-16 | autonomous-loops | phase 1 complete — build section loop | ee710ce09aa8 |
| 2026-04-16 | iterate14.8,shared | auto-finalization + subdirectory root fix + canon C2 | 3f4f25c3cb0e |
| 2026-04-16 | iterate14.8.3 | chat composer stop + modelselector redesign + rest hydration | c974bdeed7fb |
| 2026-04-16 | iterate14.8.2 | settings defaults + project color + deep-link | e444aa560bc7 |
| 2026-04-15 | iterate14.7.2 | multi-project kanban with colored strips + filter chip | c551c157bc75 |
| 2026-04-15 | iterate14.7.1 | P1 UX polish bundle — model selector sync + paste buttons + inbox nav + mode badge + constitution rule | eba231434236 |
| 2026-04-15 | iterate14.6 | playwright e2e suite + dynamic model label | 36d8cbbe0bdf |
| 2026-04-15 | iterate14.5 | red flag banner for non-blocked AskUserQuestion | b3c97f980c42 |
| 2026-04-15 | iterate14.4 | create menu + pipeline modal + linear-style shortcuts | 7663a0e04a9a |
| 2026-04-15 | iterate14.3 | constitution AskUserQuestion stop rule + project intro gate | 7dc5ecab67e5 |
| 2026-04-15 | iterate14.2 | multi-question inbox with parts[] schema | 4a8e7b254833 |
| 2026-04-15 | iterate14.1 | preview button + profile-loader + run plugin profile field | 5b6d05d2b144 |
| 2026-04-15 | iterate14.0 | phase dropdown cleanup + iterate auto-detection | 4727c631a935 |
| 2026-04-14 | test,changelog,deploy,shared | iterate 12.4 — release-axis canon + changelog Sonder-Checks | f04dccf0d4ae |
| 2026-04-14 | build,shared | iterate 12.3 — build canon hybrid + check-plan B3/B6 imports | 2dcc118e2049 |
| 2026-04-14 | design,plan,shared | iterate 12.2 — design + plan canon + preventive FR/section checks | 2bac75b8203d |
| 2026-04-14 | project,shared | iterate 12.1 — project plugin canon + stop-hook run-aware skip | d06a0694b3d7 |
| 2026-04-14 | shared,run | iterate 12.0 — modular verifier package + Canon foundation | a90ca90c6db2 |
| 2026-04-14 | webui,iterate13 | flip to unified render, delete band-aids, remove env flag | 09c68c4011ac |
| 2026-04-14 | webui,iterate13 | expand useSSE with chat:message ChatMessage handler | 97558f3ed96a |
| 2026-04-14 | webui,iterate13 | add Zustand turnStatusStore + useTurnStatus selector | d6eb4646f992 |
| 2026-04-14 | webui,iterate13 | add mergeCommitted pure helper with id dedupe and timestamp sort | d340c36618ba |
| 2026-04-14 | webui,iterate13 | Phase 0 — broadcast extracted ChatMessages over SSE | 891c946c07ef |
| 2026-04-14 | plan,iterate,compliance | mandatory external LLM review with interactive opt-out | 4191309a65ec |
| 2026-04-13 | webui | probe claude CLI and show missing-CLI banner | efc339ef8b8c |
| 2026-04-13 | hooks | content-aware CLAUDE.md drift detection | 6ce3be9f1f05 |
| 2026-04-13 | webui | mid-task permission mode switching + autonomy sync to run_config | b79d7f171774 |
| 2026-04-13 | webui | phase detection for task creation | 5edc10a76870 |
| 2026-04-12 | security | add scan CLI, prompt injection scanner, and PR-mode report | af58b4887126 |
| 2026-04-12 | webui | port companion markdown + left-align user msg + image upload | 569b7fab0807 |
| 2026-04-12 | webui | chat rendering — persist all NDJSON types, real-time streaming, tool/thinking components | 07a196a0295b |
| 2026-04-12 | webui | edit task modal, show description popover, guide install docs | 14c7718cca9a |
| 2026-04-11 | — | add auto-triggering, standalone mode, and phase router for all skills | 8940370d84ba |
| 2026-04-11 | pipeline | add self-healing for missing prerequisite artifacts | 4d82e01be879 |
| 2026-04-11 | client | add intent detection hint in chat input | a5b14ef1245b |
| 2026-04-11 | client | implement Projects, Inbox, and Settings pages | ae548aaa3bc4 |
| 2026-04-11 | client | add card enrichment with classify and start task actions | 20f261e8f895 |
| 2026-04-11 | client | implement 4-step project wizard with stack profiles | 19d0cd8c5b45 |
| 2026-04-11 | client | implement file explorer with directory tree and git status | 28876a3ec419 |
| 2026-04-11 | client | implement all viewer renderers — code, HTML, JSON, overlays | 9cbac581fa1c |
| 2026-04-11 | client | implement Smart Viewer with tab management and Markdown renderer | 10606046bdb3 |
| 2026-04-11 | client | implement phase-to-status mapping with per-project overrides | 917f66f8d495 |
| 2026-04-11 | client | implement chat engine with messages, tools, and input toolbar | 87408fd20794 |
| 2026-04-11 | client | implement Task Detail page with resizable two-panel layout | 47e5d7239b6a |
| 2026-04-11 | client | add filter bar, view toggle, and sortable list view | ed065ba2e0ef |
| 2026-04-11 | client | add New Issue modal with background auto-classification | f5ff0366242a |
| 2026-04-11 | client | implement Kanban board with columns, cards, and project tabs | bb048341077d |
| 2026-04-11 | client | add TanStack Query hooks, SSE integration, and API layer | c7e4a28cc647 |
| 2026-04-11 | client | add app shell with sidebar navigation and routing | 8b1538c08e69 |
| 2026-04-11 | api | implement all REST API routes and wire up server entry point | b10c5aa610a1 |
| 2026-04-11 | sse | implement SSE manager with broadcast and route handler | 01b4440d9b37 |
| 2026-04-11 | inbox | implement inbox manager and chat store | 4286127b4317 |
| 2026-04-11 | registry | implement project manager, config reader, and file watcher | 926dfb6dd169 |
| 2026-04-11 | governor | implement process governor with concurrency semaphore and heartbeat | d266940c02f5 |
| 2026-04-11 | adapter | implement Claude CLI adapter with NDJSON stream parser | acd8a80c3c1c |
| 2026-04-11 | tasks | implement task manager with Kanban status derivation | 21363f5516a9 |
| 2026-04-11 | events | implement event reader, writer, and in-memory event store | 59b20df33fe5 |
| 2026-04-11 | types | add shared TypeScript type definitions | a1ef8b2890ca |
| 2026-04-10 | server | scaffold Hono server with health endpoint, CORS, and error handling | 6904060d81fd |
| 2026-04-09 | iterate | add F12 release prompt after finalization | fdad687ddbad |
| 2026-04-09 | events | add event emission to test, deploy, and changelog plugins | f1791a2a60f6 |
| 2026-04-09 | testing | add cross-page UI consistency check to test and iterate plugins | c94ddbdf8317 |
| 2026-04-09 | reflection | add learnings capture protocol to build, test, deploy, iterate | f8f9d3e22601 |
| 2026-04-09 | templates | add 7 production-tested patterns from AI Portal fixes | 9b811f70d034 |
| 2026-04-09 | testing | add integration test layer + aggressive E2E across all plugins | 62c29ac72445 |
| 2026-04-08 | iterate | add structured debugging protocol and fresh verification gate | 7bdc20aa32e9 |
| 2026-04-08 | migrations | close push gap — Build/Iterate apply migrations before tests | ee5d7b0dbf60 |
| 2026-04-08 | iterate | add feedback parsing protocol and harden TDD instructions | 5118cb53f104 |
| 2026-04-06 | iterate | add session resume detection and Stop hook | 132417d30cae |
| 2026-04-06 | — | add mandatory context loading to all pipeline plugins | d36a9bead808 |
| 2026-04-06 | iterate | add events.jsonl to Layer 1 context loading | f404cdeb0fda |
| 2026-04-06 | security | add pluggable scanner backend with OSS support | 1449d32d6aba |
| 2026-04-06 | iterate | add mandatory context loading step B2 + expand Layer 1 | 12840114ae67 |
| 2026-04-06 | iterate | add interview phase, approval gate, and inline spec template | 6611ae7d9a07 |
| 2026-04-05 | build,test | refactor visual comparison — root-cause grouping in build, regressions-only in test | c379816c3add |
| 2026-04-05 | iterate | upgrade to v0.3.0 — complexity-adaptive pipeline phases | e239f981fd11 |
| 2026-04-05 | build,iterate | add design fidelity bridge for mockup-to-code accuracy | b135cf9716cf |
| 2026-04-04 | — | add 5-axis review framework, anti-rationalization tables, and reference docs | 42cd1e9d43cf |
| 2026-04-04 | — | add unified event log (shipwright_events.jsonl) for all reporting | 0b95c2ae1990 |
| 2026-04-04 | — | add marketplace update mechanism + bump all plugins to v0.2.0 | 533900c4dda7 |
| 2026-04-04 | — | improve /shipwright-iterate auto-recognition + expand CLAUDE.md template | 6a13c511d016 |
| 2026-04-03 | — | add /shipwright-iterate plugin for lightweight continuous SDLC | 7293a5f33074 |
| 2026-04-03 | design | add chrome definition for cross-screen UI consistency | 423364691da3 |
| 2026-04-03 | test | add auth support to visual_compare.py | 8cad194cdc34 |
| 2026-04-03 | test | add visual fix loop with root-cause grouping | fce435bd87bd |
| 2026-04-03 | test | add visual comparison layer — mockup vs live screenshots | 9017f3062ef3 |
| 2026-04-03 | preview | add /shipwright-preview plugin for local browser preview | 896686adca1c |
| 2026-04-02 | test | grouped E2E retry strategy — per root-cause group instead of global limit | fd9351331cb1 |
| 2026-04-02 | test | add E2E results verification step and Playwright report links | 11d72c4b49ff |
| 2026-04-02 | — | integrate visual guidelines into build and test pipeline | 585cb0ca68dd |
| 2026-04-02 | — | improve test pipeline — outcome validation, E2E coverage, dashboard overhaul | fd6c7948fa75 |
| 2026-04-02 | project | enable auto-delete branch on GitHub repos during scaffolding | be57c28c564e |
| 2026-04-02 | test | auto-generate E2E specs from plan before Playwright execution | 428e548d6ddb |
| 2026-04-02 | docs | constitution, prompt caching, code examples, and context guidance | 97edadbc5ded |
| 2026-04-02 | pipeline | phase validation gates, dashboard fixes, and hooks documentation | e83a7aeab96e |
| 2026-04-01 | pipeline | multi-split loop with test results archiving | 78705a630504 |
| 2026-04-01 | compliance | end-to-end requirement traceability with linked reports | 678ed22c6d26 |
| 2026-03-31 | build,run | automated split archiving to prevent RTM data loss | aba8b1586077 |
| 2026-03-31 | run,build,test | autonomous context management via subagent delegation | a26ce95539ff |
| 2026-03-30 | run,build | multi-split awareness for dashboard and orchestrator | 21614d0d7dea |
| 2026-03-30 | build | derive branch prefix from project name in run config | 31e97f543890 |
| 2026-03-30 | run,compliance | pipeline dashboard, phase-complete triggers, compliance fixes | 97b4f16123e1 |
| 2026-03-30 | build,compliance | compact ADR format and sprint updates | 62aa60208a4a |
| 2026-03-30 | changelog | auto-merge PR in autonomous mode | 6c29a683c737 |
| 2026-03-30 | changelog | autonomous mode skips version and changelog confirmation | 96b94e1f7ffc |
| 2026-03-30 | build,run,test | autonomous build with dashboard, context pressure, and auto-fix | 888aeb105798 |
| 2026-03-30 | build | auto-generate .env.local template via --init flag | 2ae53b4b6f67 |
| 2026-03-30 | build,test | add structured debugging, verification gates, and self-review | f3ef017440b3 |
| 2026-03-28 | design | add snippet assembly system and review viewer with feedback loop | 7b0b717cd88f |
| 2026-03-28 | — | add shared Stop hook for automatic session handoff generation | 91d2d6be1948 |
| 2026-03-28 | design | add 3-stage brand discovery with website extraction and preview validation | 7805156c5c94 |
| 2026-03-28 | — | add design system flavors, decision logging, and deploy flavors | 5012323805e0 |
| 2026-03-28 | — | add env var validation before build and deploy | cf7bb01ad11c |
| 2026-03-28 | — | auto-trigger compliance update on every phase completion | cecd0072e8fe |
| 2026-03-28 | — | add conditional security scan to pipeline | 8550e8605fb1 |
| 2026-03-28 | — | update direct API model defaults to gemini-3.1-pro and gpt-5.4 | b3bcb2f6ec31 |
| 2026-03-27 | — | add .env support for API keys and update default OpenRouter models | 847a8814fefc |
| 2026-03-26 | — | add shipwright-security plugin with Aikido API integration | 8dca5db164aa |
| 2026-03-26 | — | add secret scanning, file size guard, and drift detection hooks | bf40a0f68f60 |
| 2026-03-23 | — | integrate Claude Architect Certification best practices | 8aac61df8c01 |
| 2026-03-21 | — | add sync_check.py and fix 6 out-of-sync plugin references | c6236fa28aeb |
| 2026-03-21 | — | add visual guidelines generation to shipwright-design | 4346f5710179 |
| 2026-03-21 | — | integrate compliance into orchestrator + design visual guidelines | fad9b836bbb5 |
| 2026-03-21 | — | Playwright browser testing + browser-fixer agent + compliance plugin | 23d00d75bae8 |
| 2026-03-21 | — | shipwright-design plugin — UI mockups from IREB specs | 18da15a255b9 |
| 2026-03-21 | — | add marketplace.json for Claude Code plugin discovery | d537a32321af |
| 2026-03-21 | — | Setup Guide, install scripts, and OpenRouter support | 5c3645a07a34 |
| 2026-03-21 | — | Task 17 — Orchestrator E2E integration tests | 2fdd8a372aed |
| 2026-03-21 | — | Task 14+15+16 — shipwright-run orchestrator | bde02874cfe2 |
| 2026-03-21 | — | Task 13 — DevOps integration tests | 80f2089dd6f1 |
| 2026-03-21 | — | Task 12 — shipwright-deploy with Jelastic (Infomaniak) + rollback | 432661af93c6 |
| 2026-03-21 | — | Task 11 — shipwright-test plugin + shared smoke test | 4f3d61d9bc69 |
| 2026-03-21 | — | Task 10 — shipwright-changelog plugin | be75de7958a9 |
| 2026-03-21 | — | Task 09 — Core Trilogy integration tests | f186c5627a5e |
| 2026-03-21 | — | IREB-aligned spec.md template for shipwright-project | 8bb40cdf2f80 |
| 2026-03-21 | — | Task 07+08 — shipwright-build fork with enhancements | 79f1fc99f190 |
| 2026-03-21 | — | shipwright-project supports chat and inline input modes | 1bae73e94f67 |
| 2026-03-21 | — | Task 06 — shipwright-plan fork with E2E test plan and sprint tracking | 0fa020872bda |
| 2026-03-21 | — | Task 04+05 — shipwright-project fork with profile integration | db16a76a3e51 |
| 2026-03-20 | — | Task 03 — shared utilities (config, state, handoff, hooks) | abe67928deed |
| 2026-03-20 | — | Task 02 — project templates (CLAUDE.md, agent_docs, CI) | c3a6d2f53bd3 |
| 2026-03-20 | — | Task 01 — monorepo scaffolding + supabase-nextjs stack profile | 990a138a4690 |

### Chores (chore) — 299 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-12-04 | events | fold 32 event files older than 14 days into the archive | 8f2b4576f9e1 |
| 2026-11-27 | ci | bump actions/download-artifact from 7 to 8 (#1021) | c976c5db61d4 |
| 2026-11-27 | ci | bump the github-actions-minor-patch group across 2 directories with 1 update (#1020) | 6e52cded7098 |
| 2026-11-27 | release | add R1a (#1115) to the v0.37.0 notes (#1116) | 23f1f3539aa8 |
| 2026-11-27 | release | v0.37.0 (#1114) | e229aeaa9e26 |
| 2026-11-24 | tests | list external-review tooling tests in the infra-test catalog (#1105) | 8ae676ac5e75 |
| 2026-11-22 | test-tag-gate | catalogue the changelog golden freeze test as infrastructure (#1094) | e44847ea4608 |
| 2026-11-12 | release | v0.36.0 (#1052) | 35e50301dbdd |
| 2026-11-07 | release | v0.35.0 (#1016) | 72e56bd7c2ab |
| 2026-11-03 | ci | bump the github-actions-minor-patch group across 2 directories with 1 update (#965) | dfe261d9ff03 |
| 2026-10-24 | security | accept CVE-2023-54404 (zod, dev-only, no fix exists) (#895) | f72ef20a7469 |
| 2026-10-18 | ci | bump the github-actions-minor-patch group across 2 directories with 1 update (#888) | 6219c16444ea |
| 2026-10-18 | ci | bump actions/upload-artifact from 6 to 7 (#889) | d9c633590ac5 |
| 2026-10-10 | events | record the v0.34.0 changelog phase_completed event (#885) | 07cb6e6833f3 |
| 2026-10-10 | compliance | refresh evidence documents as of 3d082d111122 (#880) | f7402f5a0510 |
| 2026-10-09 | release | v0.34.0 (#875) | fc782f611f71 |
| 2026-10-08 | ci | bump actions/upload-artifact from 4 to 6 (#850) | b0464b6ae0e3 |
| 2026-10-08 | ci | bump astral-sh/setup-uv (#854) | 590a042effc5 |
| 2026-10-08 | ci | bump actions/checkout from 4 to 7 (#853) | 82d4760481fb |
| 2026-10-08 | ci | bump peter-evans/create-or-update-comment from 4.0.0 to 5.0.0 (#852) | 661ba4fc94bc |
| 2026-10-08 | ci | bump astral-sh/setup-uv from 3.2.4 to 10.2.0 (#851) | c4445fe971b8 |
| 2026-10-08 | ci | bump actions/github-script from 7 to 9 (#849) | 35ecaa90028c |
| 2026-10-08 | ci | activate Dependabot for github-actions only, drop cooldown exclusion (#848) | 68bb8ce998d5 |
| 2026-10-08 | traceability | measure the untagged-test delta since 2026-09-16 and file it as one triage card (#838) | c9cc72f5a117 |
| 2026-09-26 | triage | sweep 16 outbox append(s) into branch (#804) | 3b484e2039d2 |
| 2026-09-22 | compliance | refresh evidence documents as of 42e45008dbd9 (#789) | cf28f55b443b |
| 2026-09-21 | iterate | sweep pre-fix orphaned iterate test-results evidence (#780) | 82e01e49d94c |
| 2026-09-12 | triage | close trg-5ae23b62, resolved by the PR-review filter fix (#737) | ccdfa14c3d3a |
| 2026-09-12 | iterate | prune the iterate entry backlog on main from 53 to 32 (#736) | 89c4a39a9f66 |
| 2026-09-11 | triage | resolve trg-33d30377 (CI supply-chain ack authorship guard) (#734) | 864e17dfdf07 |
| 2026-09-11 | triage | sweep 15 outbox append(s) into branch (#728) | b97d4c0efa16 |
| 2026-09-11 | triage | resolve trg-aedcfe7b (binding-completeness rollout transition) | 3a162d3e3364 |
| 2026-09-11 | iterate | re-measure the REQ-3 AC-evidence ledger and make 7 lines explicit (#719) | 4a977c53f5fd |
| 2026-09-10 | compliance | refresh evidence documents as of 4a37d59474dc (#707) | ac0b998c722f |
| 2026-09-03 | external-review | route the GPT review leg through Codex CLI (#673) | d0c468363740 |
| 2026-09-01 | release | v0.33.1 (#667) | 77d10de1c32a |
| 2026-08-29 | docs | sync guide.md with grade plugin, compliance groups A-I, traceability tagging (#663) | 31517fe72604 |
| 2026-08-27 | release | v0.33.0 (#661) | 8a3759f2f430 |
| 2026-08-08 | release | v0.32.0 canon handoff — dashboard, session handoff, phase history | 5f12a9ff7abf |
| 2026-08-08 | release | v0.32.0 | 11e325232765 |
| 2026-08-08 | triage | dismiss trg-6d8fbc10, delivered via PR #598 | b67e536d9bef |
| 2026-08-07 | triage | fold 4 main-tree background append(s) | 419aa3c5e2b8 |
| 2026-08-02 | events | seal post-delivery grade snapshot (#531) | 027eeb9c0ee6 |
| 2026-08-01 | triage | the f0-race card for shipwright-run closes on measurement, not on a green run (#523) | 6d858c3b5a69 |
| 2026-07-27 | triage | follow-up card for requiring the checks that gate nothing | 7387b2796960 |
| 2026-07-26 | review | default external-review GPT model to gpt-5.6-terra (#435) | 8d750a5fc7af |
| 2026-07-24 | security | stage full compliance write-set in Step 7.5 finalizer (#434) | 5da96ebe8561 |
| 2026-07-23 | compliance | refresh after security scan (#433) | 2b644805fb7d |
| 2026-07-20 | triage | fold 3 main-tree background append(s) | dd3b1522af83 |
| 2026-07-20 | triage | fold 3 main-tree background append(s) | b9dba215a824 |
| 2026-07-20 | triage | fold 1 main-tree background append(s) | 6aa68fcdaabd |
| 2026-07-19 | triage | fold 3 main-tree background append(s) | b232525baf07 |
| 2026-07-19 | compliance | register four size crossings, ratchet nine entries, record the missing convention (#408) | 37fe1346b5df |
| 2026-07-18 | triage | deliver 3 orphaned records from the merged iterate worktree (#402) | 56ee1c0e2387 |
| 2026-07-18 | security | by-design nosemgrep suppression for the layer-coverage loader (#396) | 6cfd0e84655a |
| 2026-07-18 | test-hygiene | resolve 51 pre-existing skipped-test findings (STEP 2) (#393) | 490a624e39f8 |
| 2026-07-18 | traceability | dismiss STEP 3 FR-unmapped review card + record accepted-state policy (#392) | 9bff5d72718b |
| 2026-07-17 | compliance | mark shared-lib loader import_module as by-design (semgrep FP) (#388) | fc6957724db1 |
| 2026-07-16 | traceability | retrofit monorepo tests with @FR tags + webui handoff brief (TT8) (#386) | 2c85758ee6bc |
| 2026-07-12 | review | default external-review GPT model to gpt-5.6-terra-pro (#366) | 4b71eec6aaa4 |
| 2026-07-12 | release | bump root pyproject.toml to v0.31.0 (#365) | 1b4a471e075d |
| 2026-07-12 | release | v0.31.0 (#364) | db6c3d3f3fa2 |
| 2026-07-10 | design | gitignore transient design-feedback rounds; document single-session review-viewer hosting (#355) | c51e9fe78ab8 |
| 2026-07-08 | release | v0.30.0 (#348) | 023701b57bb2 |
| 2026-07-03 | security | tailor accepted-risk Semgrep rules at the producer (#309) | c465c81c0ac9 |
| 2026-07-02 | triage | reconcile + dismiss stranded gh-prompt items (#307) | 49502d056de7 |
| 2026-06-30 | compliance | re-tag mis-filed compliance/security work to FR-01.10/FR-01.07 (honesty-gate fix) (#301) | 636fcc435dbf |
| 2026-06-30 | ci | remove native OpenSSF Scorecard workflow (wrong anchor for AI-first) (#298) | 0962051d7704 |
| 2026-06-29 | bloat | tighten baseline floors to on-disk LOC (Group H2) (#293) | 4594948315b5 |
| 2026-06-28 | compliance | refresh CI-security summary to the clean post-#272 scan (A100) (#288) | dac886347e26 |
| 2026-06-28 | security | exclude test fixtures from CodeQL + make intentional string-concat explicit (#279) | 6f1f35076dfa |
| 2026-06-22 | release | v0.29.1 (#271) | af7a3fc04fae |
| 2026-06-17 | — | align root pyproject.toml to 0.29.0 + de-PII a source comment (#262) | 6c0c1ea626c4 |
| 2026-06-17 | release | v0.29.0 (#261) | 392152b988ec |
| 2026-06-17 | — | scrub machine-local paths and PII from tracked files (#260) | 32840c3fc45a |
| 2026-06-17 | — | unify plugin versions to 0.29.0 and relabel maturity to Beta (#259) | ae41b4521e67 |
| 2026-06-15 | release | v0.28.0 (#255) | a41273a671a6 |
| 2026-06-15 | compliance | tighten bloat baseline for iterate_checks.py to actual LOC (#254) | 244471c0a964 |
| 2026-06-14 | release | v0.27.0 (#249) | cacfa87f2529 |
| 2026-06-14 | compliance | tighten bloat baseline for autonomous_loop.py (440 to 436) (#248) | 8cf799228041 |
| 2026-06-14 | triage | fold 6 main-tree background append(s) | 82ab46c464d2 |
| 2026-06-13 | bloat | tighten baseline to actual LOC after consolidation (clear Group H2) (#245) | f2f185be4c0f |
| 2026-06-13 | release | v0.26.0 (#235) | c19153359c1d |
| 2026-06-12 | release | v0.25.0 (#223) | 60481718653b |
| 2026-06-12 | bloat | clear Group H1/H2 — tighten 51 baseline entries + grandfather 8 (reducibility-catalog dogfood) (#219) | 0e8932f4976f |
| 2026-06-11 | triage | drop three stale internal anchor items | 9d74de9db766 |
| 2026-06-11 | gitignore | keep campaign planning dirs local-only | dd4806d2ba91 |
| 2026-06-11 | triage | sweep 3 outbox append(s) into branch | 26ea4a5f0586 |
| 2026-06-11 | triage | sweep 1 outbox append(s) into branch | ae5a8a9b7de6 |
| 2026-06-11 | churn | regenerate derived snapshots after main merge | da1d90d4b6b8 |
| 2026-06-11 | triage | sweep 3 outbox append(s) into branch | 93a82fa02ece |
| 2026-06-11 | triage | sweep 3 outbox append(s) into branch | 3e66a0cccec9 |
| 2026-06-10 | triage | sweep 2 outbox append(s) into branch | 4da151cd30f7 |
| 2026-06-10 | triage | sweep 5 outbox append(s) into branch | 9adeaf8ee20c |
| 2026-06-10 | triage | fold 2 main-tree background append(s) | b3434c90f809 |
| 2026-06-10 | churn | regenerate derived snapshots after main merge | 95ad625f5096 |
| 2026-06-10 | triage | commit session producer append(s) | 8d24820ed7da |
| 2026-06-10 | churn | regenerate derived snapshots after main merge | 739b2e26a9df |
| 2026-06-10 | churn | regenerate derived snapshots after main merge | 7e150f8c895d |
| 2026-06-10 | triage | commit session producer append(s) | 5a07044a23cf |
| 2026-06-10 | triage | sweep 3 outbox append(s) into branch | 41826b299ccd |
| 2026-06-10 | triage | commit session producer append(s) | c03412ea9016 |
| 2026-06-10 | triage | sweep 2 outbox append(s) into branch | efdb0cfc1555 |
| 2026-06-10 | campaign | tracked-campaign-status active, S1 complete (efa1dcfc) | 3821e293be5f |
| 2026-06-10 | docs | backfill architecture bullets for merged PRs #177/#178 | de8de4b5e611 |
| 2026-06-10 | triage | sweep 3 outbox append(s) into branch | 5898f86ce135 |
| 2026-06-10 | triage | sweep 5 outbox append(s) into branch | 09994d984fb8 |
| 2026-06-10 | triage | sweep 5 outbox append(s) into branch | 865d37577cf7 |
| 2026-06-10 | triage | dismiss trg-60ef91fb (resolved by #175) | 7c9a08828bed |
| 2026-06-10 | triage | sweep 3 outbox append(s) into branch | b142fe6c7184 |
| 2026-06-09 | triage | sweep 2 outbox append(s) into branch | 0a1b4c334d29 |
| 2026-06-09 | planning | idle-main housekeeping — gitignore audit report, commit campaign docs, drop consumed scratch | ca0df889a915 |
| 2026-06-09 | triage | fold 3 main-tree background append(s) | 1e900f5a41c7 |
| 2026-06-09 | iterate | F11 bookkeeping — adr ref + architecture.md note | 67a8daa667c5 |
| 2026-06-08 | triage | fold 3 main-tree background append(s) | 7df9da1e8b62 |
| 2026-06-08 | triage | fold 3 main-tree background append(s) | 91a516977159 |
| 2026-06-07 | triage | fold 1 main-tree background append(s) | b8f6ce407935 |
| 2026-06-07 | churn | regenerate derived snapshots after main merge | ba85daa31274 |
| 2026-06-07 | triage | fold 8 main-tree background append(s) | 199f94206d6a |
| 2026-06-07 | campaign | track status.json for detective-realign + track-triage-jsonl | 011595113866 |
| 2026-06-07 | churn | regenerate derived snapshots after main merge | ab155a10a1c0 |
| 2026-06-07 | triage | record rolling compliance backlog item (churn) | e07c262977a9 |
| 2026-06-07 | triage | auto-dismiss trg-e1c91f13 (sbomResolved) post-integrate | f69a71726744 |
| 2026-06-07 | churn | regenerate derived snapshots after main merge | 66836a989a8f |
| 2026-06-07 | iterate | F11 finalization bookkeeping for SBOM not-installed iterate | 92a497b816c6 |
| 2026-06-07 | churn | regenerate derived snapshots after main merge | 2f8e0d50a628 |
| 2026-06-07 | iterate | F11 finalization — ADR linkage + architecture.md bullet | 640e0bd4bcf4 |
| 2026-06-07 | triage | dismiss trg-9403a648 (by-design) + trg-2fb7d3bc (campaign done) | 7984dee727af |
| 2026-06-07 | release | v0.24.0 | d5764ab72038 |
| 2026-06-06 | churn | regenerate derived snapshots after main merge | e047b8b54f98 |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | 55e50da74d8d |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | 1ad6cd3ae78f |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | c0b3685ffcfc |
| 2026-06-05 | iterate | record spec_impact=none + adr ref on finalization | c1376cb0ff6b |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | 10cc1e661386 |
| 2026-06-05 | iterate | stamp adr ref + spec_impact_justification on A5.8 finalization | f70e2674faf8 |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | fa051a6abd76 |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | faa552ad0fef |
| 2026-06-05 | churn | regenerate derived snapshots after main merge | aab4bd7f64e7 |
| 2026-06-05 | iterate | correct finalization metadata (adr key + spec_impact_justification) | 3a571d8435d1 |
| 2026-06-02 | release | v0.23.1 | a0aa1e624070 |
| 2026-06-01 | release | v0.23.0 | f67f3122236a |
| 2026-06-01 | churn | regenerate derived snapshots after main merge | 638ba80d68fa |
| 2026-05-31 | iterate | record adr=run_id in iterate entry for F11 verifier | b5d4683626e1 |
| 2026-05-31 | iterate | record ADR reference in iterate_history entry | 2fd362c71aff |
| 2026-05-31 | ci | gate Python lint on a curated bug-focused ruff ruleset | 953d263c070e |
| 2026-05-30 | iterate | record spec-impact justification + ADR ref for finalization | bbda6576b07a |
| 2026-05-29 | events | backfill orphaned work_completed events for #110 + #112 | fa186cce8046 |
| 2026-05-29 | events | record work_completed for iterate-2026-05-29-fix-path-canon-allowlist | af9190b5a939 |
| 2026-05-27 | events | record work_completed for iterate-2026-05-27-guide-readme-refresh | d5090eff64e7 |
| 2026-05-27 | events | record work_completed for iterate-2026-05-27-guide-readme-refresh | 91dd6832c310 |
| 2026-05-27 | events | record evt-536e20a7 for iterate-2026-05-27-sbom-license-resolve | 204ab4ac5c7a |
| 2026-05-27 | compliance | refresh SBOM after syncing plugin dev extras (#107) | 0469e8511b9c |
| 2026-05-27 | events | record evt-bf6d663c for iterate-2026-05-27-tracked-artifacts-single-producer-and-finalize-sandbox | 6c3c86cce946 |
| 2026-05-27 | events | record evt-5aca940d for iterate-2026-05-27-tracked-artifacts-single-producer-and-finalize-sandbox | 4299012f8d72 |
| 2026-05-26 | release | post-v0.22.0 ADR aggregation polish | 0b67b4bc7d9c |
| 2026-05-26 | release | v0.22.0 | 83dbdb3a90e7 |
| 2026-05-26 | bloat | hygiene cleanup of 3 Group H findings (post Campaign B+C) | fe619edeff2c |
| 2026-05-26 | campaign | mark Campaign B complete (13/13 sub-iterates merged) | ac604a46f427 |
| 2026-05-25 | campaign | kick off Campaign B — Shipwright bloat cleanup | 2d11b77085a2 |
| 2026-05-25 | events | record evt-044dce38 for iterate-2026-05-25-bloat-defense | 71d5bf9df579 |
| 2026-05-25 | bloat | allowlist sub-iterate-runner.md after Bloat Checklist append | c81e4b7438b2 |
| 2026-05-25 | events | record evt-96086624 for iterate-2026-05-25-bloat-review | 8967df942269 |
| 2026-05-25 | agent-docs | refresh post phase-0 baseline | 4ace732d0348 |
| 2026-05-25 | events | record evt-eaf513ff for phase-0-baseline | 42bf9d8042bd |
| 2026-05-25 | bloat | Phase 0 baseline inventory (Campaign A prerequisite) | 66ec453dd7ec |
| 2026-05-25 | events | record evt-1e014ebd for iterate-2026-05-25-bloat-foundation | 033fd5f4effb |
| 2026-05-25 | bloat | prep Campaign A with external-frameworks references | 6c27b3214668 |
| 2026-05-24 | events | record evt-f355399c for iterate-2026-05-24-sbom-triage-cluster-collapse | 2b5118437bd7 |
| 2026-05-24 | planning | add three bloat-cleanup campaign files (A/B/C) (#83) | 0336a0d0ffc0 |
| 2026-05-23 | events | record evt-4c363164 for iterate-2026-05-23-sbom-resolver-pin-lockfile | b4393a6dd7e2 |
| 2026-05-23 | release | v0.21.0 | 9a219a378932 |
| 2026-05-23 | events | record evt-0a442005 for iterate-2026-05-23-verifier-drift-remediation (#77) | 22850d57b0df |
| 2026-05-23 | iterate | architecture-md drift protection + 3 discipline lessons (#76) | 2897db66527d |
| 2026-05-23 | events | record evt-c0840121 for iterate-2026-05-23-verifier-multi-commit-aware (#75) | df776df41607 |
| 2026-05-23 | events | record evt-22949141 for iterate-2026-05-23-iterate-f7-tracked-event-log-commit (#73) | cb02afabf606 |
| 2026-05-23 | events | restore 9 lost event-log entries after `git reset --hard` (#70) | c5b3208b205d |
| 2026-05-22 | security | persist remediation results from PR #68 | 6b8e3e8042d7 |
| 2026-05-22 | compliance | reconcile D1 spec-FR coverage in events (#67) | b379a3063a90 |
| 2026-05-22 | security | suppress 9 by-design SAST findings with justifications | d3d30eaee778 |
| 2026-05-22 | security | suppress 4 false-positive Popen Py3.6 compat warnings | 6ecc71fa080a |
| 2026-05-22 | security | bump deps to patch 21 SCA findings (CI run 26195036492) | 2bdf61482c52 |
| 2026-05-21 | canon | allowlist .shipwright/planning/adr/**.md in compliance migration (#55) | 5c067485c5d7 |
| 2026-05-20 | phase-0a | backfill FRs + add change_type schema field (#42) | fd212b23ab58 |
| 2026-05-19 | — | remove gitignore entry for deleted triage handoff doc | 90af09980d93 |
| 2026-05-18 | compliance | regenerate artefacts after launch-blocker fix iterate | a12455cc3128 |
| 2026-05-18 | — | add CODE_OF_CONDUCT and activate CI workflows for public launch | 2671c69b9155 |
| 2026-05-18 | — | scrub local identifiers for public release | b9d1d8564074 |
| 2026-05-18 | — | track triage inbox, preview lockfile, and agent-doc updates | 1e4df72ef6cb |
| 2026-05-18 | release | v0.20.0 | ddaedc76b157 |
| 2026-05-16 | — | catch up event log + command-center screenshot | b97086672e9e |
| 2026-05-16 | triage | refresh finalization artifacts after rebase onto #31 | cd957a013b00 |
| 2026-05-16 | iterate | record F7 work_completed event for 34a7987 | 2a2c6fd182c8 |
| 2026-05-16 | release | v0.19.0 | 333baab12f49 |
| 2026-05-15 | compliance | record F7 work_completed event for ea24bf4 | fd68dd347db7 |
| 2026-05-14 | triage | post-F7 refresh of build_dashboard + compliance + handoff | 9f17372f5889 |
| 2026-05-14 | triage | append F7 work_completed event for iterate-2 commit | 2f55b21975f6 |
| 2026-05-14 | triage | finalize ADR-047 commit SHA after F6 commit | f7b5d84da9b2 |
| 2026-05-11 | release | v0.18.0 | cbfce82d5e64 |
| 2026-05-11 | triage | append F7 work_completed event for rebased commit | 4eca545906f1 |
| 2026-05-11 | triage | finalize iterate 1a (ADR-045, architecture, compliance, handoff) | f6389086f00d |
| 2026-05-11 | security | bump codeql-action to v4 + continue-on-error on private repos | 33097b807982 |
| 2026-05-09 | iterate | unstage stray skill-compliance/* files from finalize commit | d228b9bbaff1 |
| 2026-05-09 | iterate | finalize iterate-2026-05-09-known-issues-self-detection-and-cleanup | 9f21af37c21f |
| 2026-05-07 | changelog | aggregate 0.17.1 — hooks.json schema migration (ADR-039 + ADR-040) | 8249a742392a |
| 2026-05-07 | iterate | finalize iterate-2026-05-07-hooks-json-matcher-string-form (ADR-040) | 1ec1c452f75f |
| 2026-05-07 | iterate | finalize iterate-2026-05-07-hooks-json-claude-2-1-132-schema (ADR-039) | f1023705d15e |
| 2026-05-06 | release | v0.17.0 | 4d6134b14312 |
| 2026-05-06 | iterate | finalize iterate-2026-05-06-e2e-gate-empirical-tests (ADR-038) | 0df63f2a78b6 |
| 2026-05-06 | iterate | finalize iterate-2026-05-06-e2e-verification-gate (ADR-037) | 88f339868636 |
| 2026-05-06 | release | v0.16.2 | b41eb32192c3 |
| 2026-05-06 | iterate | refresh dashboard + handoff post-F7 (ADR-036) | 078351b10b70 |
| 2026-05-06 | iterate | F7 event for ADR-036 hooks-consistency parser | a7e80915fae1 |
| 2026-05-06 | iterate | refresh dashboard + handoff post-F7 (ADR-035) | 0e33f0e605ec |
| 2026-05-06 | iterate | F7 event for ADR-035 canon cleanup | 50b7127df018 |
| 2026-05-06 | iterate | refresh dashboard + handoff post-F7 (ADR-034) | 50067e125513 |
| 2026-05-06 | iterate | F7 event for ADR-034 loader deep-merge | 6338989246c9 |
| 2026-05-05 | iterate | refresh dashboard + handoff post-F7 (ADR-033) | 6d0ff0128861 |
| 2026-05-05 | iterate | F7 event for ADR-033 verifier drop-dir | a8af83c4a04a |
| 2026-05-05 | iterate | refresh dashboard + handoff post-F7 (ADR-032) | 2b5a885e7d24 |
| 2026-05-05 | iterate | F7 event for ADR-032 adopt iterate-config | 1d34d7ee60ec |
| 2026-05-05 | release | post-tag canon completion for v0.16.1 | 389266ea332f |
| 2026-05-05 | release | v0.16.1 | 337113d59411 |
| 2026-05-05 | iterate | post-F7 housekeeping + AC-13 P5 fix (active install path) | afb3b6361a01 |
| 2026-05-04 | release | post-tag canon completion for v0.16.0 | 34ce8dc1d631 |
| 2026-05-04 | release | v0.16.0 | e18f58aac468 |
| 2026-05-04 | campaign | finalize iterate-skill-hardening F (post-F7 housekeeping) | a657921952b2 |
| 2026-05-04 | campaign | extend iterate-skill-hardening with E + F specs | 07d4ab7e7fe2 |
| 2026-05-03 | campaign | finalize iterate-skill-hardening status + event log | ed61254a65aa |
| 2026-05-03 | campaign | init iterate-skill-hardening | 70682f99cd3c |
| 2026-05-03 | iterate-msys-linter | post-F6 housekeeping (F7 event for ADR-023) | dd100c05b830 |
| 2026-05-03 | release | post-tag canon completion for v0.15.0 | ed4b076571b4 |
| 2026-05-03 | release | v0.15.0 | 7b144fa52871 |
| 2026-05-03 | post-merge | regenerate compliance + dashboard + handoff for merged state | 566260f0a899 |
| 2026-05-03 | iterate-hooks-json | post-F6 housekeeping (F7 event for ADR-022) | 3476ce2245be |
| 2026-05-03 | iterate-env-local | F4 + F7 for inline-comment fix | 3409c601c597 |
| 2026-05-03 | iterate-env-local | post-F6 housekeeping (F7 event for ADR-021 + post-merge handoff regenerate) | 95e6f2ca921b |
| 2026-05-03 | iterate-quoted-path | post-F6 housekeeping (F7 event for ADR-020) | d93ea0ac547e |
| 2026-05-03 | compliance | refresh artifacts post-rebase + record event for ADR-019 | 449aacfd1ab5 |
| 2026-05-02 | iterate-2 | post-F6 housekeeping (F7 event + ADR-018 conventions append) | eefae4699231 |
| 2026-05-02 | compliance | refresh dashboard timestamps + change-history after v0.14.0 | 87dbf72a8614 |
| 2026-05-02 | release | v0.14.0 | 57bc7928765d |
| 2026-05-02 | shipwright | adopt repository into Shipwright SDLC | bf59b217f576 |
| 2026-05-02 | adopt | prepare shipwright monorepo for self-adoption | 2116996e34bf |
| 2026-05-01 | release | v0.13.0 | 0811f2818b88 |
| 2026-05-01 | release | v0.12.0 | be8521ee7480 |
| 2026-05-01 | release | v0.11.0 | 4e8e8e3ce79a |
| 2026-04-29 | release | v0.10.1 | daaddffc30e3 |
| 2026-04-29 | release | v0.10.0 | 3f32dcb3ff0f |
| 2026-04-29 | migration | flip compliance to status=migrated | f5372f33b2cf |
| 2026-04-29 | migration | retain compliance/ in .gitignore with legacy comment block | b20956641061 |
| 2026-04-29 | migration | activate compliance migration (status=in_progress) + agent_docs allowlist hot-fix | 61728f03fb5a |
| 2026-04-28 | release | v0.9.1 | 803f45767c29 |
| 2026-04-28 | release | v0.9.0 | 0ed24a87b3a9 |
| 2026-04-28 | migration | flip agent_docs to status=migrated | 1bf4af637f58 |
| 2026-04-28 | migration | retain agent_docs/ in .gitignore with legacy comment | 95d2c5cef9ce |
| 2026-04-27 | migration | activate agent_docs artifact migration (status=in_progress) | 81cef64e9810 |
| 2026-04-27 | release | v0.8.0 | 3f9c95daf4e4 |
| 2026-04-27 | migration | hard-cutover designs to .shipwright/designs (status=migrated) | af64a2689e11 |
| 2026-04-27 | migration | activate designs artifact migration (status=in_progress) | 01b493a4ac2a |
| 2026-04-27 | release | v0.7.0 | ae3ef063a9ca |
| 2026-04-26 | release | v0.6.0 | e6a38f02fc00 |
| 2026-04-25 | changelog | add unreleased drop for adopt crawl-gate fix | b6ea9d2bcdc7 |
| 2026-04-25 | release | v0.5.0 | 3aa67435b90d |
| 2026-04-25 | changelog | add unreleased drop for code-review-mode iterate | b1f0a333d809 |
| 2026-04-25 | — | untrack agent_docs/iterates/*.json (gitignore mismatch) | 240c853acdcc |
| 2026-04-25 | docs | remove ADR-001 from repo, keep only as local agent_docs entry | ca890b2d4a09 |
| 2026-04-24 | — | persist CHANGELOG-unreleased.d/ category dirs via .gitkeep | eae63b59abf4 |
| 2026-04-24 | release | v0.3.2 — parallel-worktree safety + stale-branch automation | 6564e674c6e5 |
| 2026-04-24 | release | changelog drops + iterate entry for stale-branch-filter | 81cd17faa772 |
| 2026-04-24 | — | changelog drops + iterate entry for test-and-doc-gaps | 7195a9e76f83 |
| 2026-04-24 | release | changelog drops + iterate entry for worktree-hardening | 6f9296ebd515 |
| 2026-04-24 | release | v0.3.1 — WebUI live-test improvements | adf511648f82 |
| 2026-04-24 | webui | finalize iterate webui-status-padding-pills | 62e75f991c62 |
| 2026-04-24 | release | v0.3.0 + fix: aggregator respects [Unreleased] top-of-stack | 4a286225be49 |
| 2026-04-23 | release | v0.2.2 | 705cef17d94b |
| 2026-04-23 | release | v0.2.1 | 2891ee836fad |
| 2026-04-23 | release | v0.2.0 | 604246f55fb8 |
| 2026-04-22 | — | commit stragglers — plugin uv.locks + assistant-ui review tool | 70c487009097 |
| 2026-04-20 | marketplace | register shipwright-adopt in marketplace.json | 7e583b0253c9 |
| 2026-04-19 | webui | server sweep + docs (Plan D'' Sub-iterate 3) | daccc7d9012a |
| 2026-04-18 | webui/chat | re-remove deprecated components accidentally restored in a752083 | b3b7fd52b96a |
| 2026-04-13 | webui | untrack shipwright_test_results.json | 7b993f877b77 |
| 2026-04-13 | webui | block pipeline artifacts and untrack e2e-results | 63103672685a |
| 2026-04-13 | — | bump shipwright-run lock to 0.2.0, tweak TaskHeader spacing | 89eba82f9fba |
| 2026-04-12 | webui | retroactive iterate backfill for v0.1 triage (3 themes) | a1b3f28d9f2d |
| 2026-04-12 | repo | early-access readiness — community files, dormant CI, dependabot | 4107a6b70bb9 |
| 2026-04-12 | release | v0.1.1 — v0.1 triage (task lifecycle, interactive chat, chat rendering) | b475a78f725f |
| 2026-04-12 | release | v0.1.0 | ebe91b0905d0 |
| 2026-04-11 | — | add generated test/cache directories to .gitignore | 020f4a067678 |
| 2026-04-11 | test | add missing test prerequisites and design artifacts | 3c6148820a18 |
| 2026-04-11 | client | scaffold Vite 6 + React 19 project with TailwindCSS 4 | 6b9319b6d14a |
| 2026-04-09 | — | update uv.lock files and gitignore .claude/ | 2674a42ae4bc |
| 2026-04-06 | — | sync versions across all plugins and add preview pyproject.toml | 20f1ff31dbe2 |
| 2026-03-31 | — | add .shipwright_toolcall_count to .gitignore | 539b0ab25114 |
| 2026-03-30 | build | track uv.lock for dependency reproducibility | f925121dc6c7 |
| 2026-03-29 | — | add Spec/ to .gitignore | 77c2b1dc7fd6 |
| 2026-03-28 | — | add shipwright-run uv.lock | ef1cc1ad180c |
| 2026-03-20 | — | initial commit with spec and task list | 07ca9c1de51c |

### Documentation (docs) — 207 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-12-04 | changelog | manifest-sync names the config at .shipwright/config (R3-4) | 4d46f5ec0ab6 |
| 2026-12-03 | conversion | plugin conversion rules as two normative documents (G0) (#1173) | 5eb4df059142 |
| 2026-12-03 | planning | agent-docs campaign brief (rev 5) (#1174) | 0b17990559bd |
| 2026-12-02 | planning | add the plugin-conversion generator campaign brief (rev 6) (#1172) | e968455c0d0f |
| 2026-11-28 | campaign | runnable brief for the intent-pyramid campaign (rev 10) (#1124) | 6ba39e00c80f |
| 2026-11-28 | dfp | runnable brief for the changelog follow-up campaign (rev 2) (#1119) | 864bf8b88bf1 |
| 2026-11-27 | — | position Shipwright as an AI software factory that you control (#1118) | 508bfa3563e8 |
| 2026-11-27 | dfp | stop-3 hand-over for the changelog pilot (#1117) | ab381059274d |
| 2026-11-26 | dfp | stop-3 plan for the changelog pilot, operator conversion rule P17a in the programme brief (#1111) | 2e0239474f49 |
| 2026-11-23 | planning | split changelog pilot P8 into P8a and P8b, mark stop-1 decisions confirmed (#1097) | 1cc8e7120cb7 |
| 2026-11-21 | campaign | brief for reminders part 1 (reminders-core) (#1091) | 0a6bb32963cb |
| 2026-11-21 | campaign | record operator decisions D1-D3 for root-files-into-config (#1090) | 23a5677749b2 |
| 2026-11-21 | campaign | R0a survey of root shipwright_* files (#1088) | 507ad45aa841 |
| 2026-11-20 | planning | campaign brief for moving root shipwright_* files into .shipwright/config/ (#1087) | be981a42b8a4 |
| 2026-11-17 | planning | map the changelog pilot to skill-harden (#1075) | 67a3ad0743f6 |
| 2026-11-16 | planning | record proposed operator decisions for the changelog pilot and add unit P8 (#1062) | 83c7209a7e14 |
| 2026-11-16 | planning | note three design ideas from NeMo Guardrails for the changelog pilot (#1073) | d36967a7ca0d |
| 2026-11-15 | planning | campaign brief for architecture rules per stack profile (#1060) | ddbb138d5075 |
| 2026-11-14 | changelog | P0 inventory of the changelog skill for the deterministic-first pilot (#1057) | 39ab7b5b88bf |
| 2026-11-14 | planning | re-measure the changelog pilot start, record operator decisions, add a LEARNINGS report template (#1056) | 92dfee9011ad |
| 2026-11-11 | events | point the guide at the per-run event layout, drop stale dormant wording (#1036) | d29db3dda20e |
| 2026-11-10 | planning | record the merged prerequisites in the deterministic-first briefs (#1032) | 215fa84827ea |
| 2026-11-09 | — | add the code-versus-AI convention for building skills, plugins and agents (#1030) | 1d72ed7e3310 |
| 2026-11-09 | planning | finalize deterministic-first programme brief rev 5 and the changelog pilot brief (#1028) | aa62fe6c0215 |
| 2026-11-08 | spec | FR-01.05 AC09 states the guard's coarse fallback instead of promising it never blocks work (#1024) | 00455e6883bf |
| 2026-11-07 | events | an old plugin does not fail on a drops repo, it appends silently (#1017) | 8104b6477aab |
| 2026-11-07 | release | tell existing projects what the per-run event files ask of them (#1015) | ac194e8ced01 |
| 2026-11-04 | planning | campaign brief and design for per-run event files (#978) (#995) | 163d3470ddb3 |
| 2026-11-01 | planning | ac-at-start campaign brief, outcome note on baseline-package (#966) | 9d54d3dcb9aa |
| 2026-10-31 | spec | FR-01.05 AC09 states only the promise, detection detail left to the code (#963) | 3bbcacb2d99e |
| 2026-10-31 | planning | baseline-package campaign brief with its measurement and replay reports (#957) | bcebd899a8fa |
| 2026-10-29 | planning | baseline-protection campaign stopped after BL0b; notes on brief, replay and BL0b reports (#949) | 3741aa35abe4 |
| 2026-10-28 | planning | e2e-run-findings campaign brief and the findings report it builds on (#939) | 8d597d85110f |
| 2026-10-27 | planning | deterministic-first programme, changelog pilot and baseline-protection briefs (#929) | 38a9bd4f2e48 |
| 2026-10-25 | planning | campaign B plan rev 4 with a real end-to-end run through the WebUI (#916) | 78c1652bc36e |
| 2026-10-24 | planning | campaign brief for real phase gates and brief-driven unattended runs (#898) | 71d89e14b22d |
| 2026-10-24 | planning | campaign brief for custom stack profiles that survive updates (#894) | 7a4711af30c0 |
| 2026-10-08 | finalization | describe each claims-hardening gate once and fix stale finalization sentences (#858) | 2eb08ab286ce |
| 2026-10-08 | security | describe the live Dependabot setup instead of "dormant" (#857) | 1332e6db7941 |
| 2026-10-07 | planning | campaign brief to make finalization enforce its documented claims (#836) | 168b7fe01f77 |
| 2026-10-07 | — | refresh Command Center board and task screenshots (#835) | 62ffe3df5d84 |
| 2026-09-26 | shared | note held_merge_reconciliation.py is exercised by the R5b merge lane (#801) | 01077b4cc9ee |
| 2026-09-21 | iterate | investigate dependency-aware parallel campaign scheduling (#782) | 526f347f9002 |
| 2026-09-20 | iterate | resolve Codex activation-envelope delivery design (R0, codex-plugin-execution-reliability) (#776) | 0e519f715610 |
| 2026-09-12 | shipwright-project | fix Step 8 agent_docs file count (5 -> 3) (#751) | 67239669466d |
| 2026-09-12 | iterate | record deferred test-results-orphan triage card (#745) | 5c2f778e3c2a |
| 2026-09-12 | iterate | record operator's t4/t5/t8/t9 root-count waiver (#743) | 2e6189164db5 |
| 2026-09-11 | triage | clarify pending-delivery notice cannot flip a local decision (#731) | 93674fcefa03 |
| 2026-09-11 | iterate | survey FR-01.NN test seams for the req3-05 backfill campaign (t0) (#720) | 8aa946525121 |
| 2026-09-10 | — | document npx bootstrapper as the recommended plugins+WebUI install path (#714) | 35b9a643d822 |
| 2026-09-10 | triage | file three deferred follow-up cards from PR #702 (P3.6) (#708) | 8f78b93be251 |
| 2026-08-10 | — | remove expired refactoring-churn warning from README (#626) | 005f7bfe5843 |
| 2026-08-09 | — | add threshold-based guide to keeping token cost controllable (#621) | 58cda771438f |
| 2026-08-08 | — | track Codex operating policy (#612) | fd457249d575 |
| 2026-08-01 | readme | flag active refactoring window through Aug 10, 2026 | b0c3caf35946 |
| 2026-07-28 | planning | the quoted directive stops tripping the prompt scanner | 07cd445538db |
| 2026-07-28 | — | docs/ holds what someone wrote for someone to read (#493) | bebdc9a37e7e |
| 2026-07-28 | planning | record the confirmed admin bypass and the 11-commit drift | 6bb11960b39c |
| 2026-07-28 | planning | triage-delivery audit findings + queue/refresh handover | 1f8364b68017 |
| 2026-07-27 | guide | the finalization walkthrough ends at delivery, not at arming (#462) | eea6e1643388 |
| 2026-07-27 | campaign | correct the revert attribution in the REQ-3 ledger | ff8825879571 |
| 2026-07-21 | security | document operator-run converge for adopted repos (#420) | d9aa64b32f99 |
| 2026-07-09 | constitution | require plain-language questions to the user (#354) | f879a73a4903 |
| 2026-07-09 | claude-md | guide plain-language phrasing for questions to the user | 4daaa7d44b49 |
| 2026-07-02 | planning | phased diff/patch-coverage roadmap (trg-8fdebda3) (#305) | 892001e73858 |
| 2026-06-28 | lib | fix events_log lazy-import rationale (load_shared_lib isolation, not removed cycle) (#282) | faa96b699135 |
| 2026-06-24 | images | update command-center board screenshot (#275) | 4cfb9d2dc9e3 |
| 2026-06-21 | — | tighten the README hero and show what one iterate produces | 7cf1f4c6dadd |
| 2026-06-21 | guide | replace prose em-dashes with colons, periods, and commas | 3e7480ca3c09 |
| 2026-06-21 | readme | replace em-dashes with colons, periods, and commas | beed2062df8e |
| 2026-06-21 | — | trim em-dashes in the README and guide opening | 259ac75b9053 |
| 2026-06-21 | — | lead README and guide with the "keep context true" USP | 5ab1edb6556b |
| 2026-06-19 | readme | add "Who is it for?" personas and elevate the dogfooding proof (#268) | 5c40b22ba451 |
| 2026-06-19 | readme | move the iterate block to follow Initial Pipeline (#267) | 6a3b8c6c2bc3 |
| 2026-06-19 | — | drop "run it in your own terminal" as a second path (#266) | 31f212c81c2e |
| 2026-06-18 | readme | add /shipwright-iterate subsection, refresh Command Center caption (#265) | fbe825a1e6e0 |
| 2026-06-16 | — | lead README and guide openings with the brand tagline (#257) | f15b00bd432b |
| 2026-06-16 | guide | remove development-provenance references (#256) | b6b5e8a4c8de |
| 2026-06-14 | iterate | document interleaved-serial campaign run-model in guide (#247) | 767473d8ad21 |
| 2026-06-13 | hooks-and-pipeline | reconcile hooks.json format, registry & outbox matrix to shipped reality (audit-3 WP11a) (#232) | 8fe2d61eccfb |
| 2026-06-13 | skills | sync 6 stale SKILL.md/code/config items to the corrected guide (#231) | c2b6a2aa27c8 |
| 2026-06-13 | guide | correct 21 drifted claims via full code/ADR audit (#230) | c3ee79be6d31 |
| 2026-06-13 | install | end-to-end Get-Started + GitHub/auto-merge guide; sync plugin catalog (#228) | c35088825704 |
| 2026-06-13 | adopt | note CodeQL + AUTOMERGE_SETUP scaffolding in guide.md Chapter 3.5 | feebb2552c88 |
| 2026-06-11 | — | drop GPG/SSH commit-signing guidance (keyless workflow) (#192) | 489c615c385c |
| 2026-06-11 | triage | surface the git-tracked sensitivity rule at the add-triage CLI | 7b7b49c6d45e |
| 2026-06-11 | constitution | never put sensitive detail in git-tracked triage/campaign artifacts | bc7cd4f026ce |
| 2026-06-11 | triage | note force to_outbox=True for one-shot planning helpers | c3634c841fbe |
| 2026-06-07 | triage | document tracked triage.jsonl SSoT + commit canonical pile (campaign E) | e52985bc611e |
| 2026-06-06 | adopt | triage.jsonl is tracked, not gitignored (campaign D) | 7da2535718ef |
| 2026-06-05 | triage | reconcile B spec with the 8+8 machine-set (external review) | 3d78dcfbb726 |
| 2026-06-05 | campaign | normalize C1/C2 status to `complete`; C3 in review (#147) | 3593093e0851 |
| 2026-06-05 | compliance | document merged C1/C2 detective-audit realign + mark campaign rows done | 5b61555b6c9a |
| 2026-06-01 | claude-md | document gating ruff lint step in Development section (#133) | 74a3e0b241f4 |
| 2026-05-31 | iterate | fold Linux-CI discovery + cross-platform fixes into iterate artifacts | ef089eb6a64f |
| 2026-05-31 | conventions | record CI-coverage trap (shared/tests not run by CI) | afa728c11447 |
| 2026-05-29 | agent-docs | add guide-readme-refresh to architecture baseline | c78fd143ade3 |
| 2026-05-29 | agent-docs | refresh architecture.md + ADR INDEX for Campaign B baseline | 0241d58d3255 |
| 2026-05-27 | guide,readme | refresh for Campaign A+B + ADRs 060/061/062/089/090 | 25fd98826faf |
| 2026-05-27 | adr | mark ADR-090 split as permanent exception after re-evaluation | 7a77b290cef1 |
| 2026-05-26 | governance | public-launch hardening — Karpathy principles + Superpowers anti-slop PR template (P1.1, shipwright leg) | 396c56a768e3 |
| 2026-05-25 | constitution | extend §21 with anti-ratchet CI rule + exception ADR path | a8d498989ddd |
| 2026-05-23 | security | add suppression-syntax reference + link from SKILL.md | eb2fa64719b8 |
| 2026-05-21 | campaign | empirical-verification handover for B.2→C.3 (#64) | 376c870345c3 |
| 2026-05-21 | campaign | finalize artifact-polish state file (B.2→C.3 complete) (#63) | d27a8894f52e |
| 2026-05-21 | campaign | handover + state file for B.2→C.3 completion (#56) | 6e465a8793a5 |
| 2026-05-21 | test-status | record Phase 0d FAIL-row dismissals (shipwright) (#46) | f2a180edf5b7 |
| 2026-05-21 | spec | append FR-01.14 acceptance criteria for the artifact ingestion path | 861c0fd83d1d |
| 2026-05-16 | iterate | fix SKILL.md run_id format + stale F11 events.jsonl grep | 70f52f49f207 |
| 2026-05-16 | — | align ASCII pipeline diagrams with profile-driven deploy | bd5a0b955ef1 |
| 2026-05-16 | — | document performance budgets + honest deploy-target framing | c9a442e0c28e |
| 2026-05-16 | — | document the python-plugin-monorepo stack profile | 2e1f1fcec211 |
| 2026-05-16 | — | sync guide/README/CLAUDE.md — embedded terminal + recent commits | deab17166c93 |
| 2026-05-11 | triage | 1-pager + guide.md ch4.11 + hooks-and-pipeline registration (AC-9) | 3088691237f7 |
| 2026-05-11 | triage | plan iterate 1a (spec + mini-plan + external review) | 70bf312eabf7 |
| 2026-05-07 | guide | modernize Chapter 2 install section — marketplace CLI first, fresh-machine baseline per platform, restart-Claude-Code hint | c1ad0d2005c3 |
| 2026-05-06 | — | sync hooks-and-pipeline + guide + browser-fixer with F0.5 | e2e4a7517887 |
| 2026-05-06 | iterate | add F0.5 AC-shape rules to iteration-planning + conventions | 79e6de10f347 |
| 2026-05-06 | iterate | tighten SKILL.md around F0.5 (Phase Matrix, Step 9/11, template) | 8bca6d227c7c |
| 2026-05-06 | iterate | land F0.5 End-to-End Verification Gate spec | 3112e5b41ad4 |
| 2026-05-02 | changelog | add Added/Changed/Fixed fragments for self-adoption iterate | 38f35c9285df |
| 2026-05-02 | changelog | add Fixed fragments for adopt brownfield ADR + H3 canon | 3f52f7938741 |
| 2026-05-01 | changelog | record compliance Sub-Iterate C drop (F4 backfill) | 12814ea67cf6 |
| 2026-05-01 | changelog | record adopt-security-scaffolding iterate | fa830e3b4c40 |
| 2026-05-01 | security | promote ci-integration to docs/security-ci-setup.md | d3fb84a26020 |
| 2026-05-01 | changelog | backfill 19 unreleased drops for v0.10.1..b889c38 | be72132b181b |
| 2026-04-30 | deploy | extract universal rollback discipline from Jelastic implementation | c68eea0384cd |
| 2026-04-30 | guide | align persona section with live website | 25c893305d33 |
| 2026-04-30 | — | add plain-language index for industry terminology | 3fdf24bbbeb1 |
| 2026-04-30 | — | add harness/discipline-layer positioning and persona descriptor | 4245748ad394 |
| 2026-04-30 | run | clarify run as pipeline initializer, reserve orchestration for pipeline concept | 5b38eddc9476 |
| 2026-04-30 | security | document CI-only security target operating model | b9f2dbf6c3d7 |
| 2026-04-30 | migration-ref | refresh commit hashes after email-rewrite | e3df871838c7 |
| 2026-04-29 | changelog | record config-jsons deferral + toolcall-counter rename | a9a4be9caebe |
| 2026-04-29 | migration-ref | defer shipwright_*_config.json migration with trigger list | bb98f9f35e5a |
| 2026-04-29 | changelog | drop for bare-token Claude-instruction leak fixes | 9fbae6d143a1 |
| 2026-04-29 | plugins | fix bare-token Claude-instruction leaks from planning + agent_docs migrations | 3636b24b925c |
| 2026-04-29 | migration-ref | cleanup stale candidate list + add migration awareness for user-projects | 66ded1cb1484 |
| 2026-04-29 | changelog | record compliance/ -> .shipwright/compliance/ migration | d6b282867590 |
| 2026-04-29 | migration-ref | add Lesson 30 + Pre-G belt-and-suspenders trace | 3595786ed476 |
| 2026-04-29 | migration-ref | add compliance migration to artifact-migration reference | ffaa0b49b816 |
| 2026-04-29 | migration | add user-facing compliance relocation guide | 6398642896ef |
| 2026-04-29 | — | migrate compliance/ to .shipwright/compliance/ in user-docs | 8e8596176090 |
| 2026-04-29 | plugins | migrate compliance/ to .shipwright/compliance/ in plugin SKILLs | 335b1d9580f3 |
| 2026-04-28 | security | per-scanner exclusion contract — Pfad B' Doku-Sync (H.B' + H.C) | 4b348ad7bd9d |
| 2026-04-28 | migration-ref | document agent_docs relocation in artifact-migration reference | 8ad450a1b1d7 |
| 2026-04-28 | migration | add user-facing agent_docs relocation guide | 1744bff19434 |
| 2026-04-28 | — | migrate agent_docs templates + public docs to .shipwright/agent_docs | e0dd9bc4b0c4 |
| 2026-04-28 | plugins | migrate agent_docs prose to .shipwright/agent_docs | 9dc880db634c |
| 2026-04-27 | migration-ref | document designs relocation in artifact-migration reference | 28547188f83a |
| 2026-04-27 | plugins | migrate designs/ -> .shipwright/designs/ in plugin prose | 32388fd18602 |
| 2026-04-27 | changelog | tag drops with [iterate-name] prefixes for grouping | 1172a938739f |
| 2026-04-27 | changelog | drops for the two newly-merged branches | 9722576e9a6b |
| 2026-04-27 | changelog | planning relocation drops (Sub-Iterates A-G) | ad4b92c1bc92 |
| 2026-04-27 | migrations | artifact-migration reference doc + chain-helper allowlist (Sub-Iterate G of 7) | 2466b002bcc4 |
| 2026-04-27 | — | sync guide and hooks reference with current pipeline shape | a1b23c871989 |
| 2026-04-26 | guide | add reading-order chapter for external devs | d4778329d433 |
| 2026-04-26 | — | refresh Command Center section in guide and README | e8d1d52b7e7e |
| 2026-04-25 | guide | document --mode code external review + cascade wiring | ea297d2f7f31 |
| 2026-04-24 | iterate | replace B1a prose with list_iterate_branches helper | e15c6c084b38 |
| 2026-04-24 | readme | surface parallel-worktree workflow in Command Center setup | 2758a7b1fc8c |
| 2026-04-24 | webui, guide | honest parallel-worktree language + cache-drift pitfall | 110c5f9cec66 |
| 2026-04-24 | webui | changelog drop for tasklist-card-width hotfix | 2e8d5d9503a6 |
| 2026-04-24 | webui | changelog drop for last-prompt hotfix | 88a0725d6f18 |
| 2026-04-24 | webui | ADR-058 — three-fix bundle (status, padding, system pills) | ab649584b042 |
| 2026-04-23 | changelog | consolidate hotfix chains in [Unreleased] | 321d1d51840b |
| 2026-04-20 | — | refresh README + guide.md intro for post-pivot Command Center | 2f20c748de60 |
| 2026-04-20 | webui | iterate 2.4 — sync CLAUDE.md + ADR-035 | 3b02b0fd5efa |
| 2026-04-20 | adopt | new chapter 3.5, Appendix B entry, hooks registry, marketplace | 34bad22d85e8 |
| 2026-04-19 | compliance | finish plan v7 doc sweep (mermaid, phase-gate, Appendix B) | 77219038afb2 |
| 2026-04-19 | compliance | plan v7 Option Z — guide + hooks-and-pipeline + orphan deletion | daae228bb062 |
| 2026-04-17 | iterate14.13,changelog | concrete model id + spawn UX entry | 00a72f200d14 |
| 2026-04-17 | iterate14.12,changelog | mid-task model switching + defaultMode hydration entry | b9750001f4fb |
| 2026-04-16 | iterate14.11,changelog | task detail header pause indicator entry | 7c2d03fbc3cd |
| 2026-04-16 | iterate14.10,changelog | iterate 14.10 hotfix entry | 6111cd6a037f |
| 2026-04-16 | iterate14.9,changelog | iterate 14.9 omnibus entry | d96688e49503 |
| 2026-04-16 | iterate14.8,changelog | iterate 14.8 omnibus entry | f592aba9f13a |
| 2026-04-15 | iterate14.7,changelog | iterate 14.7 omnibus entry | 1b7c832a21a2 |
| 2026-04-15 | iterate14,changelog | iterate 14 omnibus entry + project plugin uv.lock | 41f10c96c438 |
| 2026-04-15 | shared,test,changelog | iterate 12.6 — canon coverage matrix + guide updates + test drift fix | f2e5229c34ec |
| 2026-04-14 | iterate13 | ADR-026 — chat protocol fix + turn lifecycle store | a63b3995ce51 |
| 2026-04-13 | guide | fix What to Expect and remove phantom /shipwright-sync | 374d34472d72 |
| 2026-04-13 | readme | credit superpowers and agent-skills as inspiration | 350f8e78d3c5 |
| 2026-04-13 | — | refresh README, guide, CLAUDE.md for Early Access first impression | 6c7e7ae4ab7f |
| 2026-04-13 | iterate | reorder finalization so F6 no longer needs an amend | fa0cb7a09555 |
| 2026-04-11 | constitution | clarify test case generation in self-healing rule | f20d4677c5ba |
| 2026-04-11 | — | track agent_docs, planning, designs, and configs in git | 5bf0e0cfb3f2 |
| 2026-04-05 | — | strengthen guide intro, add integrated learnings, add visual testing | 90a5357ee06e |
| 2026-04-05 | — | update guide.md for shipwright-iterate v0.3.0 | d127733836ca |
| 2026-04-04 | — | add Integrated Learnings section to README | eaa92dec278a |
| 2026-04-03 | readme | add shipwright-preview to skills table | a8c640a7dde2 |
| 2026-04-02 | — | replace verbose README and setup-guide with lean README linking to docs/guide.md | 5a8a48bff3e1 |
| 2026-04-02 | readme | credit Claude Code source code leak for constitution learnings | 08ce2c57f8eb |
| 2026-04-02 | constitution | add agent reliability rules from Claude Code leak learnings | c3e753b2fc4c |
| 2026-04-02 | — | clarify context reset options in troubleshooting | 7063119a8683 |
| 2026-03-30 | build | add instructions for capturing test counts and review findings | 43f1e1699f4f |
| 2026-03-29 | test | replace security placeholder with reference to shipwright-security | de674190b430 |
| 2026-03-28 | — | widen pipeline diagram boxes to prevent line wrapping | c91df0a4f1f0 |
| 2026-03-28 | — | add design phase section with snippet system and review workflow to README | 1aa1db584ba4 |
| 2026-03-28 | — | fix Mermaid extension author in setup guide | 5da73f73e0fd |
| 2026-03-28 | — | update setup guide for .env-based API key configuration | 3b8d925efbd4 |
| 2026-03-27 | — | add shipwright-security to README pipeline, skills table, and architecture | 3bbc452d6129 |
| 2026-03-21 | — | fix ASCII pipeline diagram alignment in README | 1c0212221382 |
| 2026-03-21 | — | update setup guide with marketplace installation for VSCode Extension | f98be14e5434 |
| 2026-03-21 | — | update guide with update instructions + dev workflow | 32935577650e |
| 2026-03-21 | — | expand README with pipeline diagram, architecture, and quality gates | 377dc2141b3d |
| 2026-03-20 | — | add README.md for GitHub repo | 853c8f930132 |

### Refactoring (refactor) — 113 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-12-02 | — | bring CLAUDE.md under 200 lines and split oversize files outside the changelog plugin (#1163) | 32fbe84ab869 |
| 2026-11-28 | paths | route root-file joins through path(), guard against new joins (R1b) (#1120) | 25f4e6b91a2e |
| 2026-11-27 | paths | one resolver object, pointer-stub recogniser, known-location helpers (R1a) (#1115) | 8c8c9c806b05 |
| 2026-11-25 | review | bump external review + Codex transport to GPT-6.2 Sol (#1106) | 06fe74f928c5 |
| 2026-11-21 | paths | one resolver for the root shipwright_* files (R0b) (#1089) | 1f0dc17c8b38 |
| 2026-11-13 | events | move event folders under .shipwright/events/ (#1054) | aec0284d896a |
| 2026-11-12 | tests | split the release-fold tests so both files stay under the size limit (#1045) | 987e2e5ce104 |
| 2026-11-11 | iterate | make the finalization prose and verifier hint layout-neutral (#1037) | c689c249ad19 |
| 2026-10-31 | catalog | tidy mixed ACs and rename command-named FR titles (baseline-package P5) (#960) | 726aa32a758e |
| 2026-10-29 | e2e | harden resume identity, run lock and board checks (E6 follow-ups) (#951) | c28211ddefc2 |
| 2026-10-25 | profiles | harden the stack-profile python guard and settle the S5 hand-offs (#908) | f77a4446f61a |
| 2026-10-24 | run,shared | extraction for headroom (campaign A2, behaviour unchanged) (#900) | cd5a854c16c0 |
| 2026-10-11 | adopt | stop scaffolding the Claude-Code-Review workflows (#887) | 4b4c85ef621c |
| 2026-10-09 | iterate | move four long SKILL.md paragraphs into references (#872) | 95766a98568c |
| 2026-10-09 | finalization | close the accepted limits of the claims-hardening U5/U6 gates (#864) | 2d14307ddc97 |
| 2026-10-02 | f0 | retry only the red tests of a unit that failed in parallel (#831) | 464b99c8be24 |
| 2026-10-01 | review | Codextender spawns reviewers via Agent tool; architecture review no longer skipped (#827) | 49bbac5e50f0 |
| 2026-09-30 | review | bump external review + Codex transport to GPT-6.1 Sol (#825) | 2694d002a2c5 |
| 2026-09-29 | hooks | PEP 723 inline metadata on every uv-run hook entry point (#816) | 9763b2f2f858 |
| 2026-09-24 | review | rename retired/bumped model identifiers (#795) | d8793b446cbf |
| 2026-09-21 | shared | pin Codex review dispatch reasoning effort, cut TOML generator (M4) (#779) | 25020f59df64 |
| 2026-09-20 | verifiers | extract shared rollout-transition commit resolver (#778) | ae515b6d09ee |
| 2026-09-12 | iterate | raise ITERATE_RETENTION from 50 to 200 for branch-concurrency headroom (#738) | 90f43f3ce22a |
| 2026-09-10 | iterate | anchor Layers-promotion to the newest verified ancestor (P3.4c) (#717) | b77f42a62efe |
| 2026-09-09 | compliance | strip minted [ACnn] marker at lib.fr_criteria's own seam (#695) | 57373430ad09 |
| 2026-08-31 | security | swap Tier-3 PR-review gate to DeepSeek with reused ZDR routing (#666) | c50bdd7fecd5 |
| 2026-08-27 | discovery | S2b pass C -- explicit finding, include_iterate convergence, posix separators (#660) | 396067c331f7 |
| 2026-08-17 | iterate | gate FR-declaring events on real test evidence (#642) | 274be817157e |
| 2026-08-13 | triage | cap detail at 6000 chars across schema and write paths (#634) | 5c6abb295795 |
| 2026-08-08 | events-context | backfill selection keys from git history (#602) | 535d9f938bf8 |
| 2026-08-08 | triage | merge sweep_outbox's duplicate git-state predicates into main_tree_guards (#594) | 77c1ea2eee64 |
| 2026-08-05 | iterate | split oversize iterate-entry encoding test file (#568) | 9b4e91de7f97 |
| 2026-08-05 | ci | bump github/codeql-action from v3 to v4 (#561) | c657e29cb8eb |
| 2026-08-03 | dev-server | centralize path derivation (#538) | 4cb281da6847 |
| 2026-08-02 | phase-quality | derive engagement from phase tasks (#529) | 4efca0709971 |
| 2026-07-27 | test | split the close-missing floor cases out of the CLI test file (#478) | f7eee6f4b3a9 |
| 2026-07-27 | test | split the close-missing floor cases out of the CLI test file (#478) | cf6d326b5011 |
| 2026-07-27 | shared | split git resolution out of source_state (300-LOC compliance) (#451) | 3cdca5cfc884 |
| 2026-07-21 | adopt | route the eight scaffolders through one guarded shared/ loader (FR-01.13) (#423) | 736fc8d1712c |
| 2026-07-20 | requirements | one catalog, stated once in plain language (campaign S6) (#414) | be2561caccd3 |
| 2026-07-20 | requirements | one FR-table shape from both generators (campaign S5) (#413) | 5eef5076242c |
| 2026-07-20 | shared | one header-driven FR-table reader replaces five parsers (#412) | 227a525e4549 |
| 2026-07-20 | compliance | derive the traceability namespace from the FR id (schema 2 to 3) (#411) | 121d850e81e5 |
| 2026-07-19 | shared | one parameterized planning-discovery walk for all 15 call sites (#410) | 11d79f561eb3 |
| 2026-07-18 | tests | split test_triage_repair.py under the 300-LOC gate (#400) | c741f46bcf80 |
| 2026-07-15 | iterate | parallelise the F0 verification gate without weakening it (#371) | 0befc7d075be |
| 2026-07-07 | coverage | route the monorepo's own diff-coverage gate through the shared action (Stage 3) (#340) | 863dd8aec9cb |
| 2026-07-07 | coverage | extract the diff-coverage gate into a shared composite action (Stage 1) (#338) | 546ae678f711 |
| 2026-07-07 | security | route GH-owned action-tag checks through the shared predicate (#337) | 3b511e0578bc |
| 2026-06-28 | hooks | drop mtime timestamp-drift detector from check_drift.py (#287) | 9cde2be5e20c |
| 2026-06-28 | codeql | break 3 import cycles via neutral leaf modules + fix 2 mixed-returns (#281) | 07eb0841c26d |
| 2026-06-20 | triage | dedup aggregate_triage Stop regen across the plugin fan-out (#270) | 019778a14927 |
| 2026-06-14 | hooks | consolidate fan-out via once-per-event guard + session-state phase resolver (#250) | e6e5e4b91764 |
| 2026-06-14 | iterate | interleaved-serial as the single campaign default (retire end-stage drain) (#246) | 2ec6e2be8bfa |
| 2026-06-13 | triage | stop the iterate pipeline from filing triage about current-run work (#243) | 0f85ff5b892f |
| 2026-06-13 | verifiers | fold spec_checks git wrappers into git_helpers (campaign C) (#242) | 9f7e48cebe3e |
| 2026-06-13 | iterate | unify simplify gate with the reducibility catalog (one shared tool + vocabulary) (#241) | c7389dfa699c |
| 2026-06-13 | events | dedup read_events into a single lib.config SSOT (#240) | 2d5aad4c753e |
| 2026-06-13 | shared | extract duplicated _FileLock into lib/file_lock.py (campaign A) (#239) | b8050b57b2c9 |
| 2026-06-13 | bloat | extract risk detectors + integration-coverage verifier into dedicated modules (#225) | 3c18fc6d9efd |
| 2026-06-12 | lib | relocate resolve_main_repo_root to lib/repo_root.py with back-compat re-export (#221) | 23dbc8403825 |
| 2026-06-12 | agent-docs | compact backlog to one-line pointers + retire convention-routing fallback (#211) | 16138390ad5f |
| 2026-06-12 | hooks | consolidate project detection onto one canonical predicate (#209) | 62eb99264b7f |
| 2026-05-26 | run | split orchestrator.py (983 LOC) into orchestrator_pkg/ (Campaign B5) (#102) | 46031f3a9ab9 |
| 2026-05-26 | shared | split dev_server.py (997 LOC) into 10-file package (Campaign B B4) (#101) | fd6c5585e97c |
| 2026-05-26 | shared | split phase_quality.py (1108 LOC) + add bloat column to Compliance Dashboard (Campaign B B3) (#99) | 14b24e9346dd |
| 2026-05-26 | triage | split github_triage.py (929 LOC) into a 7-file package (#98) | 74d4cf0441ed |
| 2026-05-26 | compliance | split data_collector.py (1559 LOC) into collectors/ package (#97) | 238966c1d483 |
| 2026-05-26 | shared | introduce shared/contracts/* cross-plugin contract surface (Campaign B B8) (#96) | 347821e21256 |
| 2026-05-26 | plan | split SKILL.md 581->300 LOC + 5 references (Campaign B B1.plan) (#95) | 54f6267e68bf |
| 2026-05-26 | project | split SKILL.md 612->229 LOC + 9 references (#94) | 5404a57e73ac |
| 2026-05-26 | design | split SKILL.md 695->297 LOC + 12 references (#93) | 872648464148 |
| 2026-05-26 | adopt | split SKILL.md 848->264 LOC + 14 references (#92) | a49774eb58ea |
| 2026-05-26 | test | split SKILL.md 986->253 LOC + 20 references (Campaign B B1.test) (#91) | af84f57920a3 |
| 2026-05-26 | build | split SKILL.md 1162->291 LOC + 8 references (#90) | 21496630a572 |
| 2026-05-26 | iterate | split SKILL.md 1709->295 LOC + 26 references (Campaign B B1.iterate) (#89) | 7c96e0924e5b |
| 2026-05-23 | verifier | design checks skip on scope=library projects | c7b1b29e5778 |
| 2026-05-23 | compliance | single-producer + snapshot-provenance audit | 2e4048bc11cf |
| 2026-05-22 | security | replace 4 dynamic __import__ calls with normal imports | d67b6f02d3bf |
| 2026-05-11 | tests | centralize CI-discipline helpers + Self-Review § 8 probe | 16618252250b |
| 2026-05-11 | tests | hard-fail silent skips in CI + add Step 6 governance rules | 20c2e48e7bea |
| 2026-05-02 | repo | post-adoption framework cleanup (Sub-1A through 1D) | 3db485b24305 |
| 2026-04-29 | toolcall-counter | rename .shipwright_toolcall_count to .shipwright/toolcall_count | 1b2d6f0ab9b7 |
| 2026-04-29 | shared | add compliance to drift_parsers HIDDEN_DIR_DEFAULTS marker | 57c11809fd67 |
| 2026-04-29 | plugins | migrate compliance/ to .shipwright/compliance/ across plugins | 5a9ba0ecdc31 |
| 2026-04-29 | shared | migrate compliance/ to .shipwright/compliance/ in shared/ python | f6be00663dfc |
| 2026-04-28 | security | add .worktrees to scanner exclusion list (H.D.5 benchmark fix) | 530b2f72fe8f |
| 2026-04-28 | security | per-scanner exclude lists, drop blanket _DEFAULT_EXCLUDES | 972470b41ef0 |
| 2026-04-28 | shared | mark agent_docs in drift_parsers HIDDEN_DIR_DEFAULTS | 10e1f6527368 |
| 2026-04-28 | plugins | migrate agent_docs paths to .shipwright/agent_docs | c009a0add4e2 |
| 2026-04-27 | shared | migrate agent_docs paths to .shipwright/agent_docs | ca0fd19ea6e4 |
| 2026-04-27 | templates,docs,tests | migrate designs/ -> .shipwright/designs/ (E) | bbd56d4a2cd1 |
| 2026-04-27 | plugins | migrate designs/ -> .shipwright/designs/ in plugin scripts + tests | b39407f02a7b |
| 2026-04-27 | shared | migrate designs/ -> .shipwright/designs/ in shared verifiers + tests | 80e40be009d3 |
| 2026-04-27 | shared,docs | planning -> .shipwright/planning hard cutover (Sub-Iterate F of 7) | cf193f9b8d11 |
| 2026-04-27 | templates,docs,integration-tests | migrate planning/ -> .shipwright/planning/ in templates + docs (Sub-Iterate E of 7) | 6b1418bac071 |
| 2026-04-27 | plugins | migrate planning/ -> .shipwright/planning/ in plugin prose (Sub-Iterate D of 7) | 7b33dc2168d3 |
| 2026-04-26 | plugins | migrate planning/ -> .shipwright/planning/ in plugins (Sub-Iterate C of 7) | 3c64a7117f87 |
| 2026-04-26 | shared | migrate planning/ -> .shipwright/planning/ in shared/ (Sub-Iterate B of 7) | a056d41b9a70 |
| 2026-04-26 | security | move report dir to .shipwright/securityreports/ | b8fc2436d1ea |
| 2026-04-25 | shared,plan,iterate | extract external review machinery to shared/ | a7ec22c7e4bf |
| 2026-04-24 | webui | profile-loader 3-tier cascade + bundled profiles snapshot | 4775a8816048 |
| 2026-04-23 | webui | chat-livetest-2 — 4 follow-ups to ADR-055 live-test | da464b46e5c3 |
| 2026-04-23 | webui | chat-followups — 4 follow-ups to ADR-054 chat-rendering-polish | 11aaba3b8970 |
| 2026-04-19 | run | remove compliance from PIPELINE_STEPS + loud-fail + legacy migration | 1d0303b964aa |
| 2026-04-18 | webui/chat | sub-iterate A — assistant-ui renderer foundation | 7d7d7cf2175b |
| 2026-04-16 | hooks,run | consolidate capture_session_id + remove deprecated run-iterate scope | f2a69630d826 |
| 2026-04-15 | build,docs | iterate 12 followups — handoff consolidation + two-histories doc | bcd3841d90c6 |
| 2026-04-14 | webui | remove effort/thinking-depth UI and wire-through entirely | 5278170c7dab |
| 2026-04-11 | — | replace screenshot-based visual comparison with code-based design fidelity analysis | 9bfc656df8a2 |
| 2026-03-30 | env | load all env vars from project .env.local instead of plugin root | d65db6d7ad30 |
| 2026-03-30 | env | consolidate plugin env vars into single .env.local | 4a9267b522fb |
| 2026-03-28 | — | unify decision log to shared ADR format across all phases | 2851babbbcfa |

### Tests (test) — 69 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-12-02 | hooks | the hook matrix runs the project states (R1e-2b) (#1169) | 3840c54096cf |
| 2026-12-02 | paths | every registered hook runs against the R3 layout in a test; a probe runs old versions (R1e-1) (#1160) | 39b076ba324a |
| 2026-12-02 | changelog | the golden replay runs the live merge line; AC16 gets replay scenarios (D116, U8b) (#1156) | 703f0e3fcec6 |
| 2026-11-27 | changelog | stop-3 re-pin with the D107 scenarios and the current prose (D99), stop-3 report (#1113) | 1745bfaf1cc0 |
| 2026-11-23 | changelog | freeze the pytest config and the live prose; record stop-2 decisions F1b, F7, F10 (#1096) | 0c026e314e4a |
| 2026-11-23 | changelog | freeze the changelog pilot at stop 2 with a reusable golden-lock writer (P2-op) (#1095) | d71c875267c9 |
| 2026-11-19 | testkit | reclassify the six harness meta-test files as infrastructure (covers_none) instead of a stand-in requirement tag (#1084) | 63edf6aed574 |
| 2026-11-18 | testkit | harden the promise-lock hash helper and strengthen the weak promise tests (#1081) | 76772e8af163 |
| 2026-11-18 | changelog | promise tests, promise list, judgement scenarios and promise-lock hashing helper (P2p) (#1080) | a972bc4f56e0 |
| 2026-11-17 | changelog | scenarios S10-S19, close-phase replay, coverage checks and seeded regressions (P2b2) (#1079) | aa5cf5efedcd |
| 2026-11-17 | iterate | move reviewer-notes and never-bypass-hooks criteria to FR-01.11, check hook bypass by behaviour (#1074) | dee4b7519641 |
| 2026-11-07 | e2e | resume restarts the dead session; pidfile and f-string check defects (#1010) | 4803f7eb898c |
| 2026-11-07 | events | full-system scenarios, benchmark, rollback rehearsals and flip-readiness note (S8) (#1009) | 221296c0261c |
| 2026-11-01 | e2e | S05 proves the build kept the shipped recorded answers byte for byte (#973) | b0f15163998c |
| 2026-11-01 | e2e | social-engagement-real ships its recorded answers, summary rule and reply-draft template (#971) | 0377aae0c53c |
| 2026-11-01 | e2e | social-engagement-real mockups carry sample text at recorded length (#970) | b4d2cc695d4b |
| 2026-10-26 | e2e | test harness for automating the Shipwright run (operator E2E through the WebUI) (#928) | c3c1a91678bd |
| 2026-10-08 | finalization | one integration scenario breaks each finalization gate in isolation (U11) (#856) | 5eb4fe2d20ac |
| 2026-10-08 | ci | let version-pinning tests accept a newer action major (#855) | a15da2f952ef |
| 2026-09-16 | iterate | backfill AC-proving tests for FR-01.15/17/19/20 (req3-05 t9, final unit) (#760) | 49a7bd998f8b |
| 2026-09-16 | compliance | drift tests for the 19 judgement-line AC-evidence rows (req3-06 e6) (#763) | 0e2a57ee7cd3 |
| 2026-09-16 | triage | AST meta-test gate closes FR-01.14 row #1's producer contract gap (req3-06 e5) (#762) | b8f4a18c9d3b |
| 2026-09-15 | iterate | backfill AC-proving tests for FR-01.01/FR-01.05/FR-01.12/FR-01.13 (req3-05 t8) (#757) | 7a32a7b36a98 |
| 2026-09-13 | compliance | bind acceptance-criteria-proving tests for FR-01.10 and FR-01.18 (21/22 ACs) (#756) | 6eacd1db99c3 |
| 2026-09-12 | iterate | backfill AC-proving tests for FR-01.02/FR-01.16 (req3-05 t6) (#753) | 7732b75fb285 |
| 2026-09-12 | iterate | backfill AC-proving tests for FR-01.08/FR-01.09 (req3-05 t5) (#747) | c82c370fbf20 |
| 2026-09-12 | iterate | backfill AC-proving tests for FR-01.06/FR-01.07 (req3-05 t4) (#744) | 60f950bdb62f |
| 2026-09-12 | iterate | backfill AC-proving tests for FR-01.03/FR-01.04 (req3-05 t3) (#741) | 5ff3c7b3a074 |
| 2026-09-12 | iterate | backfill AC-proving tests for FR-01.14's 29 unbound ACs (#735) | 0cea788134a5 |
| 2026-09-11 | iterate | backfill AC-proving tests for FR-01.11's 27 unbound ACs (#730) | 76ca8abd3d88 |
| 2026-09-10 | requirement-elicitation | drift-pin Sec.0/Sec.4/Sec.5 rules (P4.4) (#710) | 15929f80801b |
| 2026-09-10 | elicitation | discover requirement-elicitation citing docs dynamically (P4.3) (#709) | 439ab768fbbc |
| 2026-08-26 | compliance | pin fr_criteria.py parsing widenings, fix table description exemption (#650) | ec777034800c |
| 2026-08-10 | shared | normalize Windows worktree path aliases (#628) | 5243930c7299 |
| 2026-08-09 | security | cover review_record_tier CLI path and needs-review label (#624) | e425fb14795f |
| 2026-08-03 | hooks | stabilize concurrent rearm timing (#542) | b811ef6988c2 |
| 2026-08-02 | compliance | the evidence refresh is driven through its real producer (#528) | 0797067b1494 |
| 2026-07-29 | security | the path filter's reliance on git quoting is written down, not assumed (#500) | bbfdb5b91990 |
| 2026-07-27 | shared | split the source-state suite along its three seams (#449) | ecade7e6225e |
| 2026-07-22 | traceability | normalize an inline dynamic import to clear a benign prompt-scan finding (#426) | 4a0b6d025cb7 |
| 2026-07-19 | requirements | golden corpus freezing discovery + parser behaviour, bugs included (#403) | 76d97ec06fe6 |
| 2026-07-08 | run | single-session E2E integration + cross-surface capstone (SS7) (#352) | aa385b3dcd02 |
| 2026-07-06 | coverage | replay the diff-coverage gate against the last 5 real monorepo PRs (#329) | ccb22388bb9b |
| 2026-07-05 | grade | import engine_bridge normally in authoritative tests (#321) | 4d21fdc9ba1a |
| 2026-06-22 | security | enforce scoped + time-bounded accept-discipline for .trivyignore.yaml (#274) | 5f16590eb98d |
| 2026-06-12 | merge | end-to-end parallel-merge cascade integration test (#215) | 5321dfaf2b46 |
| 2026-06-11 | campaign | drop tracked-campaign guard now that campaigns are local-only | a8abe956570e |
| 2026-06-08 | triage | empirical verification gate for outbox sweep/GC (>=200 real concurrency trials) | 41127433617a |
| 2026-06-01 | — | assert upload-sarif on the real uses: line, not a stale comment | 2219ccea8729 |
| 2026-05-31 | ci | move integration-gate guard into a CI-run dir (integration-tests/) | f8ab94fd1d85 |
| 2026-05-31 | ci | pin integration-step no-swallow invariant; correct completeness ledger | 21e2f810dab7 |
| 2026-05-31 | iterate | pin type-robustness edges of the completeness gate (asymptote probe) | 3dfffc8791d2 |
| 2026-05-30 | compliance | record integration-tests pass (136) for the framework-wide resolver change | 1d876b09301f |
| 2026-05-30 | shared | align stale record_event tests to the C.1 FR-gate | d954c492cd64 |
| 2026-05-18 | security | make test_explicit_name_not_in_registry hermetic | 77bcc9803039 |
| 2026-05-07 | hooks | unwrap top-level hooks key in tests that read plugin hooks.json | c58e112027cd |
| 2026-05-06 | iterate | backfill F0.5 empirical-test coverage (plan §V follow-up) | 531171c61fad |
| 2026-04-30 | adopt | tighten 3 confidence gaps from self-review | 230f3d28abcb |
| 2026-04-29 | plugins | migrate compliance/rtm.md mock fixture to canonical path | 50d1d866b113 |
| 2026-04-28 | security | tighten smoke-test skip semantics + clarify gitignore-snippet scope (H.E review-fix) | eb43c26f82e4 |
| 2026-04-28 | security | real-scanner smoke tests for per-scanner exclude contract (H.D) | a4d6b861f6a3 |
| 2026-04-28 | shared | Layer 6 constants-vs-manifest cross-validation | 95686c76ca7d |
| 2026-04-25 | run | hook-chain integration test (SessionStart → UserPromptSubmit → Stop) | 2a793254c1ae |
| 2026-04-24 | shared | unit + slow integration coverage for list_iterate_branches | eba99eb7d59c |
| 2026-04-24 | shared | vite config HMR pinning + companion invariants tripwire | e2d2f2d51447 |
| 2026-04-24 | — | concurrency regression guards for iterate/phase writers (slow) | 1df780b4fd7a |
| 2026-04-20 | webui | iterate 2.5 — bump spec 33 + 37c tolerances for full-suite | 71bdc564d077 |
| 2026-04-11 | — | complete test phase — 299 unit tests, 5 E2E tests, smoke PASS | e843d458942d |
| 2026-04-11 | e2e | set up Playwright with E2E specs and smoke test results | cba0fd6e9012 |

### CI/CD (ci) — 22 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-11-06 | — | run the test tiers as two parallel jobs behind one fail-closed required check (#1002) | 9066f0d42b7e |
| 2026-11-06 | windows | run Windows Tests on PRs only when they touch what it tests (#1000) | c05a48634732 |
| 2026-09-28 | — | remove temporary Ubuntu 26 runner validation workflow (#809) | ae2f2baabb24 |
| 2026-09-28 | — | add temporary Ubuntu 26 runner validation workflow (#808) | eaaf04685a83 |
| 2026-07-30 | probe | a deploy key can write to main; probe removes itself | 86a948ac4add |
| 2026-07-30 | probe | can a deploy key write to protected main? | 97c9eb93d7cc |
| 2026-07-29 | probe | remove the Actions-bypass probe | 8f28d73b0c06 |
| 2026-07-29 | probe | measure whether the Actions app can bypass main-protection | 55b628aacf7b |
| 2026-07-29 | probe | remove the throwaway token probe | 1e4dd9095498 |
| 2026-07-29 | probe | separate token-write refusal from ruleset refusal | 2a5b7d35e4c0 |
| 2026-07-29 | probe | can the refresh token write to the protected branch? | ab91f6b543dc |
| 2026-07-06 | coverage | flip the diff-coverage gate to hard-block (< 80% changed-line coverage blocks merge) (#330) | d22111eac8c6 |
| 2026-07-06 | coverage | prove the diff-coverage gate bites via a tested --fail-under entrypoint (Phase-4 hardening) (#328) | ec73bfffb9de |
| 2026-07-06 | coverage | diff-coverage warn-only --fail-under=80 gate (Phase 4) (#324) | 881b1281e866 |
| 2026-07-01 | security | least-privilege GITHUB_TOKEN permissions per workflow (#299) | be0d1e7774c0 |
| 2026-06-05 | security | scope self-scan to shipped code (exclude tests/) | b49fa41db2ae |
| 2026-06-05 | security-template | checkout at fetch-depth 1 (no scanner reads git history) | f6dd93918acf |
| 2026-06-01 | — | pin third-party actions to SHA and verify gitleaks download integrity | 32bc15a5aa01 |
| 2026-05-31 | — | descope shared-tests to non-gating tracked-debt (Linux-portability) | e1d016e0e848 |
| 2026-05-31 | — | add CI gate-coverage guard and harden workflow gates | ae35cd199c99 |
| 2026-05-31 | — | run shared/ test suites in CI via per-dir invocations | eb68b567899d |
| 2026-05-31 | integration | gate integration-tests step on failure; fix F821 in events-log test | 83d68709d125 |

### Other (other) — 12 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-11-02 | — | iterate/s05 header read false positive (#976) | 6a3f3d07062f |
| 2026-09-26 | — | Revert "docs(shared): note held_merge_reconciliation.py is exercised by the R5b merge lane (#801)" (#803) | 2397f8c08e78 |
| 2026-09-16 | — | iterate/codex light shipwright (#759) | 168a40c79606 |
| 2026-07-15 | — | fix(phases)!: detect invocation mode from the dispatch token, not the never-advanced v1 current_step (#372) | d76970e82cf4 |
| 2026-07-14 | — | refactor(run)!: single_session is the sole pipeline mode; remove the external per-phase-session engine (#369) | aef19f2c1668 |
| 2026-04-24 | — | feat!: extract WebUI into own repo (shipwright-webui) — v0.4.0 | 47cacebb2a24 |
| 2026-04-23 | — | iterate 3.9 — E2E spec backlog cleanup + TaskCard menu-bubbling fix (#9) | 514ec0b55a92 |
| 2026-04-22 | — | iterate 3.8 — post-iterate-3 cleanup (E2E + scrollbar gutter) (#8) | 8a1950a50ee1 |
| 2026-04-17 | — | poc: assistant-ui migration probe (branch poc/assistant-ui-migration) | 742468d29706 |
| 2026-04-04 | — | Revert "docs: add Integrated Learnings section to README" | 9ede83209202 |
| 2026-04-04 | — | Revert "fix: rename skill dirs to full plugin name for clean slash-command display" | 1545b4b2c522 |
| 2026-03-21 | — | revert: restore full skill names in SKILL.md frontmatter | 05c0d5ce7566 |

### Performance (perf) — 3 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-11-30 | tests | cheaper slow shared tests, one git process per fold, Windows CI legs from the CI group map (#1148) | 2cfa85235e7a |
| 2026-11-30 | changelog-tests | copy a per-process template scratch project; warm_uv fills the offline cache (#1145) | 268556756b79 |
| 2026-08-08 | ci | collapse Windows test provisioning + xdist shared/tests, fix ACL owner-check false rejection (#597) | a9a67bcbe4ae |

### Build (build) — 1 commits

| Date | Scope | Description | Commit |
|------|-------|-------------|--------|
| 2026-05-18 | gitignore | .shipwright artefact whitelist for public launch | f732c4969b55 |

## AI Attribution

| Metric | Value |
|--------|-------|
| Total commits | 1947 |
| AI-assisted commits | 1773 |
| Human-authored commits | 174 |

