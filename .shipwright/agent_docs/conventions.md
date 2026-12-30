# Conventions — shipwright

## Linter / Formatter

- **Linter**: _none detected_
- **Formatter**: _none detected_
- **TypeScript strict**: no
- **.editorconfig**: _none_

## Project-specific rules

Python 3.11+ with uv as package manager. All scripts are invoked via uv run. Hooks resolve plugin paths via ${CLAUDE_PLUGIN_ROOT}. Config files written to target projects use the prefix shipwright_ (e.g. shipwright_run_config.json) and environment variables use SHIPWRIGHT_ (e.g. SHIPWRIGHT_SESSION_ID, SHIPWRIGHT_PLUGIN_ROOT). Commits follow Conventional Commits with the plugin name as scope (e.g. fix(adopt): ..., feat(security): ...). Branches for self-monorepo work follow iterate/<short-kebab-description>. After any push that touches plugin-side files, scripts/update-marketplace.sh syncs the runtime plugin cache. Linting uses ruff; type-checking uses pyright; tests use pytest. The canonical user-facing documentation is docs/guide.md; the canonical hook + pipeline reference is docs/hooks-and-pipeline.md. CLAUDE.md captures operational rules; generated agent_docs link back rather than duplicating these sources of truth.

## Commit messages

- Use Conventional Commits: `feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`
- Scopes should reflect module boundaries (e.g., `feat(auth): ...`)

## Files

- Keep files under 300 lines; split larger modules.
- Tests live alongside implementation with `.test.*` / `_test.*` suffix OR in a `tests/` directory — whichever is consistent with the rest of the codebase.

## Architecture Rules

