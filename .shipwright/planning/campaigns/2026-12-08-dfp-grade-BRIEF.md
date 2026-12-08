# Campaign brief: dfp-grade (determinism conversion of shipwright-grade)

Scope of this brief: a record of the operator's permission to change the grade golden files during the fix wave. The campaign itself is described by its generated sub-iterates and findings.

## Operator decision, 8 December 2026

The question put to the operator (German, as asked):

> Darf ich beim Grader die Dateien unter `plugins/shipwright-grade/tests/golden/` (aufgezeichnete Vergleichsläufe, Prüfregeln und Versprechensliste) dort anpassen, wo eine der 18 Korrekturen das Verhalten bewusst ändert, und diese Erlaubnis in einer Kampagnen-Beschreibung auf main festhalten?

Asked together with it: whether a company GitHub server's repository getting no GitHub data at all (finding F-02) is accepted. The operator's answer to the two questions, verbatim: "ja ja".

## Limits

- Only deliberate behaviour changes that fix one of the findings F-01 to F-18 of this campaign.
- Only files under `plugins/shipwright-grade/tests/golden/`.
- Not covered: the guard itself (`golden_trace.py`, `golden_lock.py`, every lock file, `approved_deltas.json`, `panel_authorization.json`, the freeze test and what decides whether it runs). See `docs/frozen-file-approval.md`, kind 4.
- Ends with the campaign. Once the grade golden lock is written, `docs/frozen-file-approval.md` applies and this record authorizes nothing.

## No frozen-changes table

`check_frozen_authority` has nothing to resolve for these files yet: shipwright-grade has no `golden.lock.json`. This brief therefore carries no `FC-nn` rows and creates no machine-readable authority.
