# Architecture brief

## Problem
An assistant runs shell commands through two tools (a Unix-style shell and PowerShell). Hooks that
stop destructive commands and hold back commits or deploys are registered for the first only. The
second is used heavily on Windows. The existing command readers understand Unix-style quoting; with
PowerShell quoting (backtick escapes and line continuation, literal backslashes, script blocks,
here-strings) some destructive commands are not recognised. PowerShell also has its own recursive
delete command.

## Options
A. Register the hooks for both tools and change nothing else.
B. Register for both tools and rewrite a PowerShell command into the Unix-style form before the
   existing readers see it (one shared module, about 100 lines), plus a rule for the PowerShell
   recursive delete of a drive root or home folder.
C. Register for both tools and write a second set of guards that read PowerShell directly.
D. Register for both tools and parse PowerShell commands with PowerShell's own parser.

## Proposed
B.

## Permanent additions
One shared translation module, one PowerShell delete rule in the build plugin.
An unregistered duplicate guard script is removed.
