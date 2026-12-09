# Architecture Brief: pointer corrections pass the criterion-shape check

## The problem
A criterion line that points at a test (marker `(T)` plus one backticked `path::name`) has no Given/When/Then shape. When the test moves, correcting the pointer is blocked by the criterion-shape gate because any changed text counts as a new criterion.

## What would newly, permanently exist
Nothing standing. This changes machinery that already exists: the I7 criterion-shape check in the FR hygiene verifier, plus one small pure helper that reads the pointer grammar.

## Options on the table
- **A:** In the shape check, accept a `(T)` line whose text equals the base line after masking the token, when the new token resolves to a test at head.
- **B:** Exempt every `(T)` line from the shape check.
- **C:** Do nothing; authors rewrite pointer lines as Given/When/Then.
