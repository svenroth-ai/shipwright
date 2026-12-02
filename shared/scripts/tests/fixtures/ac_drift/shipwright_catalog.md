# Fixture: shipwright catalog excerpt (FR-01.01 drift case, clean FRs)

## Functional Requirements

| ID | Area | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|
| FR-01.01 | Adopted | End-to-end delivery pipeline | Must | Run the whole delivery pipeline end to end in one conversation — requirements, design, planning, build, test, release notes and hosting, in that order — so a change moves from a plain description to delivered work without the operator driving each phase by hand. Security scanning and audit evidence are deliberately not steps of it: the first runs on its own, the second happens alongside every phase. | code | unit (inferred) |
| FR-01.02 | Adopted | Project decomposition into scoped units | Must | Turn a project description into well-scoped, individually deliverable requirements, and write the starting guidance an assistant needs to work inside that project. | code | unit (inferred) |
| FR-01.03 | Adopted | Implementation planning with independent review | Must | Produce an implementation plan from research and an optional interview, structured so the build phase can consume it one section at a time, tests first. No plan reaches the build phase unreviewed: an independent reviewer always checks it first, two independent external language models review it by default on top of that, and if the outside reviewers cannot be reached the independent reviewer's check is what carries the gate rather than the plan's own author re-reading it (unless that reviewer itself could not be reached either, in which case the route taken is recorded as such). The same review step asks a second, separate question — whether the work should be built at all — of the same two external reviewers, over a short brief that withholds the plan's own reasons for rejecting the alternatives. | code | unit (inferred) |
| FR-01.04 | Adopted | Mockups from requirements | Should | Turn requirements into clickable mockups — standalone screens and the flows between them — that can be refined by conversation before any production code is written. | code | e2e (inferred) |
| FR-01.05 | Adopted | Test-driven build of planned sections | Must | Turn one planned section into working code that does what the section specified and matches its design mockup — one section at a time, on its own branch. The engineering discipline it works under — test-first, code review, safe conventional commits — is the framework's, applied here rather than owned here. | code | unit (inferred) |
| FR-01.06 | Adopted | Multi-level project testing | Must | Run the project's tests at every level it has — unit, integration, database, end-to-end and smoke — and produce one record in which each level carries an explicit outcome or a stated reason it did not run. Compare the built screens back to their mockups, hold the project to the performance budgets it declared, and report which of the declared pairs of code that write and read the same stored format appear to have no test covering them. | code | unit (inferred) |
| FR-01.07 | Adopted | Security scanning and remediation | Must | Scan the project with several independent checks — flaws in the code, unsafe dependencies, leaked secrets, and attempts to hijack the assistant's own instructions — and report everything they find in one shape, publishing it to the code host's security surface as well. Inside a project the framework already manages, it drives the fixes through to completion; pointed at any other repository it reports what it found and offers to hand the findings over to be worked through. A finding the project formally accepts is recorded in a register kept with the project, so it stays visible instead of quietly disappearing. | code | unit (inferred) |
| FR-01.08 | Adopted | Deployment and rollback | Should | Release the project to a configured hosting target and prove it is actually alive before calling it done — asking repeatedly until a deadline the target itself sets, so a slow start is not mistaken for a failed release, and treating no answer by then as a failed one. The way back to a previous version puts back the version that was asked for, refuses when stored data has already moved past it, and — if it fails part-way — says plainly that nothing is confirmed running and stops. Every supported target carries a written record of its way back and of what that does about stored data that has already moved on. Jelastic (Infomaniak) is shipped; Vercel and a container-on-a-server target are documented as stubs. | code | unit (inferred) |
| FR-01.09 | Adopted | Release notes and changelog | Must | Turn the commit history into a release note a human can read, tag the release, open the release pull request, and publish a readable summary to the code host's release page (best-effort, forward-only). | code | unit (inferred) |

## Acceptance Criteria

### FR-01.01 — End-to-end delivery pipeline

- (E) [AC01] Given a described change, when the pipeline is run, then the phases are
  carried out in their fixed order, each one handing what it produced to the
  next, until what was described exists as delivered work — the operator does not
  invoke each phase by hand.
- (E) [AC02] Given a phase that did not satisfy its own checks, when it is asked to be
  marked finished, then it is not — the run pauses for a person to decide, so a
  phase is never quietly counted as done on work that failed its own test.
- (E) [AC03] Given a person decides to go ahead regardless, when the phase is marked
  finished anyway, then what was overridden and why is recorded — so afterwards
  "passed its checks" and "was waved through" can still be told apart.
- (E) [AC04] Given a run that was interrupted part-way, when it is picked up again,
  then it continues at the phase it had reached rather than starting over, and
  the document a person reads on returning states which phases are finished and
  which one was interrupted — the run already knows this; the point is that the
  person is told without having to ask.
- (E) [AC05] Given any surface the assistant runs on — including editor extensions and
  desktop chat, neither of which can open a second bound session — when a
  pipeline run starts, then every phase is driven inside that one conversation,
  so the run advances instead of stalling at the first phase.
- (E) [AC06] Given the pipeline has run to the end, when someone asks what it covered,
  then scanning for vulnerabilities is not among it — that runs on its own
  schedule and on its own request — and the audit evidence was not a step
  either but was kept up alongside every phase. A finished pipeline is not a
  security clearance.
- (E) [AC07] Given a run configuration written before one-conversation mode became the
  only mode, when any command tries to advance that run, then it is refused with
  a one-line instruction for how to migrate it, and is never silently
  reinterpreted. The run still opens for reading, so past runs stay inspectable.
