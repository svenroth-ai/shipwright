# Architecture Brief: requirement entry for installation and setup check

## The problem
The product's install, setup check and stay-up-to-date behaviour (shell scripts and a drift checker) has working tests but no requirement in the catalog, so the capability "Shipwright installs into Claude Code with one command and checks itself" cannot be traced to any requirement.

## What would newly, permanently exist
Nothing executable. A requirement row with its acceptance criteria in the existing catalog, and test tags on existing tests. The catalog's own gates and the existing tests keep it correct.
