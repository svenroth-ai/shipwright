"""Cross-component integration test: hooks.json wiring -> the real hook
script, driven as a subprocess (iterate-2026-08-09-compaction-state-audit).

The F11 verifier's `check_integration_coverage` flags this iterate as
cross-component (it touches `hooks.json` + a script under `hooks/`) and
requires a real-scenario test proving the pieces actually compose, not just
that each piece works in isolation. `test_review_payload_on_stop.py` already
covers the script's own logic via direct module import; this file instead
starts from `hooks.json` itself — the wiring a session actually runs — and
proves that its three SubagentStop `command` strings, with
`${CLAUDE_PLUGIN_ROOT}` resolved exactly the way Claude Code resolves it,
launch the real script as a subprocess and produce the right salvage output
for the right review type.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
HOOKS_JSON = PLUGIN_ROOT / "hooks" / "hooks.json"

RUN_ID = "iterate-2026-08-09-compaction-state-audit"

# Mirrors write-review-payload-on-stop.py's own CANONICAL_BASENAME (trg-3b206c08).
CANONICAL_BASENAME = {
    "spec": "spec_review_reply.json",
    "code": "code_review_reply.json",
    "doubt": "doubt_review_reply.json",
}


def _subagent_stop_commands() -> dict[str, str]:
    """matcher (e.g. "shipwright-build:spec-reviewer") -> its command string."""
    config = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    out = {}
    for entry in config["hooks"]["SubagentStop"]:
        out[entry["matcher"]] = entry["hooks"][0]["command"]
    return out


def test_hooks_json_wires_all_three_reviewers_to_the_salvage_hook():
    commands = _subagent_stop_commands()
    assert set(commands) == {
        "shipwright-build:spec-reviewer",
        "shipwright-build:code-reviewer",
        "shipwright-build:doubt-reviewer",
    }
    for matcher, command in commands.items():
        review_type = matcher.rsplit("-", 1)[0].rsplit(":", 1)[1]  # "spec-reviewer" -> "spec"
        assert "write-review-payload-on-stop.py" in command
        assert f"--review-type {review_type}" in command


def _run_wired_command(command: str, tmp_path: Path, run_id: str, *, mode="handback") -> subprocess.CompletedProcess:
    """Resolve ${CLAUDE_PLUGIN_ROOT} the way Claude Code does, strip the
    `uv run` launcher (the test drives the script directly with `sys.executable`
    for speed/determinism — this is still the real script, the real argv, and
    the real hooks.json string, just without uv's own venv-resolution step),
    and execute it as a real subprocess against a fixture transcript+project."""
    assert command.startswith("uv run ")
    parts = shlex.split(command[len("uv run ") :])
    # Skip leading `uv run` flags (e.g. --no-project) to find the quoted
    # script path — the first token that isn't itself a bare `--flag`.
    while parts and parts[0].startswith("--"):
        parts = parts[1:]
    script_path = parts[0].replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN_ROOT))
    extra_args = parts[1:]

    parent = tmp_path / "parent.jsonl"
    parent.write_text(json.dumps({"role": "user", "content": run_id}) + "\n" +
                      json.dumps({"role": "assistant", "content": '{"verdict": "wrong"}'}), encoding="utf-8")
    transcript = tmp_path / "agent.jsonl"
    rows = [
        {"type": "user", "message": {"role": "user", "content": f"Review this diff for {run_id}."}},
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "Review complete."},
            {"type": "tool_use", "name": "SubagentHandback",
             "input": {"message": '{"verdict": "pass", "section": "sample", "review": []}'}},
        ]}},
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "content": "Handback received."},
        ]}},
    ]
    if mode == "text-after-malformed-handback":
        handback = rows[1]["message"]["content"][-1]
        reply = handback["input"]["message"]
        handback["input"]["message"] = None
        rows.append({"type": "assistant", "message": {"role": "assistant", "content": reply}})
    elif mode == "handback":
        rows.append({"type": "assistant", "message": {"role": "assistant", "content": "Handed back."}})
    tail = '\n{"type": "assistant"' if mode == "truncated" else ""
    transcript.write_text("\n".join(map(json.dumps, rows)) + tail, encoding="utf-8")

    env = dict(os.environ)
    env["SHIPWRIGHT_PROJECT_ROOT"] = str(tmp_path)
    env["SHIPWRIGHT_SESSION_ID"] = "review-wiring-test"
    payload = {"hook_event_name": "SubagentStop", "transcript_path": str(parent), "agent_id": None}
    if mode != "missing-agent-path":
        payload["agent_transcript_path"] = str(transcript)
    return subprocess.run(
        [sys.executable, script_path, *extra_args],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(tmp_path),
        env=env,
    )


@pytest.mark.covers("FR-01.29/AC28")
@pytest.mark.parametrize("mode", ["handback", "truncated", "text-after-malformed-handback", "missing-agent-path"])
def test_each_wired_command_salvages_into_the_correct_review_type(tmp_path, mode):
    commands = _subagent_stop_commands()
    for matcher, command in commands.items():
        review_type = matcher.rsplit("-", 1)[0].rsplit(":", 1)[1]
        project_root = tmp_path / review_type
        run_dir = project_root / ".shipwright" / "planning" / "iterate" / RUN_ID
        run_dir.mkdir(parents=True)
        (run_dir / "reviews.json").write_text(json.dumps({
            "schema_version": 1, "run_id": RUN_ID,
            "reviews": {review_type: {"status": "pending"}},
        }), encoding="utf-8")

        result = _run_wired_command(command, project_root, RUN_ID, mode=mode)

        assert result.returncode == 0, result.stderr
        salvage = (
            project_root / ".shipwright" / "planning" / "iterate" / RUN_ID
            / CANONICAL_BASENAME[review_type]
        )
        if mode in ("truncated", "missing-agent-path"):
            assert not salvage.exists()
        else:
            assert salvage.exists(), f"{matcher}'s wired command did not salvage: {result.stderr}"
            assert json.loads(salvage.read_text(encoding="utf-8"))["verdict"] == "pass"
            if mode == "handback":
                salvage.write_text('{"verdict":"existing"}', encoding="utf-8")
                replay = _run_wired_command(command, project_root, RUN_ID)
                assert replay.returncode == 0, replay.stderr
                assert json.loads(salvage.read_text(encoding="utf-8"))["verdict"] == "existing"


@pytest.mark.covers("FR-01.29/AC28")
def test_wired_scratch_hook_leaves_successful_handback_for_step_6c(tmp_path):
    config = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    reviewer = next(entry for entry in config["hooks"]["SubagentStop"]
                    if entry["matcher"] == "shipwright-build:code-reviewer")
    command = next(hook["command"] for hook in reviewer["hooks"] if "cleanup-review-scratch" in hook["command"])
    result = _run_wired_command(command, tmp_path, RUN_ID)
    assert result.returncode == 0, result.stderr
    assert "6c still owns cleanup" in result.stderr


@pytest.mark.covers("FR-01.29/AC28")
def test_transcript_reader_waits_for_a_usable_reply(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(PLUGIN_ROOT / "scripts" / "hooks"))
    import review_transcript

    transcript = tmp_path / "agent.jsonl"
    initial = json.dumps({"role": "assistant", "content": "Reviewing the diff."})
    final = json.dumps({"role": "assistant", "content": '{"section":"sample","review":[]}'})
    transcript.write_text(initial, encoding="utf-8")
    monkeypatch.setattr(review_transcript.time, "sleep", lambda _: transcript.write_text(
        initial + "\n" + final, encoding="utf-8"))
    def accepts(text: str) -> bool:
        return text.startswith("{")

    entries = review_transcript.read_transcript_with_retry(str(transcript), accepts)
    assert json.loads(review_transcript.last_assistant_reply(entries, accepts))["section"] == "sample"
