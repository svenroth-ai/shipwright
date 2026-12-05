# Architecture Brief: split FR-01.01 into pipeline, profile selection and architecture rules

## The problem
FR-01.01 "End-to-end delivery pipeline" holds 32 criteria, but 23 of them are about technology profiles (how a profile is chosen, and the architecture rules a profile declares), not about the pipeline. The drift check routes it as a requirement that has outgrown its name, and the capability "Extend" (technology rules per stack profile) has no requirement of its own, so those criteria count as "Build new".

## What would newly, permanently exist
Nothing. This changes machinery that already exists: catalog data, cut with the existing fr_split.py tool (two new requirement rows and sections, criteria moved unchanged, test tags re-pointed).
