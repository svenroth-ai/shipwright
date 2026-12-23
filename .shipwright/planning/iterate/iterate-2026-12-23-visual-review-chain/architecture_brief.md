# Architecture Brief: visual-review-chain

## The problem
The mandatory visual review fails in practice: a campaign runner is not allowed to start the reviewer, a refused
verdict names the wrong cause, and the browser setup leaves a file that breaks a pnpm project's type check.

## What would newly, permanently exist
One small list of fingerprints of earlier shipped versions of the browser helper, used by the setup to decide
whether an existing copy is untouched and may be updated. Whoever changes the template adds the old fingerprint.
Everything else changes existing machinery (an allow list, error messages, one prompt line, the template).
