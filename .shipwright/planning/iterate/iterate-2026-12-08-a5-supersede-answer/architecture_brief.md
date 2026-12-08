# Architecture brief: required answers when a change records its decision

## Problem
A repository keeps an append-only decision log. Agents read a generated index of the decisions in force before
they work. Marking an earlier decision as replaced is an optional flag, so nothing makes a change run think
about it, and replaced decisions pile up again after a one-time clean-up. Records of finished work (file
splits, wording fixes) also enter the index although they are not rules.

## Proposed change
The tool that records a change run's decision refuses to write unless the caller states (a) which earlier
decisions it replaces, or `none`, and (b) whether it records a decision or only finished work. Finished work
keeps its full text in the log but is not listed as in force. Records written before the change still publish
as decisions.

## Options
1. Do nothing: keep the optional flag and clean up by hand now and then.
2. Only strengthen the instruction text of the recording step.
3. Warn when the answers are missing, but still write.
4. Refuse without the answers (as proposed).
5. A release-time check or model pass that proposes replaced decisions.

## Constraints
- Applies to consumer projects that use the tool.
- Every change run must still record an entry.
- Whether an answer is correct is left to review.
- An operator has decided that both answers are required and that this reaches consumer projects.

## Question
Should this be built this way, and what is the smallest thing that would do?
