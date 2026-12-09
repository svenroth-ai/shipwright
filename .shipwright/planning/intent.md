---
intent_version: 1
product: Shipwright
---

## Intent

- INT-01: Shipwright is an AI software factory that you control: you set the intent and the technology stack and you check the result. Planning, building, testing, security, review and documentation run in the factory, to industry best practices, and it asks you only for the decisions that are yours. [confirmed]
- INT-02: What you decided is kept as a baseline: requirements, architecture and past decisions. On every change the work is checked back against that baseline: each change must record whether it adds, changes or removes a requirement, and a changed or removed requirement does not get through without your decision. Code enforces this, it does not depend on the AI remembering. [confirmed]
- INT-03: Every change, from a one-line fix to a whole new app, runs through the same loop of intent, build and check, in a depth that fits its size: a one-line fix skips the heavy steps and a larger change gets the full process. Fixes and re-checks repeat until the checks pass, and it leaves evidence you can read afterwards without asking the AI. It is made for people who have to stand behind the software they ship. [confirmed]

## Non-goals

- NG-01: Not a stack framework: it does not prescribe how your application is built, technology rules are a profile you choose or write yourself. [confirmed]
- NG-02: Not a plain code generator: code is generated automatically, but only inside the guardrails of Shipwright (plan, tests, checks and review), and you still own the intent and the check of what comes out. [confirmed]
- NG-03: Not a hosting platform: it releases your app to a hosting target you configure, it does not run your app for you. [confirmed]
- NG-04: Not a full project-planning suite: its inbox, triage and reminders help you keep the overview and not forget anything, but it does not plan or steer your product roadmap for you. [confirmed]

## Capabilities

- CAP-01 Build new: From a plain description, Shipwright asks what is needed, then plans, designs and builds a working app one reviewed piece at a time, on the technology profile you chose. [confirmed]
- CAP-02 Verify: Every change is reviewed by independent reviewers, tested, scanned and re-checked on the code host before it can merge, what other tools read from Shipwright cannot change format unannounced, and a broken shared branch is named and repaired. [confirmed]
- CAP-03 Ship: A finished version goes live with readable release notes and a safe way back. [confirmed]
- CAP-04 Prove: At any time Shipwright shows which requirement is covered by which test, what changed when and what a session cost, and can give any repository an estimated grade from A to F. [confirmed]
- CAP-05 Evolve: Ongoing changes get exactly as much process as they need, every finding from the checks lands once in one inbox, and the operator is reminded of what is still open. [confirmed]
- CAP-06 Extend: Shipwright allows you to plug in your own technology rules per stack profile without changing the framework. [confirmed]
- CAP-07 Install: Shipwright installs into Claude Code with one command, checks its own setup and stays up to date. [confirmed]
- CAP-08 Take over: An existing repository is taken under Shipwright: it is read, its intent, a first set of requirements and, where possible, a baseline test are worked out together with you, what was assumed is shown, and from then on it is changed like any other. [confirmed]
- CAP-09 Enforce: The rules around the AI are enforced by hooks and gates instead of requests, inside Claude Code, including when Codex-backed models do the work through Codextender. [confirmed]
- CAP-10 Hold the intent: Everything you confirmed about the product, its purpose, its non-goals, its capabilities and its key scenarios, stays yours. Shipwright shows you every question about it in full, records your answer together with what you were shown, and an agent never rewrites what you confirmed. [assumption]

## Key scenarios

- SCN-01: You ask for a change in one sentence, Shipwright sizes it and builds it test first, checks it against what you decided and hands back a pull request with its impact record and evidence. Once all checks on the code host are green, the change is merged. [confirmed]
- SCN-02: You describe a new product, and Shipwright takes it through requirements, design, planning, build, test and release notes until a running app comes out. [confirmed]
- SCN-03: You cut a release on a protected main branch, it goes live, is health-checked, and there is a way back if it is not healthy. [confirmed]
- SCN-04: You point Shipwright at an existing repository, it reads what is there, works out the intent and the requirements together with you and tells you what it assumed, and from then on the repository is changed the same way as any other. [confirmed]
- SCN-05: You pick a technology profile for your project, and the rules of that profile are shown to the AI while it builds and are enforced when a change breaks them. [confirmed]
- SCN-06: A finding from a local check or from the code host scans lands once in the inbox, is taken into work, fixed, and the checks turn green. [confirmed]
- SCN-07: Two changes are worked on in parallel, each is re-checked on the code host and merged cleanly, and when the shared branch breaks after a merge the culprit change is named. [confirmed]
- SCN-08: You grade any repository from A to F without Shipwright writing anything into it. [confirmed]
- SCN-09: On a fresh machine you install Shipwright into Claude Code with one command, and its own setup check says the machine is ready. [confirmed]
- SCN-10: At any time you can run a cross-check that names which requirement is tested where, what changed when, and where evidence and code disagree. [confirmed]
- SCN-11: You run Shipwright with Codex-backed models through Codextender inside Claude Code, and its skills and hooks work there as they do with Claude models. [confirmed]
- SCN-12: You report a bug, Shipwright reproduces it first, pins it with a failing test, fixes the cause and hands back a pull request, which is merged once all checks on the code host are green. [confirmed]
- SCN-13: You hand over a large goal as a campaign, Shipwright splits it into steps, works them one after another, and each step is merged only when its checks are green. [confirmed]
- SCN-14: You approve a written brief and let Shipwright run on its own, even overnight, and when you come back every finished step is merged or waiting at the stop you named, with the reason shown. [confirmed]
- SCN-15: You get clickable mockups, optionally in a ready-made UI kit, and refine them by conversation before any production code is written. [confirmed]
- SCN-16: You see what a session cost and which phase spent it, and you are reminded on the day you set of what is still open. [confirmed]
- SCN-17: You update an installed Shipwright with one command, and what other tools read from Shipwright keeps its format unless its version says otherwise. [confirmed]
- SCN-18: You change something you confirmed about the product, for example a capability. Shipwright shows you the whole question and records your answer. The checks refuse any change to a confirmed element that has no such record. [assumption]
