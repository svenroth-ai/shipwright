# Mini-plan: S3 pointer-corrections

Goal: a `(T)` criterion line whose only change is its backticked `path::name` token passes the I7 criterion-shape check when the new token names a test that exists at HEAD.

Approach
- New pure module `shared/scripts/lib/fr_test_pointer.py`: the `(T)` grammar (marker + exactly one backticked `path::name`), `pointer_criteria()` reading `(T)` lines through the existing criteria reader (marker swapped for a sentinel so `criteria_texts` keeps it), `split_token()` masking, `classify_correction()` returning ok / unresolved / None, `test_names_in()` using the same python-AST / TS decl regex extraction as the binding gate.
- `_fr_hygiene_touched._row_findings` takes an optional `test_exists` and partitions the malformed new criteria: ok = skipped; unresolved = its own finding; None = stays under the shape rule.
- `fr_hygiene.py` builds `test_exists` from the blob at the head commit.
- Only format is excepted. Coverage-link validation (S1a) is untouched.

Tests: real-git fixtures for the three acceptance criteria, plus existing-but-unrelated test (passes format), brand-new pointer line (not a correction), unsafe path, grammar.
Docs: hooks-and-pipeline.md fr-hygiene section; conventions drop.