<!-- shipwright:architecture-rules:begin (generated from stack profile `shipwright-monorepo` by render_architecture_rules.py; edit the profile, not this block) -->
- **logic-in-scripts-judgement-to-ai** - Checks, counts, comparisons and format rules go into scripts, tests or hooks; reading intent, judging wording and writing prose go to the AI. A SKILL.md names the decision and the script that makes it and does not restate the script's logic. Why: Code checks the same way every time and prose that copies code drifts from it, while a script that guesses meaning is wrong reliably and looks trustworthy. How it is kept: instruction only (judgement).
- **skill-authoring-limits** - Every skill keeps to the limits for name, description, SKILL.md body size and reference depth in Shipwright's shared/config/conventions.json (skill_authoring, shipped with the Shipwright plugins). Why: A skill over Anthropic's limits is loaded badly or not at all, and the failure is silent. How it is kept: instruction only (mechanisable). Note: shared/scripts/tools/check_skill_authoring.py checks these limits but is a report today: no phase and no CI job runs it, so nothing stops a skill that breaks a limit. Wiring it in is outside this profile's first release.
- **scripts-run-via-uv-run** - Python scripts are started with uv run, never with a bare python or pip. Why: uv run gives the script the project's pinned interpreter and dependencies, so it behaves the same on every machine. How it is kept: instruction only (mechanisable). Note: No checker scans skills, hooks or scripts for a bare python call. The only mechanism is the narrower hook of the rule no-bare-python-stdin.
- **no-bare-python-stdin** - Never run python - (an interpreter that reads its program from standard input) without a heredoc or pipe feeding it. Why: Such a call waits on an input nobody answers and keeps a core busy for hours. How it is kept: hook: `plugins/shipwright-iterate/scripts/hooks/bare_python_stdin_guard.py`. Note: The hook is registered by the shipwright-iterate plugin and denies the command only in Claude Code sessions where that plugin is active, and only for the Bash tool (the PowerShell tool is not guarded); it also refuses an empty or unterminated heredoc feeding python -. It does not look at files in the repository. The mechanism path is relative to the Shipwright repository: a copy of this profile in a project's .shipwright/profiles/ must change this rule to prompt-only or drop the mechanism, or validate reports the path as missing.
- **hooks-resolve-plugin-root** - Hook commands and scripts reach plugin files through ${CLAUDE_PLUGIN_ROOT} (in double quotes), never through an absolute or working-directory-relative path. Why: The plugin is installed into a cache folder that differs per machine and per version, and the quotes keep a path with spaces in one piece. How it is kept: instruction only (mechanisable). Note: No checker is wired into this profile. A test that checks the quoting of the placeholder exists only inside the Shipwright repository.
- **generated-files-next-to-source** - A generated file lives next to the source it is generated from, not among hand-written files. Why: Source and render are then read and reviewed together, and a stale render is easy to spot. How it is kept: instruction only (judgement).
- **one-pytest-root-per-process** - Run the tests of one test root per pytest process, never several roots in one command. Why: The roots need the names scripts, lib and tools to mean different directories, and Python caches whichever one loads first, so a mixed session fails with errors that name files the change never touched. How it is kept: validator: `conftest.py`. Note: The repository-root conftest.py refuses a session that selects more than one test root (exit 4). It loads only when the repository root is pytest's rootdir: CI runs the shared and integration roots from the repository root, but runs each plugin root from its own folder, where the guard does not load. One root per process holds in CI because the workflow loops over the roots, not because the guard fires there.
- **bloat-anti-ratchet-pre-commit** - Never commit a file that has grown past the size recorded for it in the bloat baseline. Why: A grandfathered oversized file that is allowed to keep growing turns the baseline into a sliding ceiling that no longer limits anything. How it is kept: hook: `scripts/hooks/pre-commit`, `shared/scripts/hooks/anti_ratchet_check.py`. Note: A git hook, so it runs only in a clone that installed it once with scripts/install-hooks.sh (core.hooksPath), and --no-verify skips it. It compares the measured size with the entry in the baseline file as it is in the working tree, so a commit that also edits the recorded size passes; only review catches that. It blocks growth of an existing baseline entry, and a file the commit newly pushes over its limit without an entry; a file already over and unlisted is not held against the commit.
- **bloat-no-growth-past-baseline-in-ci** - No file in a pull request or on main is larger than the size recorded for it in the committed bloat baseline. Why: A grandfathered oversized file that keeps growing turns the baseline into a ceiling that no longer limits anything. How it is kept: validator: `.github/workflows/bloat-check.yml`. Note: The Bloat Check workflow runs the anti-ratchet script on every pull request and on every push to main and fails when a file is larger than its committed entry. It reads the baseline from the change itself, so raising the entry in the same change passes and shows only as a changed row in the pull request comment; a file the change newly pushes over its limit without an entry fails the check as well; a file that was already over and unlisted is only reported (the Group H compliance audit, H1, reports it too, without blocking).
- **bloat-stop-gate-new-crossings** - A Claude Code session that edited a file with the Write or Edit tool (recorded in the last hour) and left it over its size limit without a baseline entry, or grown past its recorded entry, does not stop until that is fixed. Why: A new oversized file is cheapest to split while the agent that wrote it still has the context. How it is kept: hook: `shared/scripts/hooks/check_file_size.py`, `shared/scripts/hooks/bloat_gate_on_stop.py`. Note: The detector check_file_size.py (PostToolUse on Write and Edit) records the file, and the Stop hook bloat_gate_on_stop.py blocks the session's stop on it; both are registered by the 12 plugins that carry a hooks.json. Not covered: changes made through Bash or PowerShell (sed, generators, git merge or checkout) and edits made by subagents. The session marker expires after an hour, the baseline ceiling is read from the worktree's own baseline file, the hook is session-only and fails open on its own errors, and it does not run at merge.
- **bloat-baseline-discipline** - A file that crosses its size limit is listed in shipwright_bloat_baseline.json before its change merges, the current value of an existing entry is raised only with a bloat-exception ADR, and the pre-commit hook is never bypassed with --no-verify. Why: The baseline records files grandfathered at one moment; raising an entry hides growth instead of stopping it. How it is kept: instruction only (mechanisable). Note: Only partly mechanised: the pre-commit hook and the pull request check refuse a file a change newly pushes over its limit without an entry; the Stop hook of the rule bloat-stop-gate-new-crossings blocks a session on a new crossing, the pull request comment lists new and changed entries for the reviewer, and the Group H compliance audit (H1) reports a new crossing after merge without blocking. Nothing checks the entry's current value against the base, which would mechanise the second half; a hook cannot enforce that it is not skipped.
- **hooks-json-quote-plugin-root** - Every hooks.json in this repository writes the plugin-root placeholder inside double quotes. Why: A plugin installed under a path with spaces breaks an unquoted hook command, and the hook then fails silently. How it is kept: test: `shared/tests/test_hooks_json_quoting.py`. Note: A shared test, run by CI, checks every hooks.json of the repository; it exists only here, which is why the bundled rule hooks-resolve-plugin-root stays instruction only.
- **profile-copy-notes-for-this-repo** - In this repository the mechanism path of the rule no-bare-python-stdin exists and this profile keeps it, and the rule hooks-resolve-plugin-root is checked here by the rule hooks-json-quote-plugin-root; the notes of those two rules that speak to other repositories do not apply here. Why: This profile is a pinned copy of claude-plugin, so the bundled notes are kept word for word and would otherwise mislead an agent working in this repository. How it is kept: instruction only (judgement).
<!-- shipwright:architecture-rules:end -->

## Rules

Rules in force for changes in this repository, beyond the profile rules above. The reasons are in the decision log.

### Documents and records

- Add no dated line to `architecture.md` or `conventions.md`: record a note with `shared/scripts/tools/write_doc_bullet.py` and let a release decide it. A new reader of these two documents goes through `doc_bullets.effective_text`, so it also sees waiting notes.
- A new file in `.shipwright/planning/adr/` is named from the run id (`sanitize_run_id_for_filename`) and its `# ` heading claims no ADR number; the number is assigned at release.
- A new invariant in `CLAUDE.md` is one line plus a pointer; the reasoning goes into the decision record. F11 blocks more than 30 new lines per iterate.
- Derived views are produced where their inputs are complete, on main after merge: an iterate never commits the derived snapshots (F11 refuses it). A committed derived view needs a producer on the path that changes its source.
- Cross-cutting agent discipline is stated once, in `shared/constitution.md`; a change there also updates the enforcement register in `shared/config/conventions.json` (section `constitution`), or the drift test fails. Requirements and phase prose do not restate it.
- A campaign sub-iterate's `spec_path` is stored repo-relative with forward slashes (`lib/campaign_paths`), never machine-absolute.
- A changed rule, term or behaviour is changed in every place that states it, in the same diff: docs, references, prompts, docstrings and tool messages.
- Bring `main` into an iterate branch with `git merge`, not a rebase: only the merge path re-derives the generated snapshots (F11, `ensure_current.py`), so a rebased branch merges stale ones.

