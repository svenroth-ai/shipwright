# Architecture Brief: Fair F0 scheduling

## The problem

A short local verification can wait hours while broad runs hold more processor capacity than their remaining work uses. One measured quiet baseline in WSL2 on Linux storage completed all 18 groups in 217 seconds, but this does not measure scheduling under load. Reports must still prove what ran, and a cancelled run must not leave its tests competing with the next run.

## What already exists here

There is a weighted repository-local pool, an independent checkout coverage lock, a package warm-up lock, subprocess containment, and a CI partition of the shared test group.

## What would newly, permanently exist

One processor pool across repositories under the same local account and OS runtime. Test-block grants use a well-defined process lifetime and a fair queue that admits small requests without continually overtaking old ones. The local gate can use the CI file partition and produce one complete result for the group. The local runner owns these responsibilities; there is no new background service.

## Options on the table

- Use WSL for broad runs and retain the existing queue.
- Keep repository-local run-level admission, allow short requests to use gaps, and shorten the reservation at the end of each run.
- Give test blocks fair processor grants across related local runners; adopt the CI partition after verifying unchanged verdict and evidence.