- (E) [AC08] Given a phase's completion checks ask whether the handover note a person
  reads on returning is current, when that is decided, then it is decided by
  whether that phase itself left the note for its own most recent completion —
  not by how recently the file was written, so a run that spent a long time
  waiting is never reported as stale, and not by an identifier the caller
  supplies, which several phases share and therefore cannot tell them apart. A
  phase that finished after the note was written is reported as having left
  none, even where a later phase legitimately replaced it. A phase whose work
  never produces such a note is named as out of scope rather than reported as
  failing, and a check that cannot reach an answer — including one where the
  records are too coarse to say which of two things happened first — says which
  part it could not settle instead of passing.
  (iterate-2026-07-27-c3-phase-history-join)
- (E) [AC09] Given a project has chosen its technology profile, when the preview, the tests or the
  local server step run, then each follows that profile instead of assuming one default
  stack; a profile with no web server is answered with a plain "no server for this
  project" result rather than a crash; and a project that has no hosting target ends the
  pipeline after the release notes, with the hosting checks skipped.
  (iterate-2026-10-10-profile-aware-phases)
- (E) [AC10] Given a technology profile of the same name exists in the project, in the user's own
  settings and in the product, when a profile is looked up, then the project's own is
  used first, then the user's, then the product's, the first one found being used whole
  and never blended with another; a profile that is malformed is reported as such rather
  than quietly skipped; and the profiles on offer can be listed, and each one checked for problems, on request.
  (iterate-2026-10-24-s1-resolver-core)
- (E) [AC11] Given a project is a conversation-driven app that runs on the operator's own machine
  with nothing to deploy, when the operator chooses the ready-made profile for such
  apps, then planning, building, previewing and testing all follow it, including the
  address where its local page can be opened, and no hosting target is asked for.
  (iterate-2026-10-25-b4-chat-first-profile-sc)
- (E) [AC12] Given the project brief names a technology profile, when the pipeline starts, then that
  named profile is checked and used in preference to one guessed from the brief's
  content, and it carries through the rest of the run; a name that is unknown or
  unusable is never swapped for another profile or silently dropped, and instead the run
  stops and shows the name asked for and the reason it cannot be used.
  (iterate-2026-10-25-b2b-wizard-brief-explicit-profile)
