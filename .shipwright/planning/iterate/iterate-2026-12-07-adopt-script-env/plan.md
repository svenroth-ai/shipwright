Goal: Run adopt's scripts in the plugin environment and make failed compliance seeding exit non-zero.
Reason: In a target repo, 'uv run <script>' without --project uses the target's environment, so yaml and jsonschema are missing; the seeder returns 0 regardless.
Reference: operator report from /shipwright-adopt (plugin cache 0.2.1)
AC item: {"confirmed": false, "decided_by": "code", "kind": "restore", "restores_ac": "FR-01.13.AC01"}
AC item: {"ac": "FR-01.13.AC10", "confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-adopt/scripts/tools/seed_adopt_compliance.py"], "kind": "add", "new_text": "Given onboarding cannot produce all of the audit evidence, when that step ends, then it reports failure and names what could not be produced, so an incomplete evidence set is never taken for a complete one.", "owner_fr": "FR-01.13"}
AC decisions: [{"ac": "FR-01.13.AC01", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}, {"ac": "FR-01.13.AC10", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
