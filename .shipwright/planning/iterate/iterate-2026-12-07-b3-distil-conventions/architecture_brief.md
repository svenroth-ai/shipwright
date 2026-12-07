# Architecture brief

## Problem
The conventions document every agent loads before it works carries a list of about 320 dated change lines
(about 110 KB). Agents should read the rules in force; history is in git and the decision log.

## What would be permanent
A `## Rules` section of about 60 short rules in the document, a committed ledger saying what happened to each
removed line, and a repository-only merge attribute so that two parallel edits of one rule conflict instead of
being silently combined.

## Options
A. Do nothing; the list is already closed for new entries.
B. Move the list unchanged into an archive file next to the document.
C. Delete the whole list; git history is the only trace, no rules extracted.
D. Code decides what it can per line, a model judges the rest, code proves one disposition per line, surviving
   lines are merged into rules.

## Constraints
The operator has decided that a lesson becomes a rule or is deleted, and that documents agents load must fit
80,000 bytes. A second list in the same document is handled by a later unit and must stay unchanged.
