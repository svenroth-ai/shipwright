# Mini-plan

1. New `shared/scripts/lib/release_locks.py`: the two names and `strip(porcelain, root, prefix, sep)`, which removes
   only `?? <prefix><name>` entries whose file is a regular, empty, non-symlink file at the project root.
2. Apply it before judging the tree in: `release_commit.commit_and_tag` (loaded by file path, as the plugin does
   for other shared modules), `candidate_scope.refusal`, the release scope of `audit_compliance_lifecycle.py`,
   `release_close` (with the work-tree prefix).
3. `release.py sync --allow-shrink` -> `release_sync.sync(allow_shrink=...)` -> `refresh_compliance_docs.py
   --allow-shrink`; put `violations` and `allow_shrink.waived` into the sync output.
4. SKILL.md Step 5.3 and `references/compliance-evidence.md`: on `content_floor` show the named documents, ask the
   operator, rerun with the switch only after a yes; unattended: stop.
5. Tests first: helper (real git repo), each of the four checks, CLI pass-through, output fields.

Files: the above plus tests, spec, docs/hooks-and-pipeline.md and docs/guide.md where they name these.

Alternative approach - rejected because: adding the two names to the gitignore template only reaches projects that
take the template again, and a release-time write to `.git/info/exclude` changes repository settings unseen and
would hide a lock file with content.
