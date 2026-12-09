# Architecture brief: stating what a grading run sent off the machine

## Need
A read-only repository grader must state in its report everything it sent off the machine:
the clone of a web address and each request to the code host, answered or not.

## What would be permanent
No new store, service, dependency or report field. A small wrapper around the one existing
function that calls the code host's command line, writing into an existing list field of the
report that an external web UI already shows under "what left your machine".

## Options
A. Wrap the one request function and write into the existing list field.
B. Add a second report field for sent requests, keep the existing field for scoring sources.
C. Record at each call site.
D. Do nothing and narrow the promise to "the sources that scored".