### Requirements and events

- A requirement says what the product does: no run id, ADR number or file path in its text, one id space (`FR`), authored by `shared/fr-authoring.md` and elicited by `shared/requirement-elicitation.md`.
- Readers of the requirements table resolve columns by header name, never by position.
- A new path that writes a `work_completed` event calls `lib/fr_gates.run_fr_gates` (known requirement ids, tests or a stated reason for none).
- Do not tag this repository's untagged framework tests to coarse requirements just to reduce the count, and file no bulk card for them. A new acceptance criterion still needs a tagged test (CI step `AC coverage ratchet (gate)`, locally `check_ac_ratchet_f0.py`).
- A new reader of the event log uses the assembling reader (`read_events_assembled`), a new path classifier covers `EVENT_FOLDERS`, and a file that names the log gets a tag in `lib/events_references.py`.
- When the cardinality of an event, an id-matching rule or a status vocabulary changes, check every reader of that data, including remaining writers of the old vocabulary and every literal status token the old code accepted.
- A compliance producer takes a legitimately exempt item out of its deficit signal, normalises event `intent` with `event_classification.normalize_intent`, and shows dates in the frame it sorts by (UTC).
- "The latest event" is the newest by `ts` (`lib/events_read.latest_by_ts`, `sorted_by_ts`), never the last one in the list.
- Anything that must not reuse a requirement id reads active and removed rows (`read_fr_rows`), not only the active ones.
- The splits of a project are read from its project config, never inferred from the folders under `.shipwright/planning/`.
- A figure or date shown in two places comes from one helper and one run instant, never from two computations or the wall clock.
- `shipwright_test_results.json` has two shapes: the test phase writes its keys at the top level, an iterate under `iterate_latest`; a reader handles both.
- A producer that closes triage items by itself tells a failed fetch from an empty one, needs the same sources to close as to open, and closes only dedup keys it owns.
- Close a card whose fix has shipped by hand, with `triage_cli.py dismiss <id> --reason` naming the fix: no verb means "closed because fixed". (pending check: card trg-71bbdb84)

### Paths, configuration and profiles

- Name a `shipwright_*` project file only through `shared/scripts/lib/shipwright_paths.py` and join it as `_sp.path(key, root)`, never `root / _sp.rel(key)`; add no new module constant bound to `rel()` or `path()`. A hook or gate that must run when the shared tree is missing or stale may keep a literal fallback, listed with its reason in `shared/tests/test_shipwright_paths_guard.py`, which refuses every other literal.
- A new private package that loads `shared/scripts/lib` adds its module name to `shipwright_paths._ALIASES`; the root pointer stub is recognised only by `lib/shipwright_pointer.py`.
- Tests build the old root layout unless they set `SHIPWRIGHT_TEST_FLIPPED=1`, so a change to a file in `.shipwright/config/` is tested with the switch on as well.
- Reach a stack profile only through the resolver (`shared/scripts/profile_resolver.py`; in skill prose `resolve_profile.py --path-only`): never build a `shared/profiles` path, never swallow its error, and key name-based defaults on where the profile came from, not on its name.
- In the run plugin, code that can advance or change a run reads the run config with `config_io.read_run_config` (it raises on an unusable file); `load_run_config` is for display only.
- A driven phase skill decides pipeline or standalone only from the dispatch token (`get_phase_context.py`), never from run-config state.
- Hooks decide whether a tree is a Shipwright project only with `lib.project_root.is_shipwright_project`.
- Transient runtime state (reports, markers, locks) goes only to gitignored paths such as `.shipwright/locks/`. A hook or a producer running on an idle main resolves the root with `lib/repo_root.main_repo_root_or`, never `Path.cwd()`.
- All plugins and `marketplace.json` carry one shared version, bumped together at release.
- A shared tool gains new behaviour for one caller behind an opt-in flag, so every other caller stays unchanged.
- A JSON-schema `default` equals the value a reader assumes when the field is absent, not the value a fresh write sets; a field whose absence means something publishes no `default`.
- The `.python-version` pins (root and per plugin) and `suite_units.PYTHON_VERSION` are facts of this repository: keep them equal and keep the files out of the marketplace copy.
- Machine-readable output the Command Center WebUI reads, such as `triage_cli.py list --json`, is a contract: renaming or dropping a field breaks it.
- A stack profile's dev-server port differs from the real app's: the shared Playwright config reuses a running server and would test against live data.
- Adopt scores a bundled profile by the dependency names in its `stack` lists, so a new profile does not list a common framework there.
- Before a field or its last fallback reader is removed, run state written by the old code through every merge and promotion path that can still meet it.

