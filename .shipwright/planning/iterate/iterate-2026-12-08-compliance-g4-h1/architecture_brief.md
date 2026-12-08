# Architecture Brief: oversize files missing from the size baseline

## The problem
The compliance audit reports 13 files over the 300-line limit that the size baseline does not know, so nothing stops
them from growing further and the audit stays red.

## What would newly, permanently exist
Nothing new as a mechanism. Existing code and tests are rearranged and the existing size baseline gets rows.

## Options on the table
- **A:** split or shorten the files; record only those that cannot be changed safely as exceptions.
- **B:** record all 13 in the baseline as exceptions.
- **C:** raise the limit.

## Constraints that are not negotiable
One file is a frozen reference harness: changing it needs a prior approval that an unattended run does not have.
