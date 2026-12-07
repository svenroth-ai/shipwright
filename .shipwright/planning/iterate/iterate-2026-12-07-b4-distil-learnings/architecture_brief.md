# Architecture brief: close out the dated lists of the agent documents

## Problem
Two documents every agent reads before it works grew by one dated line per change until one read no longer returned them. Notes about a change now wait in a separate inbox folder; the lists in the documents are closed. This repository still holds the last list, and two finishing checks still judge the content of the lists in every project that uses the product.

## Constraint
The checks ship to customer projects. A customer project may still hold all three lists and nobody there will rewrite them.

## Proposed change
1. Judge the last list once (keep as a rule, or delete), then delete the list and the one-time tooling.
2. The length and form checks read only the notes waiting in the inbox. They no longer read what a document holds. A third rule stays: a change that adds a dated line to one of the closed lists is refused.
3. In this repository only, a size ceiling of 80,000 bytes per always-read document becomes blocking, and a test in the repository's own suite runs it.
4. The generator of the architecture-rules block places a missing block before a fixed heading.

## What would not change
The inbox, the release routing, the documented-impact checks, the growth cap of the project instructions file, the merge driver of managed projects.