### Scripts

- A CLI that prints non-ASCII text (`ensure_ascii=False`, paths, exception messages) switches the streams it writes to UTF-8 at the top of `main()`: `tools/verifiers/stdio.ensure_utf8_stdout` covers stdout only, so reconfigure `sys.stderr` too when such text goes there.
- Read append-only JSONL through `lib/jsonl_records`: skipping a line that fails `json.loads` loses every record glued onto it. When one parser of a shared format changes, change every parser of that format.
- A path gate over `git diff` passes `--no-renames`; a check that runs before the commit reads the working tree and the untracked files, not `base...HEAD`.
- A prompt step that writes a file in Bash and reads it from Python takes the path from `review_scratch.py resolve`, never a `/tmp/...` literal.
- A writer into a tracked folder keeps its lock file under `.shipwright/locks/`, not beside the file; catching `OSError` does not catch `LockTimeout`. A retry budget that guards a write is not shared with one that guards a read.
- Keep the pure logic of a module with a platform-only import in a separate module, so the Linux gate tests it; never fake a platform with `monkeypatch.setattr(os, "name", ...)`, patch one predicate of your own.
- A test seam in the release path is a `SHIPWRIGHT_TEST_*` variable read only in `shared/scripts/release_seams.py`.
- A routing rule keyed on a context check covers every write verb (append, status, delete, promote), not only the one that prompted it.
- A lazy `from lib.X` import does not avoid the plugin `lib` collision: it binds whichever `lib` is already loaded. A shared module that is also loaded by file path under a private name imports its siblings by path.
- Check the shape of read data once, at the boundary, including a present `null` (`.get(key, default)` covers only a missing key); an unknown shape is refused, not treated as the current one.
- A fallback applies when its primary source is absent, never because the value derived from it is empty; an unreadable source is reported as unreadable, not as absent.
- Decode subprocess output as UTF-8 yourself (`encoding="utf-8", errors="replace"`, or capture bytes): bare `text=True` uses the Windows locale codec.
- Read a file a person or editor may have saved with `utf-8-sig`, or a byte-order mark hides its first line from an anchored match.
- Split git and other machine output on `\n` only: `str.splitlines()` also breaks on characters the producer treats as data.
- A check of a whole string or id anchors both ends with `\A` and `\Z`: `$` also matches before a trailing newline, and an unanchored search finds an id inside a longer token.
- A git or subprocess call that must not raise goes through `lib/git_base.run_git_soft`; its caller checks the result and tells "could not answer" apart from "nothing found".
- After a command with side effects such as `gh pr merge`, read the resulting state instead of trusting its exit code.
- A verifier reads committed content through a reader that tells an absent file from a failed read (`tools/verifiers/git_blob_read` or `lib/git_blob`).
- Read a commit trailer such as `Run-ID:` with a per-line regex over the whole message, not `%(trailers:...)`: a blank line before `Co-Authored-By` hides it from git's parser.
- `git update-ref` on a branch checked out in another worktree moves that worktree's HEAD but not its files: use `git fetch . <src>:<branch>`, and `update-ref` only for a branch checked out nowhere.
- Classify a git failure by exit code or repository structure, never by the English text of stderr.
- A path from outside is resolved and checked to lie inside its root: `root / p` drops the root for an absolute `p`, a drive-relative Windows name is not `is_absolute()`, and `is_symlink()` is False for a junction.
- Hand git a long list of paths on stdin (`--pathspec-from-file=-`), not as arguments: Windows caps the command line.
- A check that a lock protects, and the write it guards, sit inside that lock. Only `FileLock` may be re-entered on one thread; the `file_lock` function blocks against itself until it times out.
- Never remove lines of an append-only log to restore a tidy state; when an append cannot be attributed, leave the file alone.
- A tool that rewrites one document section ends it at what the section owns, not at "next heading or end of file", or the last section swallows the footer.
- A long-running producer removes its own earlier output when it starts, not only when it writes the new one.
- An ignore rule does not untrack a committed file; a rule for a `.shipwright/` artifact goes into `.gitignore` and `shared/templates/shipwright-gitignore.template`.
- Do not widen an `except` so that a missing import or packaging fault reads as the ordinary degraded case.
- Scanner, CI and caller-supplied artifact content is untrusted: render counts rather than raw strings, and escape by default in HTML.
- Redaction masks multi-line secrets such as a private-key block before the per-line patterns.
- A guard that tokenises shell commands sets `commenters=""` and joins backslash-newline first, or part of a command is never read.
- Find an interpreter by running it, not with `command -v` or a fixed `python3`: Windows ships a stub that is found and then fails.
- A script that finds its plugin root works in both installed layouts, the Claude cache and the Codex bundle, where `shared/` sits at a different level.
- Shared code does not import a plugin's private modules: the implementation lives under `shared/scripts` and the plugin keeps a shim.
- `git check-ignore` reports a tracked path as not ignored: pass `--no-index` to test the ignore rules themselves, with a sample file path rather than a folder name.
- A status that one command sets is re-checked by every command that can remove its cause, and a second write outside the lock is derived from the authoritative state on every call.

