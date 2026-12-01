# Architecture Brief: code-built confirmation questions and read views for intent.md

## The problem
A person must confirm the product intent (purpose, non-goals, capabilities, key scenarios) in the terminal dialog and be able to read it first on a page. If the agent writes the question text or the page, it can show one text and commit another, and the recorded confirmation proves nothing. The question must also fit the dialog's preview and group size, and a person must see what an FR-level view of a capability looks like without reading acceptance criteria.

## What already exists here
- A parser for intent.md, a schema, and a hook that records and verifies each answered intent question against the file (hash chained drop files, a fixed label registry, a digest line in the preview).
- An FR-table reader (with an optional Capability column), a scenario-paths parser and a test-traceability.json.

## What would newly, permanently exist
A pure question builder with three shapes, a canonical writer (format_intent), a deterministic page and capability-map renderer and two small command-line tools. They must be kept in step with the recorder's contract (verbatim element lines, a digest line, registry labels) and with whatever the real dialog accepts.

## Options on the table
- **A:** code builds the question payload and the page from the parsed file; options and chunking fixed by code; verified against the recorder in tests.
- **B:** the agent writes the questions from a prompt template and a lint checks them afterwards.
- **C:** one question per element, no chunking, no page.
- **D:** do nothing until the webui offers a confirm view.

## Constraints that are not negotiable
The recorder's verification (verbatim lines, digest, registry labels, a reject option) is fixed by U2a1; the real preview size limit is not measured; tests may not add process-spawning or always-on suites.
