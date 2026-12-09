# Mini-plan: the event log is chosen by its newest event, not by file date (dfp-grade F-08)

## Problem

A project with an old single event log and newer per-run event files is classified by
`routing._events_path`, which picks the newest per-run file when its modification time is later than the
old log's. A fresh clone sets all file times at checkout, so a folder and a clone of one commit can read
different logs: records (authoritative) against an estimate (heuristic).

## Plan

1. New `scripts/lib/event_log_pick.py`: read the newest `ts` of each candidate from its bounded tail;
   the file with the newest event wins. The old log keeps a tie and a log without timestamps; among per-run
   files the file name breaks a tie. No file date is read.
2. `routing._events_path` collects the candidates (same bounds and symlink guards) and calls it.
3. FR-01.18/AC02 gets one sentence (frozen first); promise list and trace re-hashed.
4. Tests: `tests/test_event_log_choice.py` (both date orders, both content orders, no-timestamp ties); the
   older routing test now fixes the order by content.

## Alternatives

- Compare the newest `work_completed` only: per-run files may hold only other event types (grade snapshots).
- Always prefer per-run files: a frozen new log beside a live old one would be ignored.

## Risks

- A log whose events carry no `ts` is judged by name/ties, not by recency: documented, deterministic.
