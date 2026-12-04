# Architecture brief: the changelog run harness moves into the repository

## What is being decided
The maintainer's way of exercising the changelog skill with a real model (build a throw-away project at a scenario's start point, hand an Opus helper the instructions, collect what happened and compare it with the recorded replay) lives as scripts outside the repository, hard-coded to the changelog skill and one user folder. The generated-conversion campaign needs it inside the repository so other plugins can use it later (a following unit makes it generic).

## What already exists here
The golden scenario modules, the replay driver, the scratch project builder, the trace collector and the gh stub live under `shared/testkit/` and the changelog plugin's tests; they are what the external scripts import.

## Options
1. Leave the harness outside the repository and document it.
2. Move the build, collect and report parts into `shared/testkit/` unchanged in behaviour, split into modules under the 300-line cap; make it generic and add the replay stand-in in the next unit.
3. Rewrite it now as a generic tool driven by a plugin definition.
