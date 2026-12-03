# Architecture Brief: u2b-draft-shipwright-intent

## The problem
Shipwright has no declared product intent yet, so nothing above its requirements is human-owned. The first draft (purpose, non-goals, seven capabilities, key scenarios) has to exist, with every requirement mapped to one capability. Separately, a person's confirmation answer given in the orchestrating session is recorded in that session's working copy, not in the working copy where the change is built, so the finishing checks cannot find it.

## What would newly, permanently exist
One new small module that resolves which working copy a confirmation belongs to (read from the existing per-session run pointer, falling back to today's behaviour). The intent file and the filled capability column are content, not machinery.
