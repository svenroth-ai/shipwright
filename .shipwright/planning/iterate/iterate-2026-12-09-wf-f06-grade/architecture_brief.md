# Architecture Brief: the same commit can get different repository grades

## The problem
A repository grading tool promises that the same state of a repository gets the same grade. When it is given a
web address it also reads CI results, pull requests and security alerts from the code host, so the grade can
differ between days and machines, and a reader comparing two reports is not told why.

## What already exists here
- Each report already lists what the run sent off the machine and carries a short note on network use.
- A grade made without host data leaves the host-dependent dimensions as not determinable.

## What would newly, permanently exist
Nothing new that runs or stores anything. The question is what the existing report and promise say or score.

## Options on the table
- **A:** Keep scoring as it is; the report, the instructions and the promise state that an enriched grade rests on
  what the code host answered at that moment.
- **B:** Keep the headline grade free of host data and show host-derived results beside it.
- **C:** Switch host enrichment off by default for web addresses.
- **D:** Do nothing.

## Constraints that are not negotiable
The machine-readable report shape is read by another application and is versioned.
