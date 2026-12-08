# Architecture Brief: offline test seams for a repository grading tool

## The problem

A command-line tool grades untrusted git repositories. Its end-to-end scenarios
cannot run offline or repeatably, because it calls the GitHub CLI and clones
over the network.

## What would newly, permanently exist

Nothing standing: two optional, unset-by-default injection points for the two
runners the tool already uses (GitHub CLI calls, and the single clone command).

## Options on the table

- **A:** keyword parameters on the tool's entry function, set by a test launcher.
- **B:** environment variables naming a replacement command prefix.
- **C:** no product change; tests replace module attributes at run time.

## Constraints that are not negotiable

The tool's behaviour must not change when nothing is set. A graded repository or
an ordinary user environment must not be able to redirect or fake an outward
call.
