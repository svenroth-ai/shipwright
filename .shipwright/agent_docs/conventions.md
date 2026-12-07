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
- **bloat-anti-ratchet-pre-commit** - Never commit a file that has grown past the size recorded for it in the bloat baseline. Why: A grandfathered oversized file that is allowed to keep growing turns the baseline into a sliding ceiling that no longer limits anything. How it is kept: hook: `scripts/hooks/pre-commit`, `shared/scripts/hooks/anti_ratchet_check.py`. Note: A git hook, so it runs only in a clone that installed it once with scripts/install-hooks.sh (core.hooksPath), and --no-verify skips it. It compares the measured size with the entry in the baseline file as it is in the working tree, so a commit that also edits the recorded size passes; only review catches that. It blocks growth of an existing baseline entry only; a new crossing is reported, not blocked.
- **bloat-no-growth-past-baseline-in-ci** - No file in a pull request or on main is larger than the size recorded for it in the committed bloat baseline. Why: A grandfathered oversized file that keeps growing turns the baseline into a ceiling that no longer limits anything. How it is kept: validator: `.github/workflows/bloat-check.yml`. Note: The Bloat Check workflow runs the anti-ratchet script on every pull request and on every push to main and fails when a file is larger than its committed entry. It reads the baseline from the change itself, so raising the entry in the same change passes and shows only as a changed row in the pull request comment; a new crossing missing from the baseline is only reported there too (the Group H compliance audit, H1, reports it after merge, without blocking).
- **bloat-stop-gate-new-crossings** - A Claude Code session that edited a file with the Write or Edit tool (recorded in the last hour) and left it over its size limit without a baseline entry, or grown past its recorded entry, does not stop until that is fixed. Why: A new oversized file is cheapest to split while the agent that wrote it still has the context. How it is kept: hook: `shared/scripts/hooks/check_file_size.py`, `shared/scripts/hooks/bloat_gate_on_stop.py`. Note: The detector check_file_size.py (PostToolUse on Write and Edit) records the file, and the Stop hook bloat_gate_on_stop.py blocks the session's stop on it; both are registered by the 12 plugins that carry a hooks.json. Not covered: changes made through Bash or PowerShell (sed, generators, git merge or checkout) and edits made by subagents. The session marker expires after an hour, the baseline ceiling is read from the worktree's own baseline file, the hook is session-only and fails open on its own errors, and it does not run at merge.
- **bloat-baseline-discipline** - A file that crosses its size limit is listed in shipwright_bloat_baseline.json before its change merges, the current value of an existing entry is raised only with a bloat-exception ADR, and the pre-commit hook is never bypassed with --no-verify. Why: The baseline records files grandfathered at one moment; raising an entry hides growth instead of stopping it. How it is kept: instruction only (mechanisable). Note: Only partly mechanised: the Stop hook of the rule bloat-stop-gate-new-crossings blocks a session on a new crossing, the pull request comment lists new and changed entries for the reviewer, and the Group H compliance audit (H1) reports a new crossing after merge without blocking. Nothing checks the entry's current value against the base, which would mechanise the second half; a hook cannot enforce that it is not skipped.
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
- Close a card whose fix has shipped by hand, with `triage_cli.py dismiss <id> --reason` naming the fix: no verb means "closed because fixed". (pending triage verb, trg-71bbdb84)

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
- Show that a test written for a defect fails with the defect put back (or the wiring call removed) before trusting it green; drive the real writer and read back what it wrote. (pending constitution answer, end of B4)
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
- Check a claim taken from a card, decision record or document at its source before relying on it: a suggested fix is a hypothesis and a cited id may not exist. (pending constitution answer, end of B4)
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
- Say that something was filed or fixed only after seeing it: a deferral is a triage card that exists before a record names it, and a finding is fixed only when the change is in the diff. (pending constitution answer, end of B4)

### Added at release

A release appends its answered notes below this line.

## Contributing

Contribution rules, dev setup, the graduated trust model, and high-sensitivity areas live in the root [`CONTRIBUTING.md`](../../CONTRIBUTING.md) — the single source of truth. (Previously copied here verbatim by /shipwright-adopt; replaced with this link to keep always-loaded Layer-1 context lean — iterate-2026-06-12-agent-doc-entry-rules.)

