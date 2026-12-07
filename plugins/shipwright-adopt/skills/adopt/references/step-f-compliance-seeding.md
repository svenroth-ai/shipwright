# Step F — Compliance Seeding

Run:

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/seed_adopt_compliance.py" \
  --project-root <cwd>
```

Runs the compliance generators for each retroactive phase (`project`,
`plan`, `build`, `test`, `adopt`), then once more as a direct-lib pass.
Populates `.shipwright/compliance/sbom.md`,
`.shipwright/compliance/change-history.md`, `.shipwright/compliance/traceability-matrix.md`,
`.shipwright/compliance/test-evidence.md`, `.shipwright/compliance/dashboard.md`.

**Exit codes:** `0` all evidence produced · `1` project root is not a
directory · `3` seeding incomplete (stderr names what is missing). On a
non-zero exit STOP: do not continue to Step G or commit a partial set. Fix the
named cause and re-run; a missing module means the command ran without
`--project`.
