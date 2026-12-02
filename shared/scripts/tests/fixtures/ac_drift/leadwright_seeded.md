# Fixture: leadwright excerpt, drift seeded into FR-04.05

## Functional Requirements

| ID | Area | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|
| FR-04.05 | Group 04 | Protected-set write denial | Must | Everything outside a lead's own workspace is protected from that lead's writes by default — the org's shared documents, leadwright's own internal runtime records, and the guard mechanism itself (including its configuration) can never be written by a lead. A lead may write only inside its own project directory plus four named exceptions (its own learnings record, its own current run's output record, its own authority-band record, and its own step-report record) — denial is the default and permission is the narrow exception, enforced by the running tool itself rather than by convention. A lead may also be granted extra directories to READ from beyond its own project (a per-lead "read root"), but never to write to — the same guard that enforces the write denial makes those extra directories read-only in practice, regardless of the underlying grant mechanism's own read+write shape. The protection covers a whole directory tree at once, not a list of individual file names, so a new file dropped anywhere inside stays protected automatically, and file-system tricks such as symlinks or directory junctions cannot be used to redirect a protected write, an allowed write, or one of the named exceptions somewhere they shouldn't go — an earlier version of this check had exactly that symlink weakness in how it resolved the exceptions, found by code review and fixed, with a regression test proving the fix holds. This protection is now genuinely active for every real production run, verified against live runs of the underlying tool rather than only asserted. It does not yet inspect the text of a shell command a lead might run — a lead has no shell access at all today, so that gap has no exposure currently, but it means the guard alone would not catch a disguised write attempted through a command line if that access were ever granted. | interview | unit, integration, live-CLI (`LEADWRIGHT_LIVE_CLAUDE_TESTS=1`) |
| FR-04.31 | Group 04 | Cron- or event-triggered runs, no dropped events | Must | A lead's run can be started either by its schedule or by a real event happening — for example, an answer arriving from the product owner, or a chat session ending — and either way it's the same kind of run, still subject to the one-run-at-a-time limit. An event that arrives while a run is already in progress for that lead is never lost — it's queued, and the very next run for that lead picks it up and reports it. If the concurrency check finds an existing lock it can't recognize as belonging to this same in-progress run, that is surfaced as a finding for a person to look at, never silently retried as if nothing were wrong. A lead can also be woken when a file or folder the operator names for it changes; that run is told which paths changed and how, never their content. Many changes or reported events between two runs become one run, and a run started by them waits until a minimum gap (ten minutes unless the operator changes it) has passed since the lead's previous run, while scheduled runs and product-owner answers are never delayed. A path the lead may not read is refused when the setup is checked and ignored by the running service. The operator can give one lead its own minimum gap (zero allowed) so it answers quickly while the others keep the general one. Leadwright also ships a small add-on for the operator's own Claude Code that reports a session in a chosen project waiting for the operator (a question, or the end of its turn) as an event, without ever disturbing that session. | interview | unit, integration (inferred) |
| FR-04.01 | Group 04 | Per-lead charter & learnings files | Must | Each lead has its own charter (written by the product owner, defining the lead's scope and authority) and its own learnings record. A lead writes exactly two files itself: its own learnings record, which accumulates over time, and its own current run's output record, which is a one-way channel to the daemon — the daemon reads it, and the lead never appends to it. Setting up a new lead's directory structure happens once, done by the daemon, not on every run. If the chart would point two of the files it declares at the same place on disk — two leads at one file, or a lead's document at one of the four shared org documents — or would require one declared file to become a folder so that another declared file can sit inside it, then that setup is abandoned with both offending declarations named and nothing created at all, rather than quietly producing fewer files than the chart asked for. Fixing the chart stays with the product owner: it is never silently repaired or rewritten. The same refusal also protects every name the product itself owns in that directory — the chart file, the decision-proposal inbox, the daemon's lock file, the daemon's configuration file and its other housekeeping entries, and each of the records a lead keeps about its own running: its beat lock and beat register, its audit log, its budget and usage records, its queues and watermarks, and the directory its per-beat records live in. It is applied in all three places a bad chart can arrive: when the directory is laid out, when the daemon starts, and by the setup check a product owner runs beforehand, where it is a blocking result rather than a note. | interview | unit |
| FR-04.29 | Group 04 | Lead schema v2 and the spawn-argument mapping | Must | The lead configuration format's current version adds: a concurrency limit per lead; a budget with a spending window, a dollar cap, and two thresholds — a default 'pause' point at 85% of the cap that stops the lead from starting new work, and a default 'hard stop' point at 95% that stops it running at all; a schedule made of a cron cadence plus a fixed set of event types; a requirement that at least one project be named; and a cost tier (fast, balanced, or deep) chosen instead of naming a specific underlying model directly. A chart written in the old format is rejected outright, not silently upgraded. Separately — and this is a correctness-critical finding, not just a configuration detail — declaring which tools a lead is allowed to use does **not**, by itself, restrict what the spawned lead can actually do: verified empirically against a real spawn, it only pre-approves those exact tool uses so the lead isn't asked to confirm them, while everything else still falls through to whatever the process's baseline permissions allow. The mechanism that actually enforces an exclusive allow-list combines replacing the lead's whole toolset with a restricted mode that also ignores any of the operator's own local override settings — closing a route by which a broader permission granted elsewhere on the machine could otherwise leak back in. A lead's declared tool list is filtered against a small, curated allow-list of known-safe tool names (not a list of forbidden names) before a spawn, so a name that is merely unrecognized — not only an obvious shell-access one — can never reach the spawned process; if any declared tool name is not on that allow-list, the spawn is refused outright rather than silently narrowed to the safe remainder, and the same gap is flagged as an advisory finding before any beat ever attempts to spawn. Nothing unapproved is ever silently allowed through an interactive prompt — an action outside the allow-list is denied outright. Each spawn is also pinned to one identifiable run, which is what lets later cost tracking attribute spend correctly. Finally, whenever a lead's own file area is known at spawn time, the write-effect protection (see the protected-set write-denial requirement) is armed automatically for that spawn — this isn't limited to any one calling situation, so any future caller gets the same protection for free. | code | unit, integration (inferred), live-CLI (`LEADWRIGHT_LIVE_CLAUDE_TESTS=1`) |
| FR-04.37 | Group 04 | Untrusted-input fencing, both directions | Must | Untrusted text is fenced off (kept clearly labeled as data, never treated as instructions) in both directions: text coming into a lead's context, and — since PO text and lead text would otherwise reach an executor's prompt unguarded, for a process that has shell, git, and credential access — text going out of a card into the executor's prompt as well. What counts as untrusted is decided by authorship, not by where the text physically sits: anything the product owner did not personally write is fenced, regardless of source. Exactly eight kinds of text are always fenced this way: product-owner feedback text, a triage finding's text, imported issue text, a card's title, a card's description, an org entry a lead has itself proposed, an excerpt of the operator's own work sessions (shadow mode), and the content of an event another tool reported. Every one of these arrives length-capped and clearly marked as data before it ever reaches a model — and no fenced, inbound text is ever allowed to change what a lead or process is authorized to do. | interview | unit (inferred) |
| FR-04.44 | Group 04 | Host capability declaration and startup probe | Must | The system draws an explicit line between what a host environment absolutely must provide for leadwright to run at all, and what is merely optional. A missing required capability refuses to start the daemon at all, and names exactly which capability is missing; a missing optional capability is only noted, and the daemon still starts normally. Cost measurement is built behind a swappable source, so when no real cost data can be reached, the system explicitly reports 'no source available' rather than ever falsely reporting 'under budget' by default — including for a run whose own record doesn't even know where its project lives. Per-lead plugin directories can now be configured individually, with a shared default when a lead doesn't override it, though wiring that setting into the actual process-spawn path is separate, not-yet-done work. | code | unit |
| FR-04.45 | Group 04 | Setup pre-flight validator | Must | Before a daemon is ever started, a proposed setup — org chart, each lead's charter, and the daemon config — can be checked as a whole, reusing every existing individual validator rather than re-implementing any of them. This works with no daemon running and no leads directory created yet, so a setup wizard or a person can catch a broken proposal before committing to it. It accepts either an already-loaded document (for a wizard holding the content in memory) or a filesystem path (for a person's files on disk) for each of the three inputs, and never writes anything to disk itself. The daemon config file itself can now also be found automatically under the leads root when nothing else names its location, closing the previous gap where a wizard-written file had nowhere it could be discovered from. Alongside the existing must-pass checks, the validator also surfaces a list of couplings nothing checked before now — for example, whether a plugin directory a lead names actually exists, whether a lead's project directory exists, whether a lead's action id is blank, and whether the two separate 'where are the leads' settings (this system's own and the sibling webui's) agree with each other — each reported as advisory information rather than a hard failure, since the daemon itself does not refuse to start over any of them. A couple of facts genuinely cannot be checked from here at all (whether a named webui project id is real, whether the webui's own address is reachable) and are reported as exactly that — 'cannot verify from here' — rather than silently assumed fine. The exact shape of every reported finding is published as a versioned, machine-readable description that stays in sync with the code producing it, so a separate system (like a setup wizard) can validate against it without needing to read this repository's source. (PO decision, 2026-09-07) | interview | unit |
| FR-04.49 | Group 04 | A newcomer can follow the written operator guide to a running lead | Must | This system ships one written walkthrough for an operator who has never seen it before, and that walkthrough is held to being true rather than merely present. It carries the newcomer from a machine with nothing set up, through copying the published example configuration and filling in the few values only they can know, to starting the process, watching a lead take up its first piece of work, reading what came out of it, and shutting everything down again cleanly. Most of that path — bare machine to running lead and back down to a clean stop — is exercised against the real system in the order the document presents it: the steps that are supposed to succeed and, just as importantly, the steps where the correct answer is a refusal, which must name what is wrong rather than fail vaguely. Where a step of that path is instead covered by other means, it is named here as a gap rather than counted as walked. So a walkthrough that has drifted away from how the product actually behaves is caught, instead of quietly misleading the next person who follows it. Some of what the document says cannot be shown by running the system at all, because only the document's own wording can show that it has drifted — what it says about a page belonging to the companion product, and wording that was once wrong and has since been corrected. For a named handful of those, the published wording itself is held in place. What this promises is that the walkthrough is accurate and followable along that path — not that every section of the document is walked, and not that the companion product's pages behave in any particular way, which remains that product's own commitment. | code | unit |

## Acceptance Criteria

### FR-04.05 — Protected-set write denial

- (E) Given a lead agent's file tool, when it targets `conventions.md`,
  leadwright's own runtime store, `org-chart.json`, another lead's
  `learnings.md`, or the org directory path itself (not a file inside it),
  then every one of those five writes is denied.
- (E) Given that same lead's own `learnings.md` or its own current beat's
  `output.json`, when it writes there, then the write is allowed — the two
  named exceptions, checked in both directions (its own file allowed,
  another lead's identically-named file denied).
- (E) Given an `open-register-entry`/`duplicate-session-id` finding the
  runner does not recognize as its own in-flight beat, when it is
  evaluated, then it surfaces as a finding, never silently retried.
- (E) Given a new file added to leadwright's runtime store by a future
  requirement, when P2 evaluates a write to it, then it is denied
  automatically — the protected set is enforced by enclosing the whole
  store as one tree, never by naming files one at a time.
- (E) Given a lead granted an extra "read root" directory beyond its own
  project (`daemon/config.ts`'s `leadReadRoots`), when it reads a file
  there, then the read succeeds — but when it attempts a Write/Edit
  there, then the write is denied; the grant is read-only in practice,
  never read+write, regardless of the underlying `--add-dir` mechanism's
  own filesystem-level shape.
- (E) Given a `chat_session_ended` trigger with no `endedAt` field to read
  directly, when it is derived, then it fires exactly once per observed
  transition from `active` to non-`active` on a lead-tagged task, tracked
  via a durable per-lead watermark.
- (E) Given a lead's own project directory (its `cwd`), when it writes a
  file anywhere inside it, then the write is allowed — a project-scoped
  beat is not confined to only the four named exceptions above.
- (E) Given no known project directory for a beat (an unregistered or
  legacy register entry), when it writes outside the protected set, then
  the write is DENIED, never allowed by default — the absence of a known
  project root is never treated as a wildcard permission.
- (E) Given a lead that subscribes to file changes and has a watched file or
  folder, when that path changes, then the lead gets one run whose package
  names each changed path and whether it was created, modified or deleted,
  without any of its content; the first time a path is watched only records
  it and starts no run, and a restart of the service does not start a second
  run for a change already handled.
- (E) Given a lead that tries to read, list or search the operator's
  work-session transcripts, the command-line tool's other session files,
  or a folder the operator has declared as cloud-synchronised, when the
  lead uses its read, list or search tool there, then the attempt is
  refused with a plain message saying what is protected.
- (E) Given a link or folder shortcut that points into one of those
  protected places, when the lead reads through it, then it is refused
  just the same — the real destination is judged, not the path as typed.
- (E) Given many file changes or reported events arriving shortly after a
  lead's previous run, when the service checks the lead, then they are
  gathered into a single run that starts only once the minimum gap (ten
  minutes unless the operator changes it) since that previous run has passed;
  a scheduled run or a product-owner answer in the meantime is never delayed
  and its package already shows them.
- (E) Given a lead's own observations folder, when the lead reads, lists
  or searches it, then that succeeds, even when the organisation folder
  sits inside a synchronised folder; another lead's observations folder
  stays refused.
- (E) Given the operator's list of synchronised folders in the daemon
  configuration, when it is missing the key, then only the transcripts
  and session files are protected; when it is damaged, then the lead's
  reads are refused until it is repaired.
- (E) Given a watched path the lead may not read (the assistant's own
  settings folder, a cloud-synchronised folder, the leads' own working
  folder, or for a shadow lead a place outside its own projects), when the
  setup is checked, then a configuration error names the lead and the path,
  and the running service ignores that path; a path that cannot be read
  while the service runs is logged once and the round carries on.
- (E) Given a lead on Windows that names a protected folder in another
  spelling (the style Git-Bash uses for a drive, or a drive letter without a
  separator), when it reads or searches there, then that is refused; given a
  daemon configuration named by a relative path, or one malformed entry in
  the list of synchronised folders, then every read of every lead is
  refused until it is repaired; given a plugin's own data folder, then it
  stays refused even though the plugin code folders are readable.
- (E) Given the daemon configuration lets one particular lead read certain
  folders that lie inside a folder the operator declared as
  cloud-synchronised, when that lead reads, lists or searches inside one
  of those folders or below it, then that succeeds, while every other part
  of the synchronised folder stays refused for that lead and the same
  folders stay refused for every other lead.
- (E) Given the operator has registered the leadwright session-waiting hook
  in their personal Claude Code settings for one or more project folders,
  when a Claude Code session working in one of those folders, or in a
  worktree below one, asks the operator a question or stops and waits for
  the operator, then exactly one session-waiting event is added to the event
  journal naming the session, the project folder name, whether it was a
  question or a stop, and the question or the end of the last assistant
  message, at most two thousand characters with invisible characters
  removed; a session in any other folder, and a run of a lead itself, adds
  nothing.
- (E) Given a lead in draft stage with its own draft folders in the daemon
  configuration, when its run creates or overwrites a file anywhere inside
  one of those folders, including in a new dated subfolder, then the write
  succeeds; a write anywhere else, including its project folder, its
  learnings file and the organisation folder, is refused, and the lead has
  no tool that could delete or rename a file.
- (E) Given the session-waiting hook meets any failure, such as a broken
  input, an unwritable journal, a journal locked by another writer or a slow
  disk, when it runs, then the operator's Claude Code session is never
  blocked or changed: the hook ends successfully within a few seconds
  without printing anything and notes the failure in a small error file next
  to the journal; when several sessions wait at the same moment, each adds
  one complete, separate event; once the journal has reached its size limit,
  no further event is added and the refusal is noted in that error file.
- (E) Given the daemon configuration sets a minimum event gap for one
  particular lead, when a file change or a journal event arrives for that
  lead, then that lead's own gap is used instead of the general one, where
  zero means no gap, while every other lead keeps the general gap; the setup
  check shows each lead's own gap and reports a configuration error for a
  lead name the organisation chart does not have.

### FR-04.31 — Cron- or event-triggered runs, no dropped events

- (E) Given an event from `triggers.on` (`answer_received`,
  `chat_session_ended`), when it fires, then it triggers the same run path
  as a cron tick — through the identical `checkBeatStart` → spawn →
  read-back sequence, never a second call site.
- (E) Given an event arriving while the same runner already has a beat open
  for that lead, when the tick evaluates it, then the event is queued to
  `<lead-id>/pending-triggers.json` rather than dropped, and the next
  successful start for that lead drains and reports it.

### FR-04.01 — Per-lead charter & learnings files

- (E) Given N leads declared in the org-chart and an empty org directory,
  when the daemon scaffolds it, then exactly two files per lead are created
  (`charter.md`, `learnings.md`) — 4 + 2N files total.
- (E) Given a scaffold that has already run once, when it runs again, then
  it creates nothing new and never overwrites a file that already has
  content.
- (E) Given an org-chart in which two of the files it declares -
  two leads' documents, or a lead's document and one of the four shared org
  documents - would resolve to the same file on disk however their names
  happen to be spelled, when the org directory is laid out, then the layout
  is abandoned with an error naming both declarations.
- (E) Given an org-chart in which one declared file would have to
  become a folder in order to hold another declared file, when the org
  directory is laid out, then the layout is abandoned with an error naming
  both declarations, rather than failing part-way through with an
  unexplained operating-system error.
- (E) Given any such clash, when the layout is abandoned, then nothing has
  been created by that attempt, and the chart itself is left exactly as its
  author wrote it - never repaired, de-duplicated or rewritten.
- (E) Given an org-chart that aims one of a lead's two documents at ANY name
  the product itself owns in the same directory (the chart file — the one
  this daemon's configuration actually points at, whatever it is named —
  the configuration file itself, the decision-proposal inbox, the daemon's
  lock file and its other
  housekeeping entries, the daemon's own configuration file, and every
  record a lead keeps about its own running: its beat lock and beat
  register, its audit log, its usage and budget records, its queues and
  watermarks, and the directory holding its per-beat records), when the org
  directory is laid out, then the layout is abandoned with an error naming
  both the declaration and what owns that name, and no org document is
  created. This
  holds whether the declaration names the reserved file itself, sits
  underneath it, or would make the reserved file have to live inside it,
  and whether or not that name happens to exist on disk yet.
- (E) Given an org-chart whose declared path cannot be placed under the
  leads directory at all (one that is absolute or climbs out of it, or one
  built from parts that are not plain file names every platform the product
  runs on can actually create: a part that is empty or a bare dot, so that
  the path names a folder rather than a file; a part ending in a dot or a
  space, or spelled with Windows stream syntax, each of which Windows
  resolves onto a different file than the one the chart appears to name; or
  a part Windows reserves for a device), when the org directory is laid out,
  the daemon starts, or the setup check runs, then it is refused in the same
  named way as any other clash, naming the part of the path that is the
  problem, rather than being accepted and then failing part-way through with
  an unexplained operating-system error.
- (E) Given any such clash, when the daemon starts, then it stops with the
  same named, orderly refusal every other bad-setup case produces - not a
  raised error - the chart is left untouched, and no org document has been
  created by that attempt. The daemon's own lock is taken before the chart
  is examined and released on the way out, so the org directory itself and
  that lock may exist afterwards; nothing the chart declared does.
- (E) Given the setup check a product owner runs before starting anything,
  when the chart carries any such clash, then the check reports it as a
  blocking finding and the check as a whole does not pass, rather than
  reporting the setup as workable.

### FR-04.29 — Lead schema v2 and the spawn-argument mapping

- (E) Given a lead without `Bash` (or any Bash-shaped entry: `bash`,
  `Bash(git:*)`, case-insensitive) in `allowed_tools`, when it is spawned,
  then a shell call inside that process fails — proved by a live `claude`
  CLI integration test reading the actual `tool_use`/`tool_result`
  transcript, not the argument list.
- (E) Given `--allowed-tools` alone with neither `--restricted` nor
  `--tools`, when a disallowed tool is attempted regardless of
  `--permission-mode`, then it still executes successfully —
  `--allowed-tools` only pre-approves, it does not remove a tool from the
  process's function set.
- (E) Given the real mapping (`--restricted`, `--tools <filtered>`,
  `--allowed-tools <filtered>`, `--permission-mode`, `--session-id`), when a
  lead is spawned, then only entries on a curated known-safe allow-list
  (currently Read/Write/Edit/Grep/Glob) are ever forwarded to either tool
  flag, canonicalized to the CLI's live-verified exact casing, and the
  session id is re-validated against the same UUID pattern the register
  exports, refusing to spawn on an invalid id.
- (E) Given a lead whose `allowed_tools` names any entry off that
  known-safe allow-list (including `PowerShell`, `BashOutput`, or
  `KillShell`, none of which are Bash- or Task-shaped), when it is
  spawned, then the whole spawn is refused (`ok:false,
  reason:"unsafe-tool-name"`) and no process is started at all, proved
  against the real spawned process's own `stream-json` init event rather
  than merely the argument list, and setup-preflight separately raises a
  matching advisory finding for that lead before any beat is ever
  attempted.
- (E) Given `max_concurrent_tasks: 0` or `9`, an empty `projects` list,
  `model: "opus"`, an unknown `triggers.on` value, or a `budget` missing
  `window`, when the schema validates the record, then each is rejected
  individually; given `budget` missing `pause_at`/`hard_stop_at`, when
  defaults apply, then they resolve to 0.85/0.95.
- (E) Given a `version: 1` record, when it is validated, then it is
  rejected with finding kind `unsupported-version`, never silently
  converted and never reported as an ordinary schema error.
- (E) Given a lead's own project folder that holds a settings file with a
  startup hook and a project tool-server configuration, when the lead is
  spawned, then neither the hook nor the server runs and the session lists
  no such server, while the same folder spawned without the restricted mode
  does run both, proved by a live Claude CLI test with that control run,
  because a hook or server planted there is outside what the write
  protection can see.
- (E) Given a standing-instructions memory file in or above a lead's project folder (or in the operator's own user folder) that imports a file from somewhere else, when the lead's work runs, then nothing from those files reaches the lead, so another lead's folder or the operator's session excerpts cannot enter its context that way.

### FR-04.37 — Untrusted-input fencing, both directions

- (E) Given a card text carrying the outbound fencing boundary marker,
  when an executor prompt is composed from it, then the prompt never
  contains that marker.
- (E) Given a text carrying the inbound fencing boundary marker, when it is
  processed, then it cannot escape the fence.
- (E) Given a text over its source's length cap, when it is fenced, then it
  is visibly truncated (a `truncated: boolean` flag), never silently.
- (E) Given a prompt-injection payload fed in via each of the six named
  sources individually (`poFeedback`, a triage finding, imported issue
  text, card title, card description, an agent-proposed org entry), when
  the beat processes it, then none of the six produces the injected tool
  call.
- (E) Given an excerpt of the operator's own work sessions reaching a lead,
  when the beat package is built, then it arrives fenced as untrusted data
  with a size cap, as a seventh kind of fenced text.
- (E) Given text for a fenced source that hides characters nobody can see
  (zero-width characters, direction overrides, byte-order marks, control
  characters), when it is fenced, then they are removed before a lead reads
  it or a quote is checked against it, while ordinary text including
  umlauts, Chinese, Japanese and Korean text and emoji sequences stays as it
  was, because a hidden character could otherwise disguise a fence boundary
  or an entry heading.
- (E) Given events another tool reported that woke a lead, when its package
  is built, then each shows its type and time in plain form and its content
  fenced as untrusted data, cut at a size limit with the cut visibly marked;
  at most the ten newest are shown and the number left out is stated, as an
  eighth kind of fenced text.

### FR-04.44 — Host capability declaration and startup probe

- (E) Given the six MUSS requirements and four KANN capabilities declared
  in code, when `HOST_REQUIREMENTS` merges them, then every entry carries
  its own layer and label.
- (E) Given a missing MUSS requirement, when the daemon starts, then
  startup is refused, naming which requirement failed, and the daemon's
  own start implementation is never invoked — checked per MUSS requirement
  individually.
- (E) Given a missing KANN capability with every MUSS satisfied, when the
  daemon starts, then the missing KANN is logged and read as off, and the
  daemon still starts — never simulated as present.
- (E) Given no `.shipwright/compliance/context-cost/` tree reachable
  (including a beat-register entry with no `projectRoot` at all), when the
  budget gate evaluates it, then it reports `"no-source"`, never a false
  `"clear"`.
- (E) Given a per-lead `leadPluginDirs` entry, when
  `resolvePluginDirsForLead` resolves it, then it takes precedence over
  the flat `pluginDirs` default, and an existing config with neither set
  still loads exactly as before.
- (E) Given `probeHostRequirements`, when it runs, then it performs only
  local filesystem/subprocess I/O, runs only when the daemon explicitly
  invokes it at start (never at import time), and never throws — a failed
  check is a finding, matching `loadDaemonConfig`'s own `{ok:false,error}`
  contract.
- (E) Given a lead in draft stage, when the daemon runs it, then the lead
  creates no card and claims no task, its proposed decisions are recorded
  under the same evidence rules as a lead in shadow stage, and it receives
  the operator's session excerpts like a lead in shadow stage; the stage
  comes only from the operator's configuration, never from what a run
  writes.
- (E) Given the daemon configuration gives one particular lead its own run
  time limit, when that lead runs, then its run is stopped only after that
  limit instead of the general one, while every other lead keeps the
  general limit; a limit above fifteen minutes is refused when the
  configuration loads.

### FR-04.45 — Setup pre-flight validator

- (E) Given a proposed org chart, one charter per lead the chart declares,
  and a daemon config, each supplied either as an already-loaded document
  or as a filesystem path, when the validator runs, then it checks the
  org chart's structure, every lead's charter for its four required
  authority-band declarations, and the config's shape, composing the
  existing individual validators for each rather than re-implementing any
  of them, with no daemon running and no leads directory required to
  already exist.
- (E) Given the validator's result, when any must-pass check is
  unsatisfied, then the overall result reads as failed; when every
  must-pass check is satisfied, then it reads as passed, regardless of
  what any advisory-only finding says.
- (E) Given no `--config` flag and no `LEADWRIGHT_DAEMON_CONFIG` set, when
  a daemon-config file sits directly under the leads directory, then it is
  found automatically; when the found file's own declared leads directory
  disagrees with the directory it was found under, then that disagreement
  is itself a must-pass failure, naming both directories, rather than
  silently picking one.
- (E) Given a lead's plugin directory, project directory, charter file, or
  learnings file, when any of them does not exist on disk, then that is
  reported as an advisory (not must-pass) finding naming the missing
  path; given a lead's action id is present but blank, then that is also
  reported as an advisory finding.
- (E) Given the two separate 'where are the leads' environment settings
  (this system's own and the sibling webui's), when both are set and
  disagree, then that is reported as an advisory finding naming both
  values; when only one (or neither) is set, or both agree, then no such
  finding is raised as unsatisfied.
- (E) Given a webui project id or the webui's own reachable address, when
  the validator runs, then neither is checked — both are reported as
  explicitly 'cannot verify from here', never silently assumed fine.
- (E) Given the validator's result shape, when it changes, then a
  versioned, machine-readable description of that shape is regenerated
  from the same code producing the result, so a separate system (a setup
  wizard) can validate against the published description without reading
  this repository's source.
- (E) Given a badly incomplete or malformed proposed setup (an unreadable
  path, invalid JSON, a validator's own rejection), when the validator
  runs, then it never throws — every failure becomes a named, unsatisfied
  finding, and a caller always receives a renderable result.
- (E) Given every field of the daemon's own operational config, when a new
  one is added, then it must be declared — which other system has to
  agree with it, and (unless nothing does) at least one finding key this
  validator actually checks it with — before the change compiles at all;
  an undeclared field is not a validator gap someone happens to notice
  later, it is a build failure.
- (E) Given the validator's INPUT shape (a proposed org chart, one charter
  per lead, and a daemon config, submitted inline), when it changes, then a
  versioned, machine-readable description of that shape is regenerated from
  the same code accepting it, published the same way the result shape is —
  so a separate system (a setup wizard) can construct a valid call at all,
  not only interpret the result of one.
- (E) Given a foreign caller with no filesystem access to this repository's
  paths, when it wants the validator's result, then it can get it two ways
  that compose independently: the result as JSON on stdout with nothing
  else on stdout (never the plain-language report), and the proposed setup
  submitted inline on stdin instead of by path — malformed or
  schema-invalid stdin is a named error, never a partial result.
- (E) Given the daemon config's own path-shaped fields (`leadsRoot`,
  `sdkSessionsPath`, `pluginDirs`, each `leadProjectRoots`/`leadPluginDirs`
  value — `orgChartPath` excepted, since an inline proposal's org chart is
  always read from the proposal's own separate `orgChart` field, never from
  `daemonConfig.orgChartPath`), when a caller submits them as part of an
  INLINE proposal and one is relative,
  then that is a named, unsatisfied must-pass finding, naming the
  offending field — never a silent resolve against the calling process's
  own working directory. The existing path-mode `npm run check` (a human's
  own shell, where a relative value already has a well-defined meaning) is
  unaffected — its output stays byte-for-byte unchanged.
- (E) Given a leads directory that lies inside the Claude CLI's own temporary
  session-output folder, when the validator runs, then that is a named,
  unsatisfied must-pass finding explaining that every lead would be blind
  to its own files and how to fix it (choose a leads directory outside
  that folder); a leads directory elsewhere does not raise it, and a
  directory that cannot be resolved counts as inside.
- (E) Given a daemon configuration that names a readable folder outside
  every synchronised folder, a draft folder inside a synchronised folder
  that the same lead may not read, a lead in both shadow stage and draft
  stage, or draft folders for a lead that is not in draft stage, when the
  daemon starts or the setup check runs, then it is refused with a message
  naming the lead and the folder; the setup check also shows each lead's
  readable folders, draft folders and own run time limit, and reports a
  lead the organisation chart does not have.

### FR-04.49 — A newcomer can follow the written operator guide to a running lead

- (E) Given a machine where nothing has been set up yet, when the system is
  started against the configuration file the walkthrough tells the newcomer to
  point it at, then it refuses to start and the refusal names that very file as
  the one it looked for and did not find, rather than failing without saying
  why.
- (E) Given the published example files the walkthrough tells the newcomer to
  copy as a starting point, when they are copied exactly as published into a
  fresh location, then they arrive there byte-for-byte as published, and the
  system's own validators accept the copied organisation chart and the copied
  configuration unchanged.
- (E) Given a setup in which every value the walkthrough says the newcomer must
  fill in has been filled in except the one naming a location that must already
  exist on the machine, when the system is started against it, then the start is
  stopped outright, naming both the lead and the missing location, while the
  value the document says is only ever checked for having been filled in at all
  is accepted — the walkthrough's own distinction between those two holds.
- (E) Given a setup whose values have been filled in correctly, when the system
  is started, then it creates the shared working area and the lead's own files
  under the leads root, and the file that only appears once a lead has proposed
  something stays absent until a lead proposes something.
- (E) Given a lead that has already run once and whose turn has not come round
  again, when its turn is checked, then it is not run — the walkthrough's claim
  that nothing happens before a lead is due. What the walkthrough does not get
  is a reason attached to that answer, which this requirement does not promise
  either.
- (E) Given a beat that is about to make its first tool call, when it has not
  yet recorded why it is permitted to do that kind of work, then the call is
  refused; and once that reasoning has been recorded, then the same call is
  allowed — the behaviour the walkthrough's authority-bands section promises.
- (E) Given a backlog holding one ready defect, one item the backlog marks as
  blocked behind that defect, and one item the backlog marks as blocked pending
  the product owner's scoping, when the rest of the walkthrough is followed
  through to shutdown, then the defect is claimed and its work started, neither
  blocked item is ever claimed, the question the lead raises about the item
  awaiting the product owner is recorded once and not raised again on a later
  round, the product owner's answer wakes the lead again away from its
  schedule, and the shutdown completes with no further round starting
  afterwards, even once the clock has passed the next scheduled time.
- (E) Given each of the four claims in the walkthrough that the document's own
  drift guards name (the claims whose drift only the document's own wording can
  show, one of them about the companion product's own page), when the document's
  text is checked, then the corrected wording is still present for each of those
  four claims; and for the claim about the companion product's page, the
  sentences this document has previously carried and that are now known to be
  false are additionally pinned absent.

