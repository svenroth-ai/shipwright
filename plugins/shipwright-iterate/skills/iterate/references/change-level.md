# Change level and "what changed for you" (intent pyramid, U2c)

Code decides the level of a change, never the agent. The diff only exists once the code does, so run it **after the build and
before the F6 commit** (the question must be answered before the commit, F11 checks it), and run `block` again at F12.
`{base}` is the merge-base the run started at: `git -C "{project_root}" merge-base HEAD origin/<default>`, or, in a repo with no `origin`, `git -C "{project_root}" merge-base HEAD <default>` (never HEAD itself).
`{extras_json}` is the PATH of a file you wrote first (Write tool) holding the F5b extras JSON (`spec_impact`, `affected_frs`, `new_frs`); never pass the JSON text inline in a shell string (quotes in a description would be executed or mangled).

```bash
uv run "{shared_root}/scripts/tools/intent_change_report.py" level --project-root "{project_root}" --base-ref "{base}" --event-json "{extras_json}"
```

`--event-json` (optional here) is the file with the F5b extras JSON with `spec_impact`, `affected_frs`, `new_frs`. The output is JSON:

| `level` | Means | What you do |
|---|---|---|
| `none` | no requirement text moved | nothing |
| `fr_ac` | a `spec.md` or the recorded impact names FRs | nothing extra; F12 prints the block |
| `cap_scn` | a CAP or SCN of `intent.md` was added, reworded or removed | ask the person (below) |
| `intent` | the intent text or a non-goal changed | ask the person (below) |

`"intent_md": "not applicable (no intent declared)"` means the project has no `intent.md`: skip the rest of this page, nothing
fails (this holds even when `{base}` does not resolve and there is no `intent.md`: the answer is still "not applicable", exit 0). Otherwise, for each id in `needs_question` build the change question with the U2a2 builder and pass its output to
AskUserQuestion unchanged (`--info-json` carries `moves` = FR ids like `FR-01.02, FR-01.03`, `included` / `excluded` = at most 8 different element ids like `CAP-02`, never names or sentences; anything else is refused when the question is built. An id with such notes gets a call of its own):

```bash
uv run "{shared_root}/scripts/tools/intent_confirm_question.py" --diff CAP-01 --old-ref "{base}" --project-root "{project_root}"
```

An id in `demoted` is a confirmed element whose text is unchanged but whose status was set back: **never demote a confirmed element yourself.** If the operator asked for it, ask the U2a1 group question for that element; only a verified `reject` of the same text backs a demotion (an accept would confirm it again, so F11 keeps it red). An id in `removed` has nothing to build a question from: only an unticked non-goal candidate of the pick-list backs a removal
today, so do not remove a confirmed capability, scenario or intent text yourself: leave it and tell the operator (F11 reds it). **Under `--autonomous` and under Codex nobody can answer:** leave a confirmed element as it was and report the change you wanted
in the F12 summary; add a NEW element only as `assumption`; never set `confirmed` yourself (F11 reds a confirmed element, or a confirmed
element reworded or removed, without a record of this branch).

**F12 block.** Print the output of `uv run "{shared_root}/scripts/tools/intent_change_report.py" block --project-root "{project_root}" --base-ref "{base}" --event-json "{extras_json}" [--page-link URL]`
(`--page-link` is optional: without it a CAP/SCN/intent change makes the tool render the read page to `.shipwright/runtime/intent-page.md` and print that path as the link; 1 to 3 lines: `spec_impact: none` is one line; FRs get a capability header and one sentence each; a CAP/SCN/intent change adds the
page link and "Needs your confirmation"). Run it BEFORE merging, with `{base}` the merge-base the run started at (never HEAD,
and not after the branch is merged: the diff runs from `{base}` to the working tree). `intent_render.py` renders the read page the link points to.
A record written in another worktree than this branch's (the hook records into the session's tree) is not found: F11 then reds and says so.
