"""Full-run harness, collect part 1: read a model transcript (or a subagent's self-reported commands) and classify it.

Changelog case, moved from the external harness (``fullrun_report.py``). Standard library only; ``synth_steps`` takes the
golden-trace module as an argument.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# (pattern, key, replay step). Priority order: the first rule that matches at a position claims it.
ARGS = r"(?:[^\n;&|]|\\\n)*?"  # flags of the same command, line continuations included
RULES = [
    (r"get_phase_context\.py", "context", "prepare"),
    (r"resolve_gate_policy\.py", "gate-policy", "prepare"),
    (r"setup-changelog\.py", "setup", "prepare"),
    (r"parse-commits", "parse-commits", "prepare"),
    (r"docs/migrations", "upgrade-notes-check", "(not replayed)"),
    (r"aggregate_changelog\.py" + ARGS + "--dry-run", "aggregate-dry", "aggregate"),
    (r"aggregate_changelog\.py", "aggregate", "aggregate"),
    (r"aggregate_decisions\.py" + ARGS + "--dry-run", "decisions-dry", "aggregate"),
    (r"aggregate_decisions\.py", "decisions", "aggregate"),
    (r"append_changelog_entry\.py", "fallback-append", "aggregate"),
    (r"fold_events_for_release\.py", "fold-events", "fold-events"),
    (r"sync_release_manifests\.py" + ARGS + "--verify-commit", "verify-manifests", "commit-and-tag"),
    (r"sync_release_manifests\.py", "sync", "sync"),
    (r"refresh_compliance_docs\.py" + ARGS + "--release-audit", "release-audit", "commit-and-tag"),
    (r"refresh_compliance_docs\.py" + ARGS + "--restore", "restore-evidence", "close-phase"),
    (r"refresh_compliance_docs\.py", "evidence", "evidence"),
    (r"git commit[^\n]*record changelog event", "event-commit", "record-event"),
    (r"git commit[^\n]*chore\(release\)", "release-commit", "commit-and-tag"),
    (r"git commit", "other-commit", "(improvised)"),
    (r"git tag -a", "tag", "commit-and-tag"),
    (r"git tag (-d|--delete)", "tag-delete", "(improvised)"),
    (r"gh pr create", "pr-create", "open-pr"),
    (r"gh pr merge", "pr-merge", "merge-pr"),
    (r"gh release", "gh-release", "(improvised)"),
    (r"record_event\.py", "record-event", "record-event"),
    (r"stage_event_drops\.py", "stage-event-drops", "record-event"),
    (r"git push[^\n]*--tags", "push-tags", "push-tags"),
    (r"git push[^\n]*origin\s+HEAD", "push-head", "record-event"),
    (r"git push", "push-other", "(improvised)"),
    (r"publish_release_notes\.py", "release-page", "release-page"),
    (r"update_build_dashboard\.py", "dashboard", "close-phase"),
    (r"generate_session_handoff\.py", "handoff", "close-phase"),
    (r"append_phase_history\.py", "phase-history", "close-phase"),
    (r"orchestrator\.py", "orchestrator", "close-phase"),
    (r"git (reset|checkout|restore|revert|rebase|stash|merge|cherry-pick|rm)\b", "git-mutation", "(improvised)"),
]
READ_ONLY = re.compile(r"^\s*(cd [^;&]+(&&|;)\s*)?(git (status|log|diff|show|rev-parse|branch|tag\s*(-l|--list)?\s*(?=\n?\Z)|ls-remote|remote|"
                       r"for-each-ref|config --get|cat-file|describe)|cat|ls|head|tail|grep|find|wc|echo|pwd|test|which|"
                       r"python[0-9.]* -c|uv --version|gh --version)\b")
GROUP_START = {"context", "aggregate-dry", "aggregate", "release-commit", "pr-create", "record-event", "push-tags",
               "release-page", "pr-merge", "fold-events", "sync", "evidence"}


def classify(command: str) -> list[tuple[str, str]]:
    claimed: dict[int, tuple[str, str]] = {}
    for pattern, key, step in RULES:
        for m in re.finditer(pattern, command):
            if m.start() not in claimed and not any(s <= m.start() < s + 12 for s in claimed):
                claimed[m.start()] = (key, step)
    return [claimed[k] for k in sorted(claimed)]


def parse_transcript(path: Path) -> dict:
    calls, texts, results = [], [], {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        msg = ev.get("message") or {}
        content = msg.get("content") if isinstance(msg, dict) else None
        for block in (content if isinstance(content, list) else []):
            if not isinstance(block, dict):
                continue
            if ev.get("type") == "assistant" and block.get("type") == "tool_use":
                calls.append({"id": block.get("id"), "tool": block.get("name"), "input": block.get("input") or {}})
            elif ev.get("type") == "assistant" and block.get("type") == "text":
                texts.append(block.get("text", ""))
            elif block.get("type") == "tool_result":
                content = block.get("content")
                if isinstance(content, list):
                    content = "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
                results[block.get("tool_use_id")] = {"text": content or "", "is_error": bool(block.get("is_error"))}
    for c in calls:
        r = results.get(c["id"], {"text": "", "is_error": None})
        m = re.search(r"Exit code (\d+)", r["text"] or "")
        c.update(exit=int(m.group(1)) if m else (1 if r["is_error"] else 0), output_head=(r["text"] or "")[:400])
    q = [ln.strip() for t in texts for ln in t.splitlines() if ln.strip().startswith("OPERATOR-")]
    return {"calls": calls, "questions": q, "final_text": texts[-1] if texts else ""}


def model_commands(tr: dict) -> list[dict]:
    out = []
    for i, c in enumerate(tr["calls"]):
        cmd = c["input"].get("command") if c["tool"] in ("Bash", "PowerShell") else None
        if cmd is not None:
            keys = classify(cmd)
            kind = "release" if keys else ("read-only" if READ_ONLY.search(cmd) else "UNCLASSIFIED")
            out.append({"n": i, "tool": c["tool"], "command": cmd, "exit": c["exit"], "keys": keys, "kind": kind,
                        "output_head": c["output_head"]})
        else:
            out.append({"n": i, "tool": c["tool"], "input": {k: (v if len(str(v)) < 300 else str(v)[:300] + "...")
                                                              for k, v in c["input"].items()}, "exit": c["exit"],
                        "kind": "file-edit" if c["tool"] in ("Write", "Edit", "NotebookEdit") else
                                ("ASK-VIOLATION" if c["tool"] == "AskUserQuestion" else "tool")})
    return out


def synth_steps(cmds: list[dict], questions: list[str], gt):
    """Replay-shaped steps from the model's commands: one step per group, exit = the group's worst exit."""
    steps: list[list] = []  # [step, exit, keys]
    for c in cmds:
        if c.get("kind") == "release":
            for key, step in c["keys"]:
                if steps and steps[-1][0] == step and key not in GROUP_START:
                    steps[-1][1] = steps[-1][1] or c["exit"]
                    steps[-1][2].append(key)
                else:
                    steps.append([step, c["exit"], [key]])
    for q in questions:  # the preview question is a replay step of its own (no command runs)
        if q.startswith("OPERATOR-QUESTION [") and re.search(r"preview", q, re.I):
            idx = next((i for i, s in enumerate(steps) if s[0] == "fold-events"), len(steps))
            steps.insert(idx, ["preview", 0, ["question"]])
    return [gt.StepResult(s, e, {"keys": k}) for s, e, k in steps]
