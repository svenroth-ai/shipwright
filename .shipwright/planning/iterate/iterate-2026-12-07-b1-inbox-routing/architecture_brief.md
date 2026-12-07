# Architecture brief: route waiting notes instead of copying them into the documents

## Problem
Projects keep two documents every agent reads before it works (conventions, architecture). Each change adds a short
dated note about a lesson, a convention or a structure change; each release copies all notes into those documents.
In one real repository the documents are now more than 85 percent history and exceed what one file read returns.

## Proposed change
Notes keep collecting as one small file each. A release no longer copies them into the documents. For every waiting
note it writes a suggested handling (make it a rule, make it a code check, delete it, change the project-wide
constitution) into one answer file. A person answers when they like; the next release applies only answered notes in
its own commit. Releases without a person finish normally and leave the notes waiting. A check refuses any newly added
dated line in the old note sections.

## Options
1. Do nothing: the documents keep growing.
2. Stop writing notes at all and rely on decision records.
3. Waiting notes plus answers as proposed.
4. Let a model decide each note at release time without a person.

## Constraints
- A release run without a person must never block and never lose a note.
- A project's document content is deleted or rewritten only on an answered item.
- The release instructions a model follows are frozen for this change, so the behaviour lives in code.
- A separate web viewer lists waiting notes by their current file names and must keep working unchanged.
- This ships to customer projects.

## Question
Should this be built this way?
