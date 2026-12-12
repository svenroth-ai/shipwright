# Architecture Brief: Separate project quality controls from audit evidence

## The problem

The requirement that describes audit evidence also owns commit and deploy guard promises, test location parity, profile rule consistency and the display of earlier findings at startup. Readers cannot tell which promises are about producing audit evidence and which are about controls during work.

## What would newly, permanently exist

Nothing in the running system. This changes catalogue ownership and its test links, using the existing move record.

## Options on the table

- Give these criteria a separate requirement under project quality controls.
- Fold them into existing requirements under the same capability.
- Leave the current ownership unchanged.
