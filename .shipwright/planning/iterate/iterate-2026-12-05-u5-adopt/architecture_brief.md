# Architecture Brief: adopt derives product intent

## The problem
Onboarding an existing codebase today yields requirements (FRs) but nothing above them: nobody can see what the product is for, what it deliberately is not, or which capabilities and key scenarios it offers, so the new human-owned intent layer (`intent.md`, elements marked confirmed or assumption) starts empty for every adopted repo.

## What already exists here
- adopt's optional Layer-2 `enrichment.json` (product description, features, ADRs), validated by `enrichment_schema.py`.
- the shared `intent_parser` / `format_intent` / schema for `intent.md`; audit group P (advisory) that cross-checks intent.md against a `Capability` column and a `## Scenario paths` table in the spec.
- the confirmation dialogs (question builder, hook, label registry) that turn an assumption into a confirmed element.

## What would newly, permanently exist
An optional `intent` block in `enrichment.json`; a writer that turns it into `intent.md` (assumption only, never over an existing file), a Capability column and Scenario paths table in the generated spec, and a questions file with one plain question per unconfirmed element.

## Options on the table
- **A:** extend the enrichment with an `intent` block and write all artifacts deterministically from it.
- **B:** adopt writes nothing; intent is drafted later by the project skill or by hand.
- **C:** a separate adopt step (own command) that drafts intent from the already generated spec.

## Constraints that are not negotiable
Adopt never writes `confirmed` and never touches the confirmation record directory; an existing `intent.md` may hold confirmed elements and is never rewritten.
