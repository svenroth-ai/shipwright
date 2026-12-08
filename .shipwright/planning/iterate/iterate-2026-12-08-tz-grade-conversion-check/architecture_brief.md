# Architecture Brief: conversion check of the grade plugin

## The problem

The grade plugin was converted so that its instruction text makes one command call and the work
is done by code. Nothing yet shows, repeatably, that no step stayed in the text, that nothing was
lost, and that a deliberately introduced fault would be noticed.

## What already exists here

- A conversion checker with a registry of converted plugins (one entry so far), run by the
  operator, not by CI.
- A prompt ratchet in CI that holds the converted skill.
- Recorded behaviour scenarios, promise tests and a freeze test in the plugin's test folder.

## What would newly, permanently exist

One more entry in the existing registry, four fault-injection tests in the plugin's own test
folder, and a few records of this campaign beside its earlier reports. The registry entry has to
be kept correct when the grade skill or its command changes; the tests run with the plugin's
other tests.

## Options on the table

- **A:** Register the plugin with the existing checker and add fault-injection tests.
- **B:** Write a one-off report by hand from the existing tool outputs and add nothing permanent.
- **C:** Do nothing beyond running the existing tests.

## Constraints that are not negotiable

The plugin's grading behaviour, its recorded scenarios and its promise tests must not change.
The campaign definition requires a conversion check, seeded regressions, a saving measurement
and an orphan list.
