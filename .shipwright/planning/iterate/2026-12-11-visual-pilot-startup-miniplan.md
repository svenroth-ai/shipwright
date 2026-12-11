# Restore the advisory visual review trigger

GitHub run 48788686129 has zero jobs. Its startup annotation says the public-repository default disallows `pull_request_target`. PR #1319 introduced that trigger; the verifier never ran. Retrying unchanged would hit the same event policy.

Keep the pilot advisory and restore the existing FR-01.11 visual evidence behaviour. Use completion of the existing read-only `PR Review Prepare` workflow as a signal only, like `PR Review Run`. The status job uses default-branch code, never uses the upstream artifact or verdict, derives the unique open PR targeting main from the API, verifies the fetched head, and snapshots the current main commit from Git before reading evidence. Keep the existing status name and evidence format. Do not change repository event policy or branch protection; enabling `pull_request_target` for the repository would be broader than needed.

Verification: run the real YAML shell against local stubs for an exact head, stale head, ambiguous match, failed lookup, evidence refusal and verifier failure. After merge, verify the live pilot on a nonvisual PR and a visual PR without evidence before considering any protection change.
