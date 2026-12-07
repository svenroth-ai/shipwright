# Architecture brief

## Problem
The architecture document every agent loads before it works is mostly a list of about 375 dated change lines.
Agents should read what holds now; history is in git and the decision log.

## What would be permanent
A rewritten document with a `## Rules` section, a committed ledger saying what happened to each removed line,
and two maintainer scripts (not shipped) with tests that can be reused for two further lists.

## Options
A. Do nothing; the list is already closed for new entries.
B. Cut the list by hand, no tooling, git history as the only trace.
C. Move the list unchanged into an archive file next to the document.
D. Code decides what it can per line, a model judges the rest, code proves one disposition per line, the
   structure sections are rewritten once.
