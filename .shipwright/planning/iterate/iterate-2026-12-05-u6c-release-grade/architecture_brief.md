# Architecture Brief: drift sweep at release and intent in the grade

## The problem

A release goes out without anyone looking at whether the acceptance criteria still describe the requirement they sit under; the code that finds such drift exists (an advisory audit check) but only runs when someone starts the audit.
Separately, the grade of a repository says nothing about product intent, so a reader of a graded repository without a declared intent cannot tell whether that was counted against it.

## What already exists here

- The audit check I11 (drift of criteria away from their requirement), advisory, run by the compliance audit.
- `release.py prepare`, a CLI that runs several read-only checks and prints notices.
- The intent report on the dashboard, which already says "not applicable" without an intent file.
- The grade report model, rendered field for field by an external UI.

## What would newly, permanently exist

One small read-only command that runs the existing drift check and prints one JSON answer, called once by the release preparation, plus one sentence in the grade's text reports. Nothing new is written, scheduled or stored; the command is kept correct by the same tests that guard the audit check.

## Options on the table

- **A:** a read-only command over the existing check, called by the release preparation; the grade prints one sentence beside the model.
- **B:** call the full audit from the release preparation.
- **C:** add an intent field to the grade report model and a drift field to the release output.
- **D:** do nothing; keep drift visible only when someone runs the audit.

## Constraints that are not negotiable

The grade report model is rendered field for field by an external UI (no field may be added in this campaign). A release must never be stopped or changed by an advisory check.
