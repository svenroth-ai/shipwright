# Architecture Brief: which server a repository grader asks about a repository

## The problem
A read-only repository grader can, on request, add CI and code-scanning data from GitHub. For
a repository hosted on a company GitHub server or another host, it looked the same owner/name
up on the public github.com, which discloses the name there and can add a stranger's data to
the grade.

## What would newly, permanently exist
Nothing. This changes machinery that already exists: how the remote address is read and which
host the one `gh` runner talks to.

## Options on the table
- **A:** enrich only a repository whose remote address is on github.com.
- **B:** pass the remote's own host to every `gh` call, so each server is asked about its own repositories.
- **C:** do nothing and document that the network flag always means github.com.

## Constraints that are not negotiable
Nothing about a non-public repository may leave the machine without two separate consents,
apart from one question whether it is public.