### Hooks, agents and prompts

- A script started by a `hooks.json` runs with `uv run --no-project` and carries a PEP 723 header whose dependencies mirror its `--with` flags (`shared/tests/test_hooks_pep723_isolation.py`).
- A hook registered by several plugins claims `event_once.claim_once_for_event` before work that must happen once, or before output that must appear once.
- A subagent writes its own artifacts to disk, and the caller fails closed on a claimed artifact that is not there.
- A skill step that demands reading a file completely runs `check_mandated_load_coverage.py` first and says which rows it could not cover.
- An instruction names who acts and has a command that runs; put it in the reference that is read at the moment it applies, not where the behaviour is described.
- A recorded review row is immutable: record one `record_review_pass.py` row per review pass. Sending it again with `--marker-status` only repairs the marker and adds no findings.
- A prompt step that branches on exit codes treats every code it does not list as a failure.
- A shell snippet in a prompt is code: quote path placeholders, expect no variable to survive into the next step, and hand values over in a file.
- A `PreToolUse` Bash hook runs on every command: it fails open on its own errors and does no costly work until a command is a candidate.
- Hook output differs per event: send the reason on the channel that event reads (after a tool, exit 2 reads stderr only; session start cannot block).
- A once-per-event claim is released when the work it guards fails, or the other plugins never do it.

### Tests

- A test that drives a single-session run uses `shared/testkit/minimal_valid_project.py`; no test switches a phase gate off to pass.
- `pytest -m` on the command line replaces the marker filter in `addopts`, so repeat that root's own filter (repository root: `not slow`; shipwright-grade: `not empirical`); collect test ids with `--verbosity=-1`.
- A subprocess started by a test inherits its working directory and ignores in-process stubs: block network and real-repository access through the child's environment.
- A test about a committed artifact reads it from git (`git show <commit>:<path>`), not from the working tree.
- Before a behaviour-preserving refactor, freeze today's behaviour, bugs included and marked as such, in a corpus that only a separate script with a stated reason regenerates.
- A Python harness test that serves no requirement is marked `@pytest.mark.covers_none("tooling"|"infra")`. The mark counts only for a file listed in `shared/config/infra_test_paths.json` at the merge base, and a test added beside a module-level mark needs its own.
- A skipped TS or JS test needs an `@quarantine` block (reason, owner, ticket, expiry); a focused test (`.only`, `fit`) always fails the check (`scan_test_hygiene.py`).
- A test run that moved to the background is judged by the summary line in its output file, never by an exit code; an empty file means it is still running.
- A new `shared/` test root also goes into one group of `suite.ci_groups.windows`, besides its `suite.ci_groups` entry.
- A drift test must be able to fail: scope its assertion to the section it guards and read a compared constant from its owner.
- A test does not put its own folder on `sys.path`: `shared/tests/tools` then shadows `shared/scripts/tools` for everything collected later.
- Inside a plugin test root, `lib` is the plugin's own: load shared code by path (`load_shared_lib`) or run it in a subprocess, and run the plugin roots when a shared `lib` module gains an import.
- A module loaded by file path is registered in `sys.modules` before `exec_module`, and each loader gets its own copy, so its exception classes are not caught by type across loaders.
- A plugin declares in its own `pyproject.toml` every package its runs need, including what shared code and a sibling script started with `sys.executable` import; a PEP 723 hook does the same for its subprocess chain.
- Tag a new test with the acceptance criterion it proves, as a string literal; a neighbouring criterion's tag is false coverage.
- A claim that something is tested names a test that executes that statement through the path that really calls it, not one that stubs or bypasses it.
- The changed-lines coverage gate does not see code run only in a subprocess: keep decisions in functions a test calls directly, and assert the wiring line too.
- A hook or CLI whose `main()` parses input or wires arguments is tested through `main()` at least once.
- Test each producer and consumer boundary once with the real producer's output: two mocks that share a wrong shape agree with each other.
- A stub of `subprocess.run` matches by argument position and passes every call it does not own to the real function.
- A concurrency test forces the overlap with a rendezvous instead of timing, and fails when the check moves out of the lock.
- The triage sweep and reconcile do nothing when `CI` is set: a test that drives them removes `CI` itself and asserts that the entry point ran.
- A campaign run's `SHIPWRIGHT_LOOP_*` and session variables reach the local suite: a test whose code reads them removes them.
- To make a tool unavailable in a test, build the `PATH` folder and assert `shutil.which` finds nothing; a sibling tool's folder holds other tools on Linux.
- A test builds the repository it judges in a temporary folder: the working checkout's state, ignored files and tracked fixtures differ in CI, and a run against them writes into git.
- A fixture that plays a skill changes state at the same step the skill does.
- A test does not skip on a missing binary, import or commit that CI should have: it fails and names the remedy.
- `monkeypatch.setitem(sys.modules, "pkg", None)` does not hide a submodule an earlier test already imported: blank the cached `pkg.sub` entry too, or the test passes alone and fails in the suite.
- End-to-end verification: spec-only authorship counts as no test; the Backend-affects-Frontend rule makes `surface = web` mandatory when a diff touches API routes, store mutations, SSE or WS handlers or message contracts, even with no `client/**` file changed.