- (E) [AC13] Given a stack profile declares its architecture rules as structured entries, when the profile is checked, then every bundled profile is still reported valid, and an old-style list of plain sentences is accepted too.
- (E) [AC14] Given a profile still uses the old plain-sentence list of architecture rules, when the profile is checked on request, then a warning is shown, and no other phase prints that warning.
- (E) [AC15] Given one architecture rule names both a linter fragment and a list of checking files, when the profile is checked on request, then that rule is reported as an error, the remaining rules stay usable, and the profile itself stays valid.
- (E) [AC16] Given a project's stack profile declares architecture rules, when the project is scaffolded or adopted, then its conventions file carries them in one marked block, and rules that are only instructions say so; a profile with no rules gets an explicit line saying none are declared.
- (E) [AC17] Given the rules block is already in the conventions file, when the tool runs again on an unchanged profile, then nothing changes, and text outside the block is never touched.
- (E) [AC18] Given the Supabase web app stack profile, when its architecture rules are checked, then each of the six rules states what it requires and why, says how it is kept, and the profile is still reported valid.
- (E) [AC19] Given a new Supabase web app project built from the shipped examples, when the lint rule for direct database client use and for direct fetch calls in components is applied to those examples, then no example is flagged, and a seeded violation of each rule is flagged.
- (E) [AC20] Given a new Supabase web app project, when the shipped route and component examples are read, then none of them uses the database client or fetch directly in a way the architecture rules forbid, and the architecture rules are written down once instead of repeated in several example files.
- (E) [AC21] Given a new Supabase web app project is scaffolded, when the project's lint configuration is written, then it carries the profile's two lint rules unchanged, after the parser setup and as the last entries, so nothing placed before them can weaken them.
- (E) [AC22] Given the shipped lint configuration for a Supabase web app, when the real linter runs over the shipped examples plus one seeded violation per rule, then every seeded violation is reported by its rule, no example or exempt file is reported, and the configuration loads without error.
- (E) [AC30] Given a Claude Code plugin repository whose code is Python, when a stack profile is chosen for a new project by name, then a bundled profile for plugin projects exists, is reported valid, and carries the same Python version, test command and lint command as the generic Python profile together with the plugin projects' architecture rules.
- (E) [AC31] Given an existing repository is analysed for adoption, when it is a Python repository (a Python project manifest at the root and no JavaScript dependencies) with a .claude-plugin folder at the root or under plugins/*/, then the plugin-project profile is matched wherever the generic Python profile would have matched with the same score (a project or user profile still wins by source, and a repository that matched nothing stays generic); a repository of another language keeps its match; and a Python repository without that folder keeps the match it had.
- (E) [AC32] Given a bundled profile's architecture rule names a checking mechanism, when the profiles are checked, then every named file exists in the shipped plugins or shared folders and is registered where it runs, and a checker that nothing runs is stated as instruction only.
- (E) [AC33] Given the Shipwright repository uses its own project stack profile, when the profile named in each of its run, project and build configurations is resolved, then every one resolves to that project profile, which equals the bundled plugin profile on everything except its name, description and architecture rules, contains every bundled rule, adds only rules whose checking mechanisms exist and are run by something, and the repository's conventions file carries the current rendered rules block.
- (E) [AC34] Given a project's conventions file carries a rules block, when the code reviewer checks a change, then it reports each violated rule by the rule's name, raises a finding for a judgement-only rule only with the rule and the offending line, skips with a plain note when the block says no rules are declared, and reports a stale or duplicated block as a finding instead of trusting it.
- (E) [AC35] Given a developer wants to add an architecture rule, when they read the building guide, then it explains the rule fields, the closed list of enforcement classes with the rule that a checking mechanism counts only if something runs it, where profiles live, how to re-render and the known limits, and its example rules pass the real rule loader.
- (E) [AC36] Given a Supabase web app project whose lint configuration no longer carries the profile's architecture lint rules, when the build phase is checked, then every missing rule is reported as a failure that names the rule and the repair, a changed rule is only a warning, and the check passes once the rules are back.
- (E) [AC37] Given the same project, when the repair is applied, then the missing rules are appended to the existing lint configuration without touching anything else, a second run changes nothing, and a configuration the tool cannot edit safely is reported and left untouched.
- (E) [AC38] Given a stack profile rule carries a linter fragment, when the rules block is rendered into a project's conventions file, then the line says the fragment comes with the scaffold template and is enforced only where the project's linter config carries it, and never claims the rule is checked by the linter.
- (E) [AC39] Given a phase that reports it is waiting for something outside the run, such as a release whose request still has to be merged on the code host, when that report reaches the run, then the phase is counted neither finished nor failed, no later phase starts and the run is not reported finished, the run tells the operator what to do next together with the link to the request, and when the run is picked up again that same phase runs again, so a later successful result moves on to hosting or ends the run where there is no hosting target.

### FR-01.02 — Project decomposition into scoped units

- (E) [AC01] Given a project description and the interview about it, when setup is
  declared finished, then what exists is a catalogue of requirements, each one
  scoped so it can be delivered on its own, together with the starting guidance
  an assistant needs to work inside that project.
- (E) [AC02] Given a capability being written up as a requirement, when it cannot be
  given acceptance criteria that a single delivery would satisfy, then it is too
  broad and is divided — being unable to enumerate what would settle it is the
  signal that it names several capabilities at once.
- (E) [AC03] Given the project description and the interview, when setup is declared
  finished, then every capability the person described is present as a
  requirement — nothing they raised is silently dropped.
- (E) [AC04] Given the requirements produced, when they are read back, then none
  describes work the person did not ask for or confirm, so setup cannot quietly
  invent scope.
- (E) [AC05] Given a requirement is recorded, when setup is declared finished, then it
  carries acceptance criteria its author has confirmed — no requirement leaves
  this phase unelaborated, because in a new project the person who could answer
  is in the conversation and leaving it blank is declining to ask.
- (E) [AC06] Given a requirement is recorded, when setup is declared finished, then how
  we know it is recorded against it, and in a new project that is a person's
  confirmation — the "unconfirmed assumption" basis does not appear, because
  here, with the person in the conversation, unconfirmed means unasked — and where the
  answer genuinely does not exist yet, what would settle it is named, so an
  honest gap is distinguishable from an unasked question.
- (E) [AC07] Given a requirement is recorded, when setup is declared finished, then
  every angle of its context has been walked and left a trace — its purpose, its
  boundaries and edge cases, how it behaves when things go wrong, the terms it
  introduced, the reason behind any hard-to-reverse choice, and what it will
  deliberately not do — so it is complete because each angle was considered, not
  because the questions ran out; in a new project none of these is left blank.
- (E) [AC08] Given a requirement sentence is authored, when it is written, then it
  carries no file name, no decision-record number, no code symbol and no HTTP
  verb.
- (E) [AC09] Given a requirement sentence is authored, when it is written, then it
  states the capability in language a product owner can sign off without
  decoding jargon, and drops no behavioural guarantee for the sake of plainness.
- (E) [AC10] Given terms were sharpened during the interview, when setup is declared
  finished, then the project's own vocabulary is captured as a context glossary
  — the project's domain terms, kept separate from the framework's own
  vocabulary — carrying no implementation detail, so two readers cannot take one
  word two ways.
- (E) [AC11] Given a choice made during setup is hard to reverse and surprising without
  context, when it is made, then the reason behind it is recorded and reachable
  from the requirement it shapes.
- (E) [AC12] Given setup infers something it was not told — whether this is a web app
  or a command-line tool, the stack, how data is stored, how people sign in —
  when the interview begins, then those inferences are stated back for
  correction before the first clarifying question, so a wrong guess is caught
  cheaply instead of silently shaping everything after it.
- (E) [AC13] Given the requirements, when the project is divided for delivery, then
  each part has one cohesive purpose and few enough moving pieces to plan in one
  sitting — or, when the project is genuinely one coherent system, it is
  deliberately left as a single part, which is a valid outcome and not a
  failure.
- (E) [AC14] Given a project has been set up, when setup is declared finished, then the
  starting guidance an assistant needs to work correctly inside the project
  exists, so a fresh session does not have to re-derive the project's shape from
  the code.
- (E) [AC15] Given a change retires a requirement, when the requirements document is
  updated, then the retired requirement moves into a clearly marked retired
  section instead of being deleted; coverage reporting stops counting it as
  live, and its number stays permanently taken.

### FR-01.03 — Implementation planning with independent review

- (E) [AC01] Given requirements to implement, when planning is declared finished, then
  what exists is an implementation plan divided into sections the build phase
  can take one at a time — not a single undivided document.
- (E) [AC02] Given a plan is being produced, when the step in which independent
  outside reviewers check it cannot run because they are not set up, then the
  run stops and asks whether to set them up or continue without that
  review — it is never skipped quietly.
- (E) [AC03] Given the outside reviewers cannot be reached or have been switched
  off, when the plan's review step ends, then an independent reviewer has
  still checked the plan against the requirements and its findings are each
  folded in or recorded with a reason — the step is never satisfied by the
  plan's own author re-reading it, unless that independent reviewer itself
  could not be reached either, in which case the route taken (a self-review
  by the plan's own author) is recorded as what happened rather than
  presented as an independent check.
- (E) [AC04] Given that review step has ended by any route — reviewed, declined by the
  operator, or switched off in configuration — when the plan is divided into
  sections, then the route taken is on record, and dividing it refuses to begin
  while no route has been recorded.
- (E) [AC05] Given the requirements the plan is written from, when the plan is declared
  finished, then every one of them is assigned to at least one section.
- (E) [AC06] Given a finished plan, when its sections are checked, then every section
  traces back to at least one requirement it serves, so a plan cannot quietly
  add work nobody asked for.
- (E) [AC07] Given the sections, when the plan is declared finished, then each
  one says what it is for, lists its implementation steps, and states
  how it will be tested.
- (E) [AC08] Given a section, when someone builds it, then that section together with
  the prerequisites it names is enough to implement it — a builder does not have
  to read the other sections to know what to do, because the section names what
  it depends on, the files it expects to touch, and how it will be tested.
- (E) [AC09] Given the outside reviewers are available, when the plan is reviewed, then
  they are asked a second question as well — whether the work should be built at
  all, and what the smallest thing that would do is — and they are asked it over
  a short summary of the problem and the options rather than over the plan, with
  the plan's own reasons for rejecting those options left out, so their answer
  is not a restatement of the author's.
- (E) [AC10] Given that second question is being asked, when the summary is assembled,
  then handing the reviewers the plan in its place is refused outright rather
  than quietly accepted, because a review of the plan reads identically to a
  review of the summary and would be trusted as one.
- (E) [AC11] Given either reviewer answers that the work should not be built this way,
  when the plan is declared finished, then the run stops and asks a person to
  choose — take the alternative, keep the plan with the reason written down, or
  rework it — and the choice is on record before any code exists.
- (E) [AC12] Given an outside review raised findings, when the plan is declared
  finished, then each finding has been either folded into the plan or recorded
  with the reason it was rejected — a review whose findings were only counted has
  not been done.
- (E) [AC13] Given two of the outside reviewers reached opposite conclusions about the
  plan as a whole — one endorsing it, the other saying the approach is wrong —
  when the review step ends, then that disagreement is recorded as its own
  outcome and put to the person to decide, and dividing the plan into sections
  refuses to begin until their decision is on record. The same holds when one
  reviewer's conclusion could not be read at all, or when only one of the two
  answered: neither is agreement. Two independent reviewers exist so that
  disagreement is noticed, which a single count of findings cannot show.
- (E) [AC14] Given a project with a user interface, when the plan is declared finished,
  then it names the end-to-end journeys that must work, so the test phase has
  something concrete to verify the build against.
- (E) [AC15] Given a section that needs something another section produces, when the
  plan is written, then it names which sections it presupposes, and the order
  they are numbered in never places a prerequisite after the section that needs
  it — stating the dependency is what makes the order something that can be
  checked rather than merely intended.
- (E) [AC16] Given a planning session that was interrupted, when it is resumed, then it
  continues from the step it had reached rather than starting over, and a plan
  whose review was never recorded is sent back to be reviewed rather than
  resumed past it.
- (E) [AC17] Given a finished plan, when it is handed on, then no production code has
  been written and no tests have been run — planning stops at the plan.
- (E) [AC18] Given design decisions taken during planning that go beyond what the
  chosen technology stack already settles, when the plan is written, then each
  is recorded in the project's decision log with its reasoning.
- (E) [AC19] Given one of the outside reviewers answers but does not actually deliver a
  review — nothing at all, or an answer the provider itself reports as cut off
  mid-sentence — when the review step reports its result, then that reviewer is
  recorded as having failed, with the reason, rather than as having reviewed.
  If neither reviewer delivered, the step fails loudly instead of passing.
  (iterate-2026-07-27-name-the-blocker)
- (E) [AC20] Given the default outside reviewers are invoked, when their results are
  recorded, then they are identified truthfully as DeepSeek and OpenAI — never
  with DeepSeek hidden behind the historical Gemini name — and the OpenAI arm
  keeps its selected GPT model. Historical Gemini/OpenAI records remain readable
  as historical evidence. (iterate-2026-08-03-p2-33-deepseek-zdr-review)
- (E) [AC21] Given DeepSeek is asked to review project material, when its route is
  selected, then only deliberately configured US or EU endpoints whose
  zero-retention handling has been verified may receive it. If none is
  available, that reviewer is reported unavailable and the route is not widened
  to another provider, region, retention policy, or to Gemini.
  (iterate-2026-08-03-p2-33-deepseek-zdr-review)
- (E) [AC22] Given the outside reviewers cannot be reached, have been switched
  off, or have not yet answered, when the plan's review step asks whether the
  work should be built at all, then an independent internal reviewer has
  already asked and answered that same question first, before the outside
  reviewers, so that question is never left unasked
  merely because no outside model was available.
  (iterate-2026-09-28-architecture-review-internal-arm)
- (E) [AC23] Given a project that requires every outside reviewer to answer, when
  fewer reviewers answered than were set up, then the review step reports that
  it did not succeed, names the reviewers that are missing and ends with an
  error; a project that has not asked for this still proceeds on a single
  reviewer's opinion. Either way, the number of reviewers that were set up is
  reported next to the number that answered, and the recorded review state
  marks a one-reviewer pass as partial instead of plain completed.
  (iterate-2026-11-11-review-require-all-legs)
- (E) [AC24] Given a project that lists, in order, the routes its GPT outside
  reviewer may use, when a route is unavailable or fails while the review is
  running, then the next route in the list is tried, and the review reports
  every route that was skipped or failed together with its reason, so extra
  metered cost stays visible; a project that has not listed routes behaves
  exactly as before.
  (iterate-2026-11-11-review-route-list)

### FR-01.04 — Mockups from requirements

- (E) [AC01] Given requirements with a user-facing side, when design is declared
  finished, then every one of them has at least one screen — none is left
  without a mockup. In an autonomous run with a brief package, a capability whose brief section states `UI: none` is recorded as having no screen by rule, not by a question.
- (E) [AC02] Given screens have been designed, when design is declared finished, then
  the design tokens a build needs — colours, typography, spacing — exist as one
  reusable definition, so the build matches the design instead of guessing at
  it.
- (E) [AC03] Given screens that belong to a single journey, when design is declared
  finished, then the path between them is shown as a flow, not only the screens
  in isolation, so the route a user takes can be reviewed before it is built.
- (E) [AC04] Given screens covering the user-facing requirements, when the design is
  approved, then each of those requirements records which screen stands for it,
  so the build knows what each requirement is meant to look like.
- (E) [AC05] Given shared page furniture — navigation, header, footer, branding — when
  screens are produced, then every screen takes it from one definition, so no
  two screens disagree, and changing it once updates all of them.
- (E) [AC06] Given a generated mockup, when someone opens it, then it displays in a
  browser on its own — no build step, no server, and no dependency install.
- (E) [AC07] Given requirements with a user-facing side, when mockups are produced,
  then the look and feel is put to a person for approval on a few representative
  screens before the rest are generated — the phase waits for that approval
  rather than generating every screen in a style that might be rejected.
- (E) [AC08] Given a full set of mockups, when design is asked to finish, then it does
  so only after a person has reviewed them and approved — design never declares
  itself finished on its own, and feedback rounds continue until the person
  approves.
- (E) [AC09] Given the operator supplies mockups of their own, when the phase runs,
  then those are taken as given and only the missing screens are generated —
  supplied work is never overwritten.
- (E) [AC10] Given feedback on a single screen, when it is applied, then only that
  screen is regenerated and the others are left untouched.
- (E) [AC11] Given a round of feedback changes what a screen or a flow *does* — a step
  added, an option removed, a path through the product reordered — and not merely
  how it looks, when the design is approved, then the requirement it belongs to is
  corrected to say so. Design is where flows are rightly rethought, so what is
  learned there reaches the requirements instead of living only in the mockup.
- (E) [AC12] Given the design phase runs, when it produces its output, then what it
  produces are review mockups, not production code — the build phase writes the
  real thing, so a mockup is never mistaken for the shipped implementation.
- (E) [AC13] Given the operator keeps their brand in a design system, when
  the look and feel is chosen, then the brand is taken from it rather than
  guessed, and anything that would make the mockups hard to read is corrected
  and reported, so the mockups carry the brand without breaking readability.
- (E) [AC14] Given a design brief describes a conversation-driven app (a chat beside a working
  pane), when its mockups are produced, then every command a person can type is tied to
  the pane screen it opens and checked against the requirements that screen serves, and
  one flow mockup is produced for each journey the design brief names without anyone drawing it by hand; a
  command that points to a screen that does not exist, or one that does not serve the
  stated requirement, is reported as an error instead of being accepted.
  (iterate-2026-10-26-b3b-chat-first-design)

### FR-01.05 — Test-driven build of planned sections

- (E) [AC01] Given a planned section, when building it is declared finished, then what
  exists is working code that runs — the section has been turned into part of
  the product, not into a description of one.
- (E) [AC02] Given a request to build, when no planned section is named, then it
  refuses and says that unplanned changes belong to the change workflow — build
  works from a plan, one section at a time.
- (E) [AC03] Given a planned section, when it is built, then the result does exactly
  what that section specified — every acceptance criterion the section carries is
  met, none silently skipped or quietly downgraded, and nothing outside the
  section's scope is added.
- (E) [AC04] Given a section that changes what the user sees and a design mockup exists
  for it, when it is built, then the mockup is read first and used as the
  baseline, and the built screen is checked back against it — a mockup is never
  ignored, and never loosely approximated in place of matching it.
- (E) [AC05] Given the approved mockup and the section's own description contradict each
  other, when that is noticed, then building stops and a person decides — because
  the mockup is the thing someone actually looked at and judged against real use,
  the expected outcome is that the requirement is corrected to match it, not that
  the mockup is quietly overridden or quietly followed. In an autonomous run (a
  brief package governs it, or autonomy is autonomous) the plan has already decided
  it by a fixed rule — the approved screen wins over section text, a value the brief
  explicitly sets to override the screen wins over the screen — and recorded that as
  a design decision, so building follows it without asking; only a case that rule
  cannot decide still stops for a person.
- (E) [AC06] Given a section cannot be built without touching something shared that lies
  outside it, when that change is made, then it is the smallest one the section
  needs and it is recorded as belonging to that section — "nothing outside the
  section" forbids unrequested extra work, not the work the section needs to
  function.
- (E) [AC07] Given a planned section, when build calls it finished, then the section's
  behaviour is proven by tests that pass — it is never declared done on unproven
  code.
- (E) [AC08] Given a completed section, when it is delivered, then it arrives as one
  self-contained unit — one section, one branch, one commit — under the
  framework's delivery discipline (the constitution's how), which build follows
  rather than restates.
- (E) [AC09] Given an assistant is about to run a command, when that command would overwrite the
  shared main branch's history by force, then it is stopped; any other command, including
  one that only mentions it, runs untouched. When the precise check cannot reach a
  decision, a coarser fallback applies that errs towards stopping a forced push that
  mentions the main branch, rather than letting one through.
  (iterate-2026-10-08-validate-command-force-push-fp, iterate-2026-11-08-fix-overstated-acs)
- (E) [AC10] Given a planned section has passed the internal reviews, when its build is finished,
  then an independent outside review of that section's code change runs by default, the same as
  for any other finished change, unless the operator has switched it off; it is skipped, with
  the reason shown, when the outside reviewers are not set up or there is nothing to
  review, and the operator is warned that the change is sent to outside providers.
  (iterate-2026-10-10-build-review-record-external)

### FR-01.06 — Multi-level project testing

- (E) [AC01] Given a project with tests, when the test phase runs, then the tests are
  actually executed at every level the project has — unit, integration,
  database, end-to-end and smoke — and it is their real outcome that is
  reported, not a summary of what was expected to happen.
- (E) [AC02] Given the test phase reports, when its record is read, then every test
  level the project has carries an explicit outcome — passed, failed, or not run
  with a stated reason — and for the levels the pipeline itself checks, a skip
  with no reason given stops the phase from being called complete.
- (E) [AC03] Given the phase completes, when the record is read, then it shows tests
  were run and counted — a record showing nothing executed is never accepted as
  a passing one. What is checked is the record; that it matches what actually
  ran rests on the phase writing it honestly.
- (E) [AC04] Given a level or check that could not start, or could not reach what it
  needs to run, when results are reported, then it is recorded as not run, with
  the reason — never as passed.
- (E) [AC05] Given test results that record having been produced outside a pipeline
  run, when the pipeline asks whether this change was tested, then they are
  refused and the tests are run again in context — results from elsewhere never
  stand in once they say so.
- (E) [AC06] Given the browser tests have run, when their numbers are recorded, then the
  numbers are the ones the test tool itself reported, and any difference from
  what was first written down is corrected and the correction noted.
- (E) [AC07] Given a project with no browser tests yet and a plan describing user
  journeys, when the test phase runs, then runnable tests are written from those
  journeys instead of the whole browser layer being skipped for want of them.
- (E) [AC08] Given a plan describing several user journeys and browser tests that
  already exist for some of them, when the test phase runs, then each journey is
  reported individually as covered or not — a journey added to the plan later is
  never passed over because some other journey has a test. On a project built
  from scratch an uncovered journey stops the phase; on a project onboarded from
  an existing codebase it is recorded as a follow-up for onboarding instead.
  Whether a test genuinely exercises its journey is offered as an indication,
  never as proof.
- (E) [AC09] Given a check that reports a failure without stopping the run, when the
  session ends, then a tracked follow-up remains — so a suite that has been
  failing for weeks is distinguishable from one that started failing today.
- (E) [AC10] Given a project that declared which failures predate its onboarding, when
  the test phase reports, then those are reported as known and accepted,
  separately from genuine failures, and the run is not called failing on their
  account — the same list the audit phase reads, so the two never describe one
  run differently. A declared list that cannot be read excuses nothing, and says
  so.
- (E) [AC11] Given a test that failed and then passed when tried again, when results
  are recorded, then it counts as a pass and stops nothing, and is reported
  separately as having needed a retry — so a test that has needed one for weeks
  becomes visible before it fails for good. Each test counts once however many
  attempts it took.
- (E) [AC12] Given a project whose screens were designed as mockups first, when the test
  phase runs, then each screen is compared back to its mockup and every
  divergence is named — and a screen that matched before and diverges now is
  reported as a regression, distinct from one never checked. Each screen is compared at the viewport it was designed for (a phone screen at phone width), and in an autonomous run plain CSS deviations are fixed by the test phase itself while a remaining mismatch still stops for the person.
- (E) [AC13] Given a project with several pages, when the test phase runs, then a
  pattern used one way on most pages and differently on a few is reported as an
  outlier, grouped by what caused it.
- (E) [AC14] Given a project that declared performance budgets, when the test phase
  runs, then loading speed and delivered size are measured against those budgets
  and the result says which budget was exceeded and by how much — the project
  choosing whether exceeding one warns or stops the run, and an overrun that only
  warns is still recorded as a follow-up that outlives the run.
- (E) [AC15] Given a change that declared pairs of code writing and reading the same
  stored format, when the coverage report runs, then each declared pair is
  reported as apparently covered by a test, apparently not covered, or
  undetermined — offered as an indication, never as proof that a value survives
  the round trip.
- (E) [AC16] Given a change that wrote or read stored formats but declared no such pair,
  when the coverage report runs, then that change is flagged as a missed
  declaration.
- (E) [AC17] Given the phase completes, when the audit-evidence phase runs, then the
  per-level results, the browser test report and the coverage report are
  available to it as recorded evidence.
- (E) [AC18] Given a test run that passed, when its result is read as assurance, then it
  covers no check for vulnerabilities, leaked secrets or unsafe dependencies —
  those belong to a separate phase this one never starts, so a green test run is
  never mistaken for a security clearance.

### FR-01.07 — Security scanning and remediation

- (E) [AC01] Given a project to scan, when the scan runs, then it looks for the kinds
  of weakness that actually put a project at risk: code written so that an
  attacker can slip their own commands or queries into it, dependencies carrying
  publicly known vulnerabilities, access credentials committed by accident, and
  attempts to hijack the assistant's own instructions through the files that
  configure it.
- (E) [AC02] Given a project to scan, when findings are reported, then they arrive in
  one shape whichever check produced them — the same shape for a flaw in the
  code, a known-vulnerable dependency, a secret committed by accident, and an
  attempt to hijack the assistant's own instructions hidden in the files that
  configure it — so they can be read, counted and acted on together.
- (E) [AC03] Given one of those checks fails to run or cannot be reached, when results
  are reported, then that check is reported as having failed and the run does
  not report success — a check that did not run is never counted as a clean
  result.
- (E) [AC04] Given a machine that has only some of the checks available, when results
  are reported, then the report names the kinds of weakness that were not
  looked for at all, and says they are unexamined rather than clean — so a
  scan run with one check available never reads as a clean result for every
  kind. A report that cannot say what it examined states that too, rather than
  implying everything was.
- (E) [AC05] Given two scans of the same project are compared, when the later one no
  longer shows a finding, then it counts as fixed only for the kinds of
  weakness both scans actually examined; for a kind the later scan did not
  examine, the comparison says the two cannot be compared there instead of
  reporting the finding as gone.
- (E) [AC06] Given the project keeps its own record of consciously accepted findings,
  when a check runs on the developer's machine, then it reaches the same verdict
  as that check running on the code host — the local run extends that record
  rather than substituting one of its own. Where honouring it would leave a check
  looking for almost nothing, the result is reported as untrustworthy rather than
  clean.
- (E) [AC07] Given no scanner is available at all, when the phase starts, then it stops
  with setup instructions rather than reporting that nothing was found.
- (E) [AC08] Given a finding that exposes a leaked secret, when the report is written,
  then the secret's value is masked, and the option to keep raw values is
  refused outright when running unattended in automation.
- (E) [AC09] Given a leaked credential is found, when the finding is reported, then it
  says the credential must be treated as compromised and replaced — removing it
  from the code is not the fix, because what has been published stays published.
- (E) [AC10] Given the run states an overall verdict, when it is read, then the verdict
  names the severity it acted on and how many findings remain below it — never a
  bare "passed", which reads as "nothing found" when it means "nothing of the
  most severe kind".
- (E) [AC11] Given findings are handed to a person to work through, when they are
  presented, then how many there are at each severity is stated and the choice of
  how far to go is put to that person — the tool never silently decides that the
  less severe ones do not matter.
- (E) [AC12] Given the detailed findings of a scan, when they are written down, then
  they stay in a place that does not travel with the code — a description of how
  this project can be attacked never becomes part of what the project publishes.
- (E) [AC13] Given a finding the tool fixed by itself, when it is reported as fixed,
  then the project's tests passed after the fix — "fixed" never means merely
  "edited".
- (E) [AC14] Given a finding that needs human judgement, when the scan is complete,
  then the report carries the person's decision — fix, decline or defer — and
  the reason they gave.
- (E) [AC15] Given the scan is complete, when the audit-evidence phase runs, then what
  the scan found is available to it as recorded evidence, in the form the scan
  itself produced rather than a summary written by hand afterwards.
- (E) [AC16] Given a finding the project has consciously accepted, when later scans
  run, then the acceptance is recorded in a register kept with the project
  itself, so it stays visible and reviewable rather than the finding quietly
  disappearing from the results.
- (E) [AC17] Given the scan runs on the code host, when it finishes, then its findings
  are published to the host's own security surface in the format that surface
  expects, so they appear where a reader already looks for alerts rather than
  only inside one run's log.
- (E) [AC18] Given a project the framework manages, when findings are found, then it
  drives the fixes through to completion; given any other repository, then it
  reports what it found and offers to hand the findings over to be worked
  through, rather than changing code it was not asked to change.
- (E) [AC19] Given a project's package-source settings, hook and tool configuration, and
  documentation files, when the scan runs, then it also reports, as a warning that
  never stops a release, a package source redirected away from its default
  registry, a hook or setting that sends data to another machine or runs a command
  by itself, text padded with blanks to hide content, wording that tells the
  assistant to drop its safety rules, a tool grant that covers everything, and a
  program disguised as a document.
- (E) [AC20] Given the check that decides whether a change may merge, when the scan for
  hidden instructions crashed or left no usable result (missing, empty or
  unreadable), then the check fails instead of counting zero findings; and when
  that scan was switched off on purpose, then the check only warns.

### FR-01.08 — Deployment and rollback

- (E) [AC01] Given a project and a hosting target configured for it, when a release is
  asked for, then the project is put onto that target and made to run there —
  and which target that is belongs to the project: more than one kind can be
  configured, and the phase is not tied to a single hosting company.
- (E) [AC02] Given tests that have not passed, when a release to a hosting target is
  attempted, then it is refused until a person explicitly confirms going ahead
  anyway — it never proceeds quietly on failing tests.
- (E) [AC03] Given the operation has completed, when it is checked, then the running
  application is contacted to prove it is actually alive, and a failure to
  answer is treated as a failed release rather than a finished one.
- (E) [AC04] Given an application that takes a while to start, when it is checked, then
  it is asked repeatedly until it answers or until a deadline passes, and how
  long to keep asking is the hosting target's own setting rather than a fixed
  wait — so a slow start is not mistaken for a failed release. Asking once and
  giving up is not enough. When no deadline is configured, it is asked once.
- (E) [AC05] Given a release that has failed and a deadline was configured for how
  long to keep checking, when that failure is established, then the previously
  working version is put back without a person having to intervene — the way
  back is part of releasing, not a separate procedure somebody has to know
  about. Given no deadline was configured, the single check AC04 allows is not
  by itself treated as enough evidence for this automatic action: the failure
  is still reported, but the previous version is put back only when a person
  or a separate, deliberate step asks for it.
- (E) [AC06] Given a return to a named previous version, when it runs, then that
  version is what is sent to the hosting target, and success is reported only
  when the target has been asked to run it and did not object — never for a
  version the request never carried. Where the target can be asked which
  version it is now on, the answer is reported: a version it confirms, a
  version it cannot confirm (said in those words), or a disagreement, which is
  a failure.
- (E) [AC07] Given stored data has already moved past the version being returned to,
  when the return is requested, then it is refused and says so — naming what
  has moved on and what this target does about data — rather than putting the
  older code in front of a shape it does not know. Proceeding regardless is a
  deliberate, separately expressed decision. Being unable to tell whether the
  data has moved on is refused the same way.
- (E) [AC08] Given a change to stored data applied along the way, when its own checks
  report a mismatch afterwards, then the same return-to-previous-state path is
  offered, and choosing to continue regardless requires a written record naming
  the failing check and the reason it was overridden.
- (E) [AC09] Given any hosting target the product presents as supported, when it is
  offered, then the way back to the previous working state is written down for
  that target — which mechanism it uses, and what it does about stored data that
  has already moved on — in a form checked against a common shape, so the
  question is answered before the target is offered rather than during an
  incident.
- (E) [AC10] Given the running application is stopped as part of getting back to a
  working state, when that is done, then what remains for a person to finish is
  stated plainly — stopping what is broken is reported as stopping it, never as
  a completed restore.
- (E) [AC11] Given a release that has to be undone, when the return to the previous
  state happens — whether triggered automatically or asked for by a person —
  then it announces itself and is recorded with its cause; it never happens
  silently.
- (E) [AC12] Given a return to the previous state is requested by a person, when it
  runs, then it requires explicit confirmation and afterwards proves the
  restored application is alive.
- (E) [AC13] Given the way back to the previous state is attempted, when it does not
  succeed, then that is reported as a failure of the way back itself — never
  swallowed, and never reported as if the previous state had been restored.
- (E) [AC14] Given the way back has failed after it began changing the hosting target,
  when it reports, then it states plainly that neither the new nor the previous
  version is confirmed running, what was last attempted and what that found, and
  what had already been changed — and it stops there rather than carrying on
  unattended. This is told apart from a refusal made before the target was
  contacted, which changes nothing and says so.
- (E) [AC15] Given a return to a previous version, when it completes, then what came
  back is the running code — stored data that has already moved forward stays
  where it is, and how that is handled is answered by the target's own written
  record, so nobody assumes the data went back too.

### FR-01.09 — Release notes and changelog

- (E) [AC01] Given the work recorded since the last release, when the phase finishes,
  then three things exist: a release note a person can read without knowing the
  commit history, a version marking that release, and an open request to deliver
  it — the release is prepared, not merely described.
- (E) [AC02] Given the work recorded since the last release, when release notes are
  produced, then each entry is grouped by the kind of change it was, in a form a
  human reads rather than a raw list of commits.
- (E) [AC03] Given no work has been recorded since the last release, when a release is
  attempted, then it says so and stops rather than producing an empty release.
- (E) [AC04] Given the kinds of change since the last release, when the next version
  number is proposed, then a change that breaks compatibility raises the first
  number, a new capability the second, and anything else the third — except
  before the first stable release, where a break raises the second number
  instead, because nothing has been promised as stable yet. A project with no
  release at all starts at its first pre-stable version.
- (E) [AC05] Given several changes were developed in parallel, when their decision
  records are published at release, then their sequential numbers are assigned at
  that one point, so two parallel changes can never claim the same number.
- (E) [AC06] Given release notes are added to the existing history, when the file is
  written, then the new release-note section goes above the most recent released one and
  the document's title and older entries are left intact.
- (E) [AC07] Given a version already present in the history — an earlier attempt
  having stopped partway — when its release note is written again, whether
  assembled at release time from the entries recorded since the last release or
  written directly, then that version's section is replaced rather than added a
  second time, so one version appears exactly once; and where more than one
  section already claims that version, writing stops and says why rather than
  overwriting what it could not interpret.
- (E) [AC08] Given a release note assembled from the entries recorded since the last
  release, when the section already on record is not what those entries now say
  — an earlier attempt having consumed some of them before stopping, or the
  section having been edited by hand — or carries a marking that rewriting it
  would erase, such as a notice that the release was withdrawn, then writing
  stops and says which of these it found, leaving both the history and every
  pending entry untouched. Replacing regardless would delete released history,
  which is worse than the duplicate section it would avoid.
- (E) [AC09] Given entries written the older way, straight into the pending release-note section,
  when a release is assembled, then each one is named back to the operator
  rather than being folded in silently.
- (E) [AC10] Given a release is about to be written, when the operator asks to see it
  first, then the full result can be previewed without anything on disk being
  changed.
- (E) [AC11] Given the release note is written and the request to deliver it is open,
  when someone asks whether the release is out, then it is not — preparing a
  release publishes nothing by itself; that happens only once the request is
  merged and the release is put onto its target.
- (E) [AC12] Given a project has declared which published package manifests carry
  its version (e.g. a package.json a registry would receive), when a release
  is prepared, then the version is written into every declared manifest as
  part of the same release commit, and the commit is checked afterward to
  confirm the write actually landed in it — not merely on disk — before the
  version is marked with its tag. A manifest still found at its previous
  version stops the release rather than letting the tag claim a version the
  manifest does not carry. A project that has declared none is unaffected.
- (E) [AC13] Given a declared manifest that carries its version in more than one
  place — once at the top level and again inside a list of named entries,
  such as a catalog of the products it publishes — when a release is
  prepared, then every one of those version occurrences is written together
  in the same pass, so no entry in the catalog is left naming an older
  version than the file it lives in.
- (E) [AC14] Given the version marking already exists, when the release is
  delivered, then a release page is also created on the code host for that
  version, carrying a short, readable summary of what changed and a link
  back to the full release note — so a reader who finds only the version
  marking is not left with a one-line label standing in for the whole
  release. The summary is produced by condensing the full release note for
  readability, but is checked against a fixed, expected shape before
  publishing — never published unchecked — and the version marking and the
  link back to the full record are always constructed directly from the
  recorded facts of the release, never left to the condensing step.
- (E) [AC15] Given creating the release page fails for any reason, when the rest of
  the release has already completed, then the release itself is not undone
  or held back — only the release page is missing, and that is reported
  rather than silently dropped. Given a version was released before this
  capability existed, when later releases are processed, then that earlier
  version's release page is not created retroactively — only releases going
  forward get one.
- (E) [AC16] Given a release that merges its own request without a person, when the
  request is merged, then the code host's own merge settings decide how (a merge
  commit when the code host allows one) and the merge goes through only while the
  request still holds exactly the checked release; and when the main line gained
  other work after the release was prepared and the chosen way of merging would
  fold that work into the release, then nothing is merged and the operator is told
  to start the release again.

