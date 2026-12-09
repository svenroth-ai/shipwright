# Architecture Brief: make the grade safety text and the code agree

## The problem
The safety text of the grade skill says every git call has the hardened flags and an output cap and that repo-derived strings are stripped in every output; for one git log of a reused reader and for the JSON output that is not so.

## What would newly, permanently exist
Nothing structural. One optional parameter on an existing reader function (default behaviour unchanged), and one string-cleaning step on the JSON output.

## Options on the table
- **A:** Change the code so the statements hold (hand the reader the hardened runner; strip strings in JSON) and keep the strong text.
- **B:** Narrow the three sentences to what the code does and change no code.
- **C:** Do nothing.

## Constraints that are not negotiable
Compliance behaviour for every other caller of the reader must not change. The JSON shape the Command Center reads must not change.
