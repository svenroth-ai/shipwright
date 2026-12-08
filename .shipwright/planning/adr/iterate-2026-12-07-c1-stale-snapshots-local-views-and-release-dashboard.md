# Local views stay untracked, the release writes the dashboard

Run: iterate-2026-12-07-c1-stale-snapshots (campaign agent-docs, unit C1, decision 6c-6).

## Decision

- `session_handoff.md` and `triage_inbox.md` are gitignored. A project that still tracks them gets the
  removal staged at its next iterate setup (`lib/local_views.py`); files stay on disk, nothing is committed
  on its own.
- Where git neither tracks nor sees a view, the Stop hooks rebuild it at its usual path, only over an absent
  file or their own unedited output.
- `build_dashboard.md` stays tracked (pipeline phases still commit it; iterates do not). The release evidence step writes it before the release commit with
  `Release: vX.Y.Z (changelog)` in the header and at most 20 history rows. This narrows decision F10 of the
  changelog conversion for this one file.
- A dashboard producer failure warns and keeps the committed file; it never stops a release.

## Architecture Review

Internal reviewer: approve. External reviewers (GPT, GLM): revise.

| Finding | Disposition |
|---|---|
| Fold the removal into the existing ignore self-heal | rejected: the self-heal commits, the removal must not, and it has to run after the outbox sweep |
| Drop the spare copy | rejected: it protects the main checkout, where the later pull removes the file |
| Prefer a warning plus a command the operator runs | rejected: the brief pins "stage and tell the operator" |
| Permanent exemption in the finishing check has a cost | accepted: the exemption needs a removal plus an ignore rule held by the commit; refusal cases are tested |
| Producer failure must not block a release | accepted |

## Internal Plan Review

Accepted: bytes held and removal restaged around the merge; `--no-index` ignore checks; the first pull can
refuse on a locally edited view (the warning names the fix); spare copies never overwritten. Rejected: making
a release tolerate a staged removal, because the removal is only staged in iterate worktrees.

## External Code Review

| Finding | Disposition |
|---|---|
| A failure before the cleanup block could lose the held bytes | fixed: the hold is the first statement inside the block; failure-injection tests |
| The ignore check read working-tree rules | fixed: the ignore file must be the same in the commit and the tree |
| Dashboard not in the release commit pathspec | rejected: the commit pathspec is built from the evidence pathspec; the golden traces show the file in the commit |
| A dashboard failure should fail the release | rejected: see architecture review |
| The brief also says the removal "commits at once" | rejected: the same brief says a commit in a consumer repository is ask-first and the default is stage and tell |
| Removals, traces missing from the diff | rejected: those paths were left out of the review payload |
| Changelog-phase update skip, release header without run id, staged-changes guard, CI skip | rejected: intended; an iterate rewrites its local dashboard with its own run id |

## Limits

- Committed compliance documents keep the old inbox link until the next release regenerates them.
- Pulling the merged removal deletes the two files in other checkouts until a producer rewrites them.
- Accepted: a process killed between holding and restaging the removal leaves the view tracked (its bytes are in
  `.shipwright/runtime/untracked-views/`); the next iterate setup stages the removal again.
- WebUI end-to-end cases A16/A16b: 5 of 5 pass on shipwright-webui `origin/main` 3a279fac2, run natively on
  Windows (WSL there lacks a browser library). The specs seed stub content; the WebUI lists the dashboard and
  never parses it (`server/src/core/shipslog-docs-reader.ts:43`).
- The release criterion is filed under FR-01.11: a new FR-01.09 criterion needs a new locked promise test.