### Gates, verifiers and CI

- A CI step that blocks a merge carries the `(gate)` name suffix, and a new bespoke guard is listed in `scripts/verify_local.py` (`LOCAL_GATES`, or `CI_ONLY_GATES` with the reason).
- A required check never comes from a job that can be skipped (GitHub counts it as passed), and a `workflow_run` stage re-reads tier and content from the API instead of trusting the PR head.
- Workflows declare read-only top-level `permissions:` and widen per job only to the write scope that job uses; `security.yml` is the documented exception.
- GitHub-owned actions stay on version tags and third-party actions are pinned to a commit SHA. `shared/tests/test_action_pinning_posture.py` checks only the shipped templates under `shared/templates/github-actions/`; in `.github/workflows/` only review catches a mistake.
- Changed lines need at least 80% test coverage in CI (the `Diff coverage (gate)` step).
- Record an accepted security risk in `.shipwright/config/shipwright_accepted_risks.yaml` with an expiry and a recorded decision; the check fails both ways. Trivy treats an entry as expired on its `expired_at` day, the register only after its `expires` day.
- A change to workflows, composite actions or dependency-updater config needs the operator's recorded acknowledgement (`record_ci_supplychain_ack.py`); that does not mean pin everything.
- A verifier keyed on the run id skips an unknown or empty run id through `unresolvable_run_id_skip`, never passes or fails on run-agnostic state.
- Every `external_review.py` call passes `--run-id`: only a stamped capture can back an `unavailable` review row.
- A gate sets its failure where the failure happens, never from a parsed list that may be empty; unreadable input is its own outcome, not `nothing found`.
- Each cause of a gate failure gets its own remedy that the operator can actually run, and a hard block needs a way out; a fail-soft branch reports the state it really left.
- A detector nothing calls gates nothing: find the caller before widening a pattern, and when a signal gains a second source, combine both instead of replacing one.
- A check that compares a measurement with a threshold reads both from the same tree: per-tree state comes from the worktree, falls back to main, never to empty.
- A document or gate that reports state asserts only what it has positive evidence for and counts against everything that will exist, not only what exists so far.
- At a size cap, move logic into a shared function or a topical module instead of squeezing lines or raising an existing baseline entry. Only when extraction is exhausted may an entry be raised, with a bloat-exception ADR (`.shipwright/planning/adr/_template-bloat-exception.md`). Before lowering an entry, check that no running iterate is editing that file. Run the whole plugin suite after growing a runtime-prompt reference: its 400-line cap is checked by a test. Lower an entry only as the last step of a run, after the review fixes.
- Zero items checked is not a pass: a scan or walk that found nothing to check says so, and a gate asserts the value it needs, not the absence of a bad one.
- A gate that subtracts known failures prints them by name and does not excuse collection errors; a baseline it compares with is read where the branch cannot rewrite it.
- No check is waived on evidence or a field the checked agent produces itself, and an input that decides a unit's own verdict is read at the branch point.
- Before a new classifying gate or heuristic ships, replay it over real history and read what it would have refused.
- A gate derives what it covers from the thing it protects (`git ls-files`), not from a list of suffixes or folder names.
- A phase validator reads only what that phase itself produced.
- A classifier that skips a review altogether uses its own closed, case-sensitive, anchored pattern.
- The path-canon and size lints read tracked files only: a new file is checked once it is added, so run them again after the last file is staged.
- A `workflow_run` stage runs the default branch's copy of its workflow: a change that breaks it cannot be repaired through that same stage.
- A composite action takes inputs through `env:`, never `${{ inputs.* }}` inside `run:`, and this repository uses its own actions by local path.
- Review material is the whole run diff against a freshly fetched base: no pathspec, new and staged files and the run's planning records included, nothing from stderr.
- A truncated reviewer reply is not a pass: record it as truncated.
- A fix made after a review is unreviewed code: have it reviewed again, or say that it was not.

### Added at release

