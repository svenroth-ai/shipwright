# Architecture brief: A1b

**Change.** The release audit must run before the release commit so the commit carries its own audit record, and the post-commit audit only compares.

**Options (reasons withheld).**
1. Keep the audit after the commit, patch the record into a follow-up commit.
2. Run a new `candidate` lifecycle scope on the working tree before the commit, write the record, regenerate the documents once more, and compare after the commit.
3. Do nothing: documents stay one release behind (A1a's state).
4. Run the audit before the commit but do not regenerate; accept the banner naming the previous release.

**Constraints.** No audit outcome may stop a tag (operator decision 2). Group E compares with a snapshot commit that does not exist yet for this release. Compliance documents are produced by one producer (`refresh_compliance_docs.py`). Frozen changelog traces change only with an approved FC row.
