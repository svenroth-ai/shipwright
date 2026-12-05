# Architecture Brief: test-evidence merge into the RTM

## The problem
The Test Evidence report repeats the RTM's per-event timeline (about a thousand rows on a mature project) and lists subset runs as "full suite runs", so an operator reading it cannot find per-requirement test state or the real full-suite results. Several verifiers and the WebUI read the file by name.

## What already exists here
- The RTM (`traceability-matrix.md`) has one status per requirement and a folded per-requirement history.
- The traceability manifest carries per-layer coverage per requirement.
- A "latest full suite" heuristic (half of the largest run) already feeds the dashboard and the summary.

## What would newly, permanently exist
One small renderer module producing a per-requirement table inside the existing report. No new file, no new gate, no new writer.

## Options on the table
- **A:** Keep the file, replace the per-event table with a per-requirement drill-down, filter full-suite runs.
- **B:** Delete the file and move everything into the RTM.
- **C:** Do nothing.

## Constraints that are not negotiable
The file must stay present and readable: an external repository lists it by name and verifiers read its header.