A release appends its answered notes below this line.
- Catalog-only ownership changes need no architecture update. Compare criterion and bare requirement bindings separately: only criterion bindings follow a recorded move.
- campaign stop guard - a Stop-hook block is enforced on native Claude Code and on Codextender, but whether the model obeys its reason depends on the model; decide from state, bound every block, and log each allowed stop. [-> iterate-2026-12-05-campaign-stop-guard]
- a shared module that imports lib.* is loaded with adopt's own lib set aside and restored (intent_enrichment.shared_intent_parser); a plain import binds the wrong lib.
- compliance - the RTM legacy view (no events) is read by the pre-commit coverage gate and Cmp2 through its 'Traceability coverage' line: never route that state to a new view. A tagged-but-unrun test layer reads MISSING in a freshly generated manifest, so a status must name only layers with no tagged test or a recorded failure. [-> iterate-2026-12-05-u6a1-rtm-rework]
- test-evidence.md keeps its path and provenance header; its body is a per-requirement drill-down plus real full-suite runs, built from the RTM's own build_rows.
- intent-report.json is a run-written, gitignored derived snapshot (in DERIVED_SNAPSHOTS, not RESTORABLE_SNAPSHOTS, outside the seven-file REFRESH_SET) with a published schema and a contract reader; page one of dashboard.md is budgeted by code to at most 40 lines. [-> iterate-2026-12-05-u6b-report].
- a test is bound to a key scenario with pytest.mark.scenario('SCN-xx') (module pytestmark, class or function; registered next to covers); select_scenarios.py --check keeps marks, intent.md and shared/config/scenario_selection.json in line, and a golden-frozen test file takes no mark without an operator-approved delta.
- test-design - a CLI tested only by subprocess has 36% diff coverage and F0 fails at 80%; drive main() in-process (monkeypatch sys.argv) next to the subprocess test. -> iterate-2026-12-05-u8a-bind-select
- changelog golden - a release step added inside refresh_compliance_docs.py --stage reaches the CLI and the frozen replay driver alike, so only trace files move; a second call from sync would have needed a replay edit. A hook keyed to sync never fires: the driver runs sync at fold-events. [-> iterate-2026-12-06-a1b-audit-before-commit]
- test-design - a scenario harness must not pin the status of a step that shells out to `uv run` (F5b compliance regen is skipped offline) and must tolerate bare-gh probes (--version, auth status) in the stub's unseamed log, or the Linux F0 run goes red while Windows stays green. -> iterate-2026-12-06-u8b-iterate-harness
- iterate - codex exec reports an attempted tool call only in its stderr log, not in the JSON event stream: a tool-less call must check both. -> iterate-2026-12-07-b1b-note-panel
- The always-read agent documents of this repository stay under 80,000 bytes (the size ceiling is blocking here); the length and form checks judge waiting notes only.
- before removing a module's private helper, search the tests for the bare name, not only the module-qualified one: a second test imported it and failed only in a wider run.
- A checker that allows 'the run's records' must bind them to the unit's own run id; an allowlist of whole record folders lets a unit edit another run's evidence.
- conversion definition - a ci_workflow 'match' validates against the file text but the weight inventory matches parsed YAML jobs, so a pattern found only in a comment lists nothing: run 'conversion_tools.py weight' after writing a definition. [-> iterate-2026-12-07-grade-conversion-definition]
- iterate - Codex CLI feature switches do not remove its tools (they come from the model catalog); prove the tool surface with 'codex debug prompt-input' and an allowlist-only agent 'tools:' list that names an absent tool is refused at spawn (use 'tools: []').
- `pins break` searches only the definition's test_roots; check shared/tests for tests that read the plugin's SKILL.md and record them as a finding. [-> iterate-2026-12-07-t0-grade-inventory]
- `conversion_panel.py check` does not derive the candidates again; keep the `prepare --json` output in the run record. [-> iterate-2026-12-07-tq-grade-panel]
- session_handoff.md and triage_inbox.md are gitignored local views; iterates never commit build_dashboard.md, the release does (tools/release_dashboard.py; pipeline phases still commit it); link tracked documents to .shipwright/triage.jsonl, never to the inbox view.
- git refuses a merge while a removal is staged and `git checkout HEAD --` silently re-tracks it: every restore or carry path must skip a deliberate `git rm --cached`.
- A new way to close a triage card must be checked against every reader that decides suppression or reopening: is_durable_decision, mark_status block_matching_terminal and the origin dedup fold.
- Before making a tool argument required, search the frozen golden folders of converted plugins for callers: one such caller needs the operator's approval and fails F0.
- docs/hooks-and-pipeline.md states only what is in force (no run ids, dates or reasons) and is capped in size by shared/tests/test_hooks_reference_size_ceiling.py.
- Splitting a test file: autouse fixtures stop applying in the new half, and the events replay gate selects files by content, so a half can drop out while the gate stays green; compare both before and after.
- A command guard that reads shell text line by line blocks multi-line commit messages that only mention a command. Split the whole command with quote and heredoc awareness and judge argument lists; check the splitter against real bash with the command stubbed.
- Conversion merge checks: replay real branch tips against independently recorded run IDs before repairing footer parsing. Include both the contiguous and separated co-author formats from live commits.
- F3a - a time limit that lives in one branch of a runner is lost when a caller moves to the other branch: killing only the git launcher on Windows leaves the pipe open, so the bounded runner kills the process tree. [-> iterate-2026-12-09-grade-f17-safety-text]
- A tag a test carried at the merge-base and no longer carries (swap, dropped second tag, deleted test) is a lost link: it needs a move or a tag-misfit exemption plus the code-reviewer verdict (tools/record_misfit_pass.py); a share of lost links above tag_binding.lost_link_share_max needs an operator record whatever the count; covers_none stays the declared way for a harness test.
- A gate that reads a record the agent can also write is only as strong as the attestation of the row it is bound to (here the 3f-bis code review row; operator decision, no separate source check): say so in the ADR rather than claiming two-party control. [-> iterate-2026-12-09-s1a-tag-misfit]
- A test that proves no requirement declares one shipped class: Python `@pytest.mark.covers_none("tooling"|"infra")`, TS/JS `// @covers-none tooling` above the test. It counts only for a file named exactly in `.shipwright/config/shipwright_test_classes.json` as it stood at the merge-base (a same-change entry grants nothing: untagged-added plus a warning); the classes ship in `shared/config/test_classes.json`.
- Every test classed with covers_none / // @covers-none is recorded as file::test id with a written reason in .shipwright/config/shipwright_classed_tests_baseline.json (check_classed_set_ratchet: rename = move, swap refused); the traceability report lists it under classed_tests, under no requirement.
- S1c - a plugin that must read a shared gate's decision loads the shared entry point with its own lib/tools packages set aside (collectors/_classed_report.py), never a second parser; python text-mode edits turn a lone CR in a doc into a newline - edit such files as bytes. [-> iterate-2026-12-09-s1c-classed-reporting]
- iterate S3 - `criteria_texts` strips any `(x)` marker and the minted `[ACnn]` after it, so a reader that needs the `(T)` marker must re-mark the line before reading, then strip the AC marker itself. [-> iterate-2026-12-09-s3-pointer-corrections]
- iterate - check_ac_coverage_ratchet.py --write reads the local traceability manifest; when it is stale it grandfathers dozens of unrelated criteria, so shrink the baseline by hand or diff the result first. [-> iterate-2026-12-09-wf-f05-grade]
- conversion wave - a wave unit may edit neither the definition nor pins.json, so a test root missing from the pin search is pinned by a plugin test plus an AC, and pins.json keeps saying 0. [-> iterate-2026-12-09-wf-f11-grade]
- conversion wave - a closed finding's disposition line must hold no colon or slash inside the parentheses, or the closure check calls it malformed; run the closure command before the first commit. [-> iterate-2026-12-09-wf-f12-grade]
- conversion wave - a finding's disposition line is read by the closure check and a semicolon inside the parentheses makes it malformed, so word it with commas and run the closure command before the first commit. [-> iterate-2026-12-09-wf-f13-grade]
- A permissive parse can locate proof candidates, but only the strict result may authorize a binding move.
- Review recovery: exercise the registered stop handlers with distinct parent and agent transcripts before relying on the fallback.
- F0 diff coverage measures plugin scripts in plugin suites and shared code in shared or integration suites; put direct coverage of shared branches in a shared root while keeping plugin CLI regressions.
- Iterate: When splitting a catalog requirement, keep the leading criterion run contiguous, put unrelated notes outside it, and extend the fixed catalog expectations without weakening them.
- Requirements split: place the new heading in numeric order after the last requirement and before independent prose; the strict split tool inserts after the previous owner. No structural architecture changed.
- Iterate: Compare all configured test roots, including bare links, for a catalog-only requirement split.
- K7 catalogue split: verify bare marker sources in changed test blobs as well as the production manifest, which keeps only the test identity and requirement for a bare binding.
- Confirming open intent elements needs no iterate: /shipwright-intent-confirm prepares its own worktree, asks only assumption elements (--open-only) and delivers intent.md plus the records as its own PR.
- F5c - a replace flag on an immutable write must validate everything that can fail BEFORE it swaps the old bytes; autouse stubs of install_current_evidence must accept new keyword arguments.
- release - the golden CLI driver copies a fixed field set of the prepare JSON and the scratch repos have no requirements, so a new advisory prepare key moves no trace; test the routed path with the real tool in a plain test [-> iterate-2026-12-05-u6c-release-grade].
- A report reshape must grep the tests of the OLD body shape in every root (test_change_history, the table-wrap drift test, the snapshot count) before F0; a green plugin run alone does not cover the shared roots, and a killed F0 leaves a WSL run directory, lock and marker that block the next start until removed.
- iterate - a Markdown field reader that also rewrites must tell a field from a sentence that starts like one: require bold, or a value that is nothing but the expected vocabulary. -> iterate-2026-12-07-a2-adr-superseded-index
- a new acceptance criterion under FR-01.09 needs a changelog promise entry (frozen); put shared release behaviour under FR-01.11 or get the operator's words first.
- build - A new git hook step also runs in other plugins' hook tests (they use the real scripts/hooks); run every test root that names scripts/hooks before F0. [-> iterate-2026-12-08-k2-commit-checks]
- A shell hook registered for Bash also registers PowerShell, or is listed as an exception in integration-tests/test_shell_hooks_cover_both_tools.py.
- test: golden_trace masks commit ids and dates and the value after -b; a conversion harness must check those unmasked in its oracle. [iterate-2026-12-08-t1-grade-trace-harness]
- offline with a cold cache, `--with <pkg>` does not resolve even after a `--project` sync cached that package; start audit-like children in an already provisioned project environment, with `--quiet` so uv warnings do not displace their message.

## Contributing

Contribution rules, dev setup, the graduated trust model, and high-sensitivity areas live in the root [`CONTRIBUTING.md`](../../CONTRIBUTING.md) — the single source of truth. (Previously copied here verbatim by /shipwright-adopt; replaced with this link to keep always-loaded Layer-1 context lean — iterate-2026-06-12-agent-doc-entry-rules.)

