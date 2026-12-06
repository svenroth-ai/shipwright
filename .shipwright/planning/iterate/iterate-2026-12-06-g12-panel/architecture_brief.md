# Architecture Brief: a panel for tests that no rule places

## The problem

After a plugin conversion, some tests are tied to no promise and no gate: nothing says whether they still earn their place. Deleting them by rule alone is too blunt; keeping all of them keeps dead weight.

## What already exists here

- A static classification of every test (the six classes), including a class of tests placed by no rule.
- A weight inventory and an operator-approved gate document built from the first unit's outputs.
- An external review route for plans and code, and an internal reviewer cascade.

## What would newly, permanently exist

One extra unit in every new conversion campaign that puts each unplaced test to three independent reviewers, a code-side eligibility check shared with the later removal unit, a sealed per-campaign record whose hash joins the gate document's check code, a committed permission file that alone allows outside reviewers, and an append-only call ledger.

## Options on the table

- **A:** Three-voice panel with unanimity, plus the code-side eligibility check; anything short of unanimity leaves the test alone.
- **B:** The operator decides every unplaced test by hand in the gate document.
- **C:** Remove nothing automatically; list the unplaced tests only.
- **D:** One model decides.

## Constraints that are not negotiable

A removal never rests on model opinion alone. No outside call without a permission committed on the main branch. Campaigns created before the change read unchanged. Files are capped at 300 lines.
