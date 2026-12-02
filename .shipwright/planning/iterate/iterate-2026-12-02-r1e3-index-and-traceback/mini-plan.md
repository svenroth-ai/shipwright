# Mini-plan: R1e-3
1. rel_at(None) follows path(); the CLI exits 3 on it.
2. load_staged_baseline reads the index; anti_ratchet_check uses it for --staged.
3. main() wraps _check(): LayoutError is a fix text, exit 1.
4. Literal guard test; docs; pre-commit comment.
Tests: index/deletion/both/malformed/absent/git-failure; two copies in both modes; rel_at healthy states and CLI; guard pattern.
