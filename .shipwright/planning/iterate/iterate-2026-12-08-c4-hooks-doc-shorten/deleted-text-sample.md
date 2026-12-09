# Review of deleted text (unit C4, first half)

Range: start of `docs/hooks-and-pipeline.md` up to `## Codex Plugin Bundle`.

## Mechanical check (whole range)

Identifiers present in the old range and absent from the whole new document:

| Class | Old | Gone | Judgement |
|---|---|---|---|
| `SHIPWRIGHT_*` variables | 35 | 1 | `SHIPWRIGHT_TEST_DISABLE_OSS_SCANNERS` was only named as an example of a variable not listed there |
| file names | 503 | 34 | history (deleted modules, dated documents), test names and internal helpers |
| command flags | 119 | 5 | `--expect-open-ids` was in force and is restored; the others are git internals |
| backticked snake_case names | 380 | 46 | internal function, test and payload field names; history |

## Side-by-side sample

| Section | Result |
|---|---|
| `validate_command.sh` command guard | every rule, switch and known gap still stated |
| bloat marker and gate | every rule still stated; fix history gone |
| context-cost meter | every rule still stated; output path is in the hook table |
| `touches_ci_supplychain` acknowledgement | every rule still stated; incident history gone |
| fan-out consolidation and shared-cache wrapper | peer discovery and TTL rules still stated |
| release audit record | mismatch definition was incomplete and is restored |
| triage outbox sweep | dispositions table unchanged in meaning |

Result: one fact in force lost (the definition of an audit `mismatch`), restored. This is a sample: it does not prove that no other sentence-level rule was shortened away.

## Sizes (UTF-8 bytes with LF line endings, as the ceiling test counts)

| | Before | After |
|---|---|---|
| whole document | 784,359 | 597,126 |
| this unit's range | about 386,800 | about 199,600 |

Ceiling: 620,000 (interim; unit C4b lowers it after cutting the second half).

## Pointers

Run ids, dates, card ids and PR numbers left in this unit's range: none found by pattern search. Document links from `docs/guide.md` resolve. One quoted section name in `shared/scripts/lib/conversion_baseline.py` was updated.

## Second round (after the external code review)

The external code review found one more lost rule that the sample above had missed: the autonomous stop guard releases on a merged pull request only when it merged after the run started. Restored.

Follow-up checks: side-by-side reading of the campaign stop guard, the two triage producers, the Codex gates, the worktree gate, the command guards and the intent confirmation hook (two small campaign-guard details restored: blocker carry-over between sessions, `honoured` counter), and a search for numeric limits present before and absent now (only measurements and incident history).

So two facts in force were found missing and restored, plus two minor ones. The check stays a sample; the independent review before the merge should look for further shortened conditions.

## Third round: sweep of the whole range (after the spec review)

The spec review rejected the cut: rules in force were missing (a wave caller that cannot prove its unit records no intent confirmation; the merge-collision limit and the lock takeover rules of the confirmation record; the whitespace-only heredoc body of the bare-python guard). The two rounds above were samples and not enough.

Method: every sentence of the old range carrying a condition or limit word (never, only, unless, except, must, not, no, refuse, block, fail, skip, warn, limit, gap, a number with a unit) was extracted by script. A sentence whose content words all still stand together in one place was counted as stated; every other one was read against the new text, and the code was checked where the status was unclear.

| | Count |
|---|---|
| candidate sentences | 1,842 |
| still stated, found by script | 306 |
| read by hand | 1,536 |
| restoration edits (some carry more than one fact), including the three named by the review | 52 |

The other hand-read sentences were judged still stated or history and rationale; the two groups were not tallied separately. Limit of the method: a rule written without any of the words above is not a candidate.

## Fourth round (after the code and doubt reviews)

Six wrong or incomplete statements were corrected and further lost facts restored (45 edits), each checked against the source. The compliance-plugin section was read side by side with the old text; among the corrections there, G4 listed a negated phrase as a miss although it still matches. Two review items were not taken as worded: runners do not get the campaign worktree as `project_root` (each unit has its own), and the bootstrap hook takes the session id from the stdin payload first, the environment variable second.

The second half of the document is byte-identical to the base.
