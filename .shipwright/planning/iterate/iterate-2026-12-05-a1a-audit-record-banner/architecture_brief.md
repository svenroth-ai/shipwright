# Architecture Brief: release audit gets its own record and banner

## The problem
Every compliance document says the cross-check last ran on a date and failed, because the only writer is the on-demand audit and the audit run at release records nothing. At release a failed or unfinished audit also stops the tag today, so an audit hiccup blocks shipping.

## What already exists here
- The on-demand audit writes `last_audit` / `last_full_audit` into the tracked compliance config; the banner renders only those.
- The release audit (post-commit) writes triage items and a small summary file the release prints, nothing durable.
- The release state file is local and gitignored; a seven-file evidence set is regenerated and committed at release.

## What would newly, permanently exist
One small JSON record of the release audit (release name, base commit, findings count, verified flag) in a file of its own among the compliance documents, written only by the release path, plus a local copy next to the release state. The next release carries the local copy into the committed file. The banner reads it first.

## Options on the table
- **A:** A new file in the compliance directory, separate from the config and from the seven regenerated documents.
- **B:** A new key in the existing compliance config, shared with the on-demand audit.
- **C:** Keep only the local release state and print the audit result at release time; do nothing durable.

## Constraints that are not negotiable
A release must never be stopped by an audit result (operator decision). The seven-file evidence set stays pinned.
