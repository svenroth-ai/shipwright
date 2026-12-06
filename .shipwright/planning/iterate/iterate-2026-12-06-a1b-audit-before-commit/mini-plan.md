# Mini-plan: A1b audit before the commit

1. `candidate` scope: lifecycle tool flag + `lib/candidate_scope.py` dirty-tree rule; coverage_for accepts it; may_mirror stays false.
2. Group E candidate mode: baseline = staged index (`audit_candidate.py`), switched by `config["candidate"]`; no edit of `audit_staleness.py` or `audit_detector.py` (both over their cap).
3. `release_audit_candidate.run` called from `refresh_compliance_docs.py --stage --release`: audit -> record (committed slot) -> second `produce` -> stage; memo `release_candidate.json` keeps the pre-commit ids.
4. Post-commit `release_audit_flow._record` reads the memo once (release + parent proof), compares ids, writes the cards the pre-commit step could not.
5. `release_sync` passes `--release-path` from `commit_pathspec`.
6. Record gets optional `previous_unverified`; banner says so.
7. Golden traces follow (FC-1 entries), docs, spec FR-01.10 AC07, ADR drop, tests (unit, e2e on a real scratch release).

Why in `--stage` and not as a second call from sync: the frozen replay driver runs `--stage --release` from the pinned prose; both drivers then reach the same trace without touching a harness file.
