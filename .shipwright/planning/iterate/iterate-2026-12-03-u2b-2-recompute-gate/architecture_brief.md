# Architecture Brief: confirmation recorder binds the question prose

## The decision
A human confirms product-intent elements in a dialog. A harness hook records the answer. Today the hook checks that the element lines shown equal the file, but not the prose around them, the header, the multi-select flag or the options, so a question can invert the meaning of a tick and still be recorded as an accept.

## Options
1. Do nothing: keep checking only the verbatim element lines.
2. Rebuild the expected question inside the hook from the file, the German sidecar and the Stand line with the same builders the agent uses, require exact equality, and store a hash of the question.
3. Keep a signed token: the builder tool signs the question it printed, the hook checks the signature.
4. Store the full question text in each record and let the finishing check compare it with a rebuild later.
5. Remove free-form questions: the hook itself generates the dialog.

## What it adds
One pure module (no new file format, no new store), one new record field, a writer version bump so older records read as unverified, plus three small hardening changes next to it (lock takeover race, named refusals of a bad run pointer).
