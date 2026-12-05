# Architecture Brief: intent report on page one of the dashboard

## The problem
The compliance dashboard is a long list of tables where an operator cannot see, on one page, whether the product's declared capabilities are proven, and the grade can read "A" while the cross-check behind it is months old or failed. A later reader (the WebUI) has no data form of the same view.

## What already exists here
- The RTM view groups requirements by capability with one status each, and scenario paths per capability.
- The grade computation and the audit-disclosure freshness data.
- A contract module exposing compliance readers to other plugins and repositories.
- Registries of derived snapshots with restorable and run-written subsets.

## What would newly, permanently exist
One generated data file `intent-report.json` next to the dashboard, a published schema, and a contract reader. It is derived from the tree on every compliance run and kept correct by tests that pin the shape and the page-one budget.

## Options on the table
- **A:** Add a page one to the dashboard computed by code, plus a JSON twin with schema and contract reader, registered as a derived snapshot.
- **B:** Page one only, no JSON.
- **C:** Do nothing.

## Constraints that are not negotiable
The contract must be additive for an external reader; the seven-file release refresh set is pinned by the operator.
