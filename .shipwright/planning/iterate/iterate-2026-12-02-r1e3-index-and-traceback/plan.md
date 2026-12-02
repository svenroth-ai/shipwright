Goal: close the four R1e-3 items: rel_at working tree, the pre-commit index read, the anti-ratchet traceback on two copies, and the literal guard
Reason: R3 moves the files; a gate that reads the wrong copy or crashes on two copies is a live failure there (BRIEF 12, 16)
Reference: campaign root-files-into-config, R1e-3 (BRIEF 16/19)
Catalog gap: FR-01.11
AC1-AC5 as in the spec. Decisions: rel_at(None) matches path(); the index read fails closed only under --require-baseline when absent; two copies exit 1 with a fix text.
