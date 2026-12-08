# Architecture Brief: reading the hooks and pipeline reference

## The problem
The repository instructions tell every agent working on a plugin to read one reference document first.
The document has grown to several hundred kilobytes, far more than one read call returns, so the
instruction cannot be followed and readers silently get a truncated part of it.

## What already exists here
- The reference document itself, with level-2 and level-3 headings; many tests assert phrases in it.
- Generic file read and search tools available to the agent.
- Root instruction files for Claude Code and for Codex that carry the read rule.

## What would newly, permanently exist
A small standard-library script in the maintainer scripts folder that lists the headings and prints one
section. It runs only when called, writes nothing, and its tests keep it correct. The read rule in the two
instruction files points to it.

## Options on the table
- **A:** a script that lists headings and prints one section; the document stays one file.
- **B:** split the document into several files with an index.
- **C:** commit a table of contents with line ranges.
- **D:** no new code: change the rule to "search for the headings, then read the matching lines".
- **E:** do nothing.

## Constraints that are not negotiable
Operator decision for this unit: no split of the document and no committed line ranges.
