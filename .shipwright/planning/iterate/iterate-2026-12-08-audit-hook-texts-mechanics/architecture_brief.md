# Architecture brief

A Claude Code plugin monorepo ships hooks and agent prompts. An audit with measured data found parts that
no longer pay for themselves. Proposed: (1) remove a keyword router's suggestions for phase commands, keep its
change-workflow hint; (2) remove a build pause triggered by a tool-call counter that is never reset per
session; (3) drop a mandatory self-review for medium and large changes, where independent reviewers run anyway,
and keep it for trivial and small ones where it is the only review; (4) turn a session-start "address this
first" quality banner into information; (5) pin the reviewers' reasoning effort to medium so it does not depend
on local settings; (6) correct two hook texts that contradict behaviour.

Question: should this be built as described, and is anything lost that should not be?
