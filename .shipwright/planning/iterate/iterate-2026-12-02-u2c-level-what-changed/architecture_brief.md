# Architecture Brief - U2c

Problem: after a change, a person who owns only the human-level product text (intent, non-goals, capabilities, key scenarios) needs (a) the system to decide by code which level a change touched, (b) a short plain summary of what changed for them, (c) a guarantee that a confirmed human element cannot be silently reworded or removed.

Options:
1. Do nothing: keep the F11 rule as is (a still-confirmed element must have a matching record) and let the agent write the summary in free text.
2. Add a small classifier module, a block builder module and one CLI beside the question builder; extend the existing F11 check with a base-vs-head comparison of confirmed elements.
3. Put the rule into the PostToolUse recorder (the hook) instead of F11.

Permanent additions of option 2: two library modules, one CLI, one F11 function, one reference page for the runner. No new hook, no new always-on suite.
