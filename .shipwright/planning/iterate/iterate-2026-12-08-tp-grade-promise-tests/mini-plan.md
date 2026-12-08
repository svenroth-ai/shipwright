# Mini-plan: promise tests of shipwright-grade (Tp)

## Goal

One or more tests per acceptance criterion of FR-01.18 (nine criteria), run through the golden driver
against the unchanged plugin, plus a promise list and a promise lock. No file the plugin runs changes.

## Steps

1. A set-up module builds a scratch world and runs the command once through the active driver. It is the
   only way a promise test reaches the plugin, so a later driver replaces it without touching a test.
2. Three test files hold the judgements (report and untouched repository, scoring, consent). Every
   assertion lives in those files, where the lock hashes it.
3. The launcher of the replay also records any program that is not git, and refuses and records sockets,
   so "nothing leaves the machine" is judged from every outgoing attempt and not from a setting.
4. A promise list (one entry per criterion, anchored to the criterion text by hash; the consent criterion
   marked as resting on the recorded calls only) and a check over the list, the interface rule and the lock.
5. The lock is written by the existing lock writer in its promise-only mode. The trace freeze itself is not
   written in this unit.

## Known defects of the plugin

Recorded findings say where a promise is not fully kept today. No test asserts behaviour a finding calls
wrong, so each later fix stays possible; each test and list entry says which part stays unproven.

## Risks

- Run time: each test builds its own repositories and starts the command as a process.
- Tests that rest on report wording will need the lock re-written when a fix changes that wording.
