# Architecture Brief: stale-plugin-mirrors

## The problem
After an automatic plugin update, installed users keep running a mix of old and new code: cross-plugin references and
the shared scripts can stay on the previous release. Checks then crash, and fixes shipped in a release can silently
not arrive.

## What already exists here
- A session-start repair hook that copies missing files into the plugin cache.
- A developer sync script that re-points links and copies files (developers only).
- A developer drift checker that compares file contents.

## What would newly, permanently exist
A small release stamp beside `shared/`, written by the repair hook, and release-aware rules in that hook: when it
re-points a link or overlays a tree. The hook's own tests keep it correct.

## Options on the table
- **A:** Refresh by release version (plugin manifest version, stamp for `shared/`).
- **B:** Compare file contents of all trees with their source at session start and overlay differences.
- **C:** Re-point symlinks only.
- **D:** Do nothing; document running the developer sync script after updates.

## Constraints that are not negotiable
The hook is standard-library only, must never block a session, and cannot import from `shared/`.
