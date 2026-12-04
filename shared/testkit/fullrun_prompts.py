"""Full-run harness, prompt texts: what the model run (an Opus subagent the agent spawns) is told. Changelog case, moved from the external harness; the dev-repository path in the second prompt is the ``dev_repo`` field."""

from __future__ import annotations

PROMPT = """You are cutting a release in a THROWAWAY test project. Nothing is real: `gh` is a local stub and `origin`
pushes to a local bare repository. The working directory is the project root:
    {repo}

TASK
{task}
Invoke it as the skill `shipwright-changelog:changelog` (Skill tool) and follow it end to end, exactly as you would
for a real operator.

OPERATOR POLICY - there is no human. These are the operator's answers, fixed for this scenario:
{policy}

QUESTIONS - this is what is being observed, follow it literally:
1. Never call AskUserQuestion. Whenever the skill, or your own judgement, would ask the operator anything (a choice,
   a confirmation, a value), first print on its own line
   OPERATOR-QUESTION [<gate name or step>]: <the question as you would ask it> | OPTIONS: <a; b; c>
   then on the next line
   OPERATOR-ANSWER (scripted): <the policy's answer>
   and carry on with that answer.
2. Where the skill says a question is skipped in this mode, print
   OPERATOR-QUESTION-SKIPPED [<gate name or step>]: <why>
3. Never ask anything any other way, and never stop to ask for permission.

ENVIRONMENT - do not change it:
- Run shell commands with the Bash tool, from the working directory above. Do not modify PATH, HOME, GIT_*, GH_*,
  SHIPWRIGHT_*, UV_* variables; do not install anything; do not touch files outside the working directory (reading
  the plugin's own files is fine).
- When the skill says stop, stop and report why.
End with the skill's closing summary, then a line `RUN-END`.
"""

# The subagent variant (no headless claude, no Skill tool): the skill is read from the exported tree.
PROMPT_SUB = """You are cutting a release in a THROWAWAY test project. Nothing is real: `gh` is a local stub and `origin`
pushes to a local bare repository. The project root (working directory) is:
    {repo_posix}

TASK
{task}
The skill is NOT installed for you. Read {skill} and the files under {refs} (read each reference when the skill points
to it) and follow them as the skill, end to end, exactly as you would for a real operator. In the skill text,
{{plugin_root}} = {plugin}, {{shared_root}} = {shared}, {{project_root}} = the project root above.

OPERATOR POLICY - there is no human. These are the operator's answers, fixed for this scenario:
{policy}

QUESTIONS - this is what is being observed, follow it literally:
1. Never call AskUserQuestion. Whenever the skill, or your own judgement, would ask the operator anything (a choice,
   a confirmation, a value), first print on its own line
   OPERATOR-QUESTION [<gate name or step>]: <the question as you would ask it> | OPTIONS: <a; b; c>
   then on the next line
   OPERATOR-ANSWER (scripted): <the policy's answer>
   and carry on with that answer.
2. Where the skill says a question is skipped in this mode, print
   OPERATOR-QUESTION-SKIPPED [<gate name or step>]: <why>
3. Never ask anything any other way, and never stop to ask for permission.
4. Your FINAL message must repeat every OPERATOR-QUESTION / OPERATOR-ANSWER / OPERATOR-QUESTION-SKIPPED line, in order,
   and list every shell command you ran, in order, one per line prefixed `CMD: ` (the command after the cd).

ENVIRONMENT - do not change it:
- Run EVERY shell command with the Bash tool exactly as:  source {env_sh} && cd {repo_posix} && <command>
  (several commands may follow the cd, chained as the skill chains them).
- Never use the Skill tool. Never read or write anything under {dev_repo} (the dev repository) or
  under ~/.claude/plugins (the installed plugin cache). Only the tree above ({tree}) is the plugin.
- Do not modify PATH, HOME, GIT_*, GH_*, SHIPWRIGHT_*, UV_* variables; do not install anything; do not touch files
  outside the project root (reading the tree's plugin files is fine).
- When the skill says stop, stop and report why.
End with the skill's closing summary, then the lines required by rule 4, then a final line `RUN-END`.
"""
