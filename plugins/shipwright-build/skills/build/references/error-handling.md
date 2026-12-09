# Error Handling

Detail for Kern "Error Handling" section.

## Test Failures

Follow the [debugging-protocol.md](debugging-protocol.md):

1. **Root cause investigation** — read error output, identify failing component
2. **Pattern analysis** — same root cause as last attempt? If yes -> change approach
3. **Hypothesis** — state what you'll fix and why before changing code
4. **Fix and verify** — targeted fix, then re-run tests
5. If stuck after 3 attempts (or 2 with same root cause): escalate to user

## Pre-commit Hook Failures

See [pre-commit-handling.md](pre-commit-handling.md).

- Linting failures: auto-fix and re-commit
- Type errors: fix and re-commit
- Don't bypass hooks with `--no-verify`
