"""Group E for the ``candidate`` lifecycle scope: the release audit before the release commit (agent-docs A1b).

Group E compares each compliance document with the snapshot COMMIT. Before the release commit there is no such commit for
this release: the previous release's snapshot is the wrong baseline (every regenerated document would read stale). The
candidate baseline is the **index**: what the evidence producer verified and staged. The producer has just written the working
tree it staged, so this comparison is expected to pass before the commit: it only catches a document changed between the
staging and the audit. The real staleness check is Group E after the commit, which compares the committed documents with the
working tree. ``git commit -- <paths>`` commits the working-tree bytes, so a document that differs from the index is one
somebody changed after the producer checked it.

Group E never re-renders anything here (``fix`` is off in every release audit), so the audit does not change the
bytes it judges, and a banner line written after the audit is covered by the producer's own fixpoint, not by this group.
"""

from __future__ import annotations

from pathlib import Path

from scripts.audit import audit_staleness

#: ``git show <ref>:<path>`` with an empty ref names the index entry (``git show :path``).
INDEX_REF = ""


def check_staleness_against_index(project_root: Path) -> audit_staleness.StalenessReport:
    """Group E's report with the staged index as the baseline. A document the index lacks is benign (as a missing snapshot is)."""
    report = audit_staleness.StalenessReport(snapshot_sha="(index)")   # a label for the finding text, never given to git
    report.docs = [audit_staleness.compare_doc(project_root, doc, INDEX_REF) for doc in audit_staleness.DOC_REGISTRY]
    return report
