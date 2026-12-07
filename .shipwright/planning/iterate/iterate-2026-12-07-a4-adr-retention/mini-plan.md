# Mini-plan: a4-adr-retention

1. Tests first: retention stubs (LF and CRLF, refusals, second run, reader fields), writers' help text.
2. Extend `scripts/repair_decision_log.py` with a `stubs` plan section; share the stub detection with the A3 test.
3. Classify: deterministic title and status pre-pass, then read candidate bodies; keep the body when unsure.
4. Commit the plan JSON (entry, class, evidence); replay it on `origin/main`'s log; regenerate both indexes.
5. One rule text in `shared/scripts/lib/adr_retention.py`, printed by `write_decision_drop.py --help` and
   `write_decision_log.py --help`; state it in iterate `references/F3.md` and replace the "always-loaded" sentence.
6. Update the writer row in `docs/hooks-and-pipeline.md`; add FR-01.11 AC116.

Stub shape: heading, status, supersession fields, date, section, run id, details link, real commit hash.

Alternatives considered: delete the entries (breaks numbering and commit references); move bodies to an archive file
(second copy of what git already keeps); a drop flag that stubs automatically at release (new mechanism, not asked).

Size limits: `write_decision_drop.py` stays under 300 lines, `write_decision_log.py` stays at its baseline of 376.
