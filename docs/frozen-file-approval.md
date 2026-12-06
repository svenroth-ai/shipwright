# Approving a change to a frozen file

A converted plugin (today: changelog) freezes its traces, locks and test files by hash. A change to one of them needs an entry in the plugin's `approved_deltas.json`. Since iterate frozen-file-authority every NEW entry also carries `authority = {kind, ref}`, and the F11 gate `check_frozen_authority` (`shared/scripts/tools/verifiers/frozen_authority.py`, rules in `shared/scripts/lib/frozen_authority.py`) refuses one whose authority does not resolve. It reads the entries the branch adds (head against the merge-base), so a backdated date or a rewritten old entry does not hide.

## The four kinds of change, by code from the path of the frozen file

| Kind | Example | Who approves | The entry's authority |
|---|---|---|---|
| 1. Text or path only | `references/manifest-sync.md`, and no trace, promise lock or scenario of the same plugin moves with it (a prose pin is not prose: the pins are the replay's oracle, so a pin is kind 2) | nobody beyond the iterate | `iterate`, ref = this run id |
| 2. Deliberate behaviour change, harness and test code included | a trace, a scenario, `test_seeded_regressions.py` | the operator, once, before the unit | `brief_decision`, `iterate_confirmation` or `chat` (below) |
| 3. Contradicts a confirmed intent element | a capability or scenario of `intent.md` | the operator, as a question at the place of the change | not decided here: the change level (`intent_change_level`) and the F11 guard for confirmed elements own it |
| 4. The guard itself | `test_trace_freeze.py`, `golden_lock.py`, `golden_trace.py`, the lock files, `approved_deltas.json`, and what decides whether the freeze test runs at all (the plugin `pyproject.toml`, `conftest.py`, `test_scenario_index.py`, `test_promises_meta.py`) | the operator, always, in explicit words | `chat` with a `reason` that quotes the approval; never automatic |

## The kinds of authority

- `iterate`: only for kind 1. The run is its own authority because nothing observable moves.
- `brief_decision`: `ref` = `<brief path>#FC-nn`. The path must be a campaign brief, `.shipwright/planning/campaigns/<name>-BRIEF.md`: findings files and iterate files are written by runs, not approved by the operator. The row must stand in the brief's frozen-changes table **on the base commit** (a row added by the branch is no decision made before the unit; a row inside a code fence is an example and does not count), name the changed file (glob, case-sensitive, backticks allowed) and belong to this unit (`*` fits every unit, a unit-specific row fits no run that has no unit).
- `iterate_confirmation`: `ref` = this run id. The last freeze of its `ac-record.jsonl` holds a `change` or `remove` item with `decided_by: operator`, `confirmed: true` and a decision answered by the operator or inline in the chat (an unsigned file answer is the run's own word). Whether the run was unattended is read from the unit id of the environment or from the record's own flag. Never in an unattended campaign unit: there the AC mode is `auto` and every change passes unconfirmed, so a campaign needs `brief_decision`.
- `chat`: an exception. `reason` is required and quotes the operator. Listed first in the report. An `iterate_confirmation` that rests only on an answer typed in the chat (not the signed operator channel) is listed as an exception too.

## Brief table for a campaign

A campaign that changes frozen files on purpose lists them once in its brief, which the operator approves:

```
| id | unit | frozen files (glob, comma separated) | decision |
|---|---|---|---|
| FC-1 | A1a | plugins/shipwright-changelog/tests/golden/*.py | decision D3: a failed audit no longer stops the tag |
```

A unit then writes its entries with `authority: {kind: brief_decision, ref: "<brief>#FC-1"}`. A change outside the table stops only that unit.

## A changed guard file needs its own entry

The gate also fires when no `approved_deltas.json` changes. A guard file that the lock of the BASE commit froze (a key of a `golden.lock.json`, or a lock file itself; a `conftest.py` or `pyproject.toml` of a project that froze nothing is no guard) and that is changed (a lock rewritten by a re-pin, the freeze test, the lock writer) or entries that leave the deltas file need a NEW entry for that very path with kind `chat` and the operator's words as `reason`. A re-pin writes no hash entry, so without this rule it would pass the freeze test with an empty list.

## Report

`uv run shared/scripts/tools/check_frozen_authority.py --project-root . --run-id RID` prints every new entry of the branch with its class and authority (exceptions first) and exits 1 on a problem; `--unit ID` names the campaign unit (default: `SHIPWRIGHT_LOOP_UNIT_ID`), so the orchestrator shell gets the verdict F11 gets. On a pass, F11 also prints the exception entries (`chat`, guard) in its detail, so they are visible without running the command. A campaign orchestrator keeps the lines for its closing report.

## A frozen file changes: F11 checks the content itself

The freeze test in pytest is not the only check. F11 reads the files the lock of the BASE commit froze and, for each one the diff changes, computes the sha256 of its new content (CRLF read as LF) and asks for an entry in that plugin's `approved_deltas.json` whose `scenario` is the file and whose `after` is that hash. A run that switches the freeze test off with a new `pytest.ini`, `conftest.py` or a test module that patches the check still cannot move a frozen file unseen. A new `pytest.ini`, `tox.ini`, `setup.cfg`, `conftest.py` or `pyproject.toml` inside a plugin that holds a `golden.lock.json` counts as a changed guard file. A file also counts as approved when the `golden.lock.json` at the head holds exactly its new hash (a re-pin); the re-pin itself needs its own guard entry (kind `chat`). A re-pin of one lock excuses no other file. A frozen file that is deleted or renamed is refused as deleted (a rename lists only the new path in the diff, so F11 compares the base's frozen paths with the head tree). Deleting the locks needs the same guard entry.

Not accepted as an authority: `finding_id`. The id cannot be resolved against anything that existed before the unit, so a wave unit uses `brief_decision` with an FC row for the finding.

A guard change is never automatic: it is accepted by code only with a `chat` entry that has a reason, and it is always listed as an exception. Code cannot tell the operator's words from the run's own text.

## Limits

Kind 1 trusts the pin set: code can see that no trace, promise lock or scenario moved, not that no sentence of the prose changes what a model does. A sentence that matters is pinned (prose pin, promise anchor), and a change to a pinned sentence moves a lock and so becomes kind 2. Prose nobody pinned is free to change; that is the cost of the conversion, not of this gate.

`approver`, `reason` and the AC record are text the run wrote or a guard against accident, not authentication (`ac_hold.py`: the signature key can be read by an agent with shell access). The gate makes the other kinds checkable and counts the exceptions; CODEOWNERS and the PR review stay the backstop. The AC record is not bound to the frozen file: any operator-confirmed change or remove of the run counts. The gate itself lives outside the frozen file set (the same holds for every F11 gate: a branch runs its own copy; CODEOWNERS covers `shared/`); moving the same check into the freeze test is a kind 4 change.

The brief table is as trusted as the review that merged it: a row an earlier merged unit added counts as a decision on the base. Putting `.shipwright/planning/campaigns/*-BRIEF.md` under CODEOWNERS closes that, and is the operator's call.

A `chat` entry for a file that is not a guard needs only a non-empty `reason`, and a run can write it itself. It is listed as an exception in every report, and that listing is the only protection: read it in the PR.

The report command exits 0 when every authority resolves, 1 when one does not, and 2 when the diff could not be read (F11 reports that case as a red check).
