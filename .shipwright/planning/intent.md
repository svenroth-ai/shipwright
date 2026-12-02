---
intent_version: 1
product: Shipwright
---

## Intent

- INT-01: Shipwright is an AI software factory that you control: you set the intent and you check the result, and everything in between (plan, build, test, security, review) runs in the factory without you standing in it. [assumption]
- INT-02: On every change it checks the work back against what you already decided (requirements, architecture, past decisions) and does not let through a change that silently drops a requirement or reverses a call, and that is enforced by code, not left to the AI to remember. [assumption]
- INT-03: It is built for daily work, from a one-line change to a whole new app, for people who have to stand behind the software they ship and be able to show how it was made. [assumption]

## Non-goals

- NG-01: Not a stack framework: it does not prescribe how your application is built, technology rules are a profile you choose or write yourself. [assumption]
- NG-02: Not an autonomous code generator that runs without you: you still own the intent and the check of what comes out. [assumption]
- NG-03: Not a hosting platform: it releases your app to a hosting target you configure, it does not run your app for you. [assumption]
- NG-04: Not a project-management tool: its inbox holds findings you have to act on, not your product roadmap. [assumption]

## Capabilities

- CAP-01 Build new: From a plain description, Shipwright asks what is needed, then plans, designs and builds a working app one reviewed piece at a time, on the technology profile you chose. [assumption]
- CAP-02 Verify: Every change is tested, scanned and re-checked on the code host before it can merge, nothing handed to another repo changes shape silently, and a broken shared branch is named and repaired. [assumption]
- CAP-03 Ship: A finished version goes live with readable release notes and a safe way back. [assumption]
- CAP-04 Prove: At any time Shipwright shows which requirement is covered by which test, what changed when and what a session cost, and can grade any repository from A to F. [assumption]
- CAP-05 Evolve: Ongoing changes and taken-over codebases get exactly as much process as they need, every finding lands in one inbox, and the operator is reminded of what is still open. [assumption]
- CAP-06 Extend: Teams plug in their own technology rules per stack profile without changing the framework, and Shipwright can run partly in another AI assistant (Codex, recommended route codextender). [assumption]
- CAP-07 Install: Shipwright installs into Claude Code with one command, checks its own setup and stays up to date. [assumption]

## Key scenarios

- SCN-01: You ask for a change in one sentence, Shipwright sizes it and builds it test first, checks it against what you decided and hands back a pull request with its impact record and evidence. [assumption]
- SCN-02: You describe a small product, and Shipwright takes it through requirements, design, planning, build, test and release notes until a running app comes out. [assumption]
- SCN-03: You cut a release on a protected main branch, it goes live, is health-checked, and there is a way back if it is not healthy. [assumption]
- SCN-04: You point Shipwright at an existing repository, it reads what is there, derives the requirements and tells you what it assumed, and from then on the repository is changed the same way as any other. [assumption]
- SCN-05: You pick a technology profile for your project, and the rules of that profile are shown to the AI while it builds and are enforced when a change breaks them. [assumption]
- SCN-06: A finding from a local check or from the code host scans lands once in the inbox, is taken into work, fixed, and the checks turn green. [assumption]
- SCN-07: Two changes are worked on in parallel, each is re-checked on the code host and merged cleanly, and when the shared branch breaks after a merge the culprit change is named. [assumption]
- SCN-08: You grade any repository from A to F without Shipwright writing anything into it. [assumption]
- SCN-09: On a fresh machine you install Shipwright into Claude Code with one command, and its own setup check says the machine is ready. [assumption]
- SCN-10: An auditor asks which requirement is tested where and what changed when, and the cross-check names the places where the evidence and the code disagree. [assumption]
- SCN-11: A team installs Shipwright as a bundle for Codex, and its skills and hooks run there as they do in Claude Code. [assumption]
