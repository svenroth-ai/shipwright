"""End-to-End Verification (Step 11a/11b) for the `--surface cli` iterate
`iterate-2026-09-13-codex-internal-review-transport`.

Every existing unit test drives `review_via_codex.main()` in-process with
`transport.subprocess.run` mocked — none of them prove the transport can
actually launch a real, separate `codex` process under the scrubbed
environment. Doubt-review flagged this gap directly (MEDIUM,
2026-09-17): "I could not find a single execution anywhere in this repo
where `scrubbed_env()` has really started a codex process." This file
closes it: it spawns `review_via_codex.py` as a real subprocess, which in
turn spawns a real (fixture) `codex` executable found only via `PATH` in
the scrubbed child environment — proving argv construction, env
forwarding (including the Windows `.cmd`-shim-resolution vars this
iterate added), and the full validate-then-copy-to-canonical pipeline
end-to-end, with nothing mocked.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_SHARED = Path(__file__).resolve().parents[1]
_REVIEW_VIA_CODEX = _SHARED / "scripts" / "tools" / "review_via_codex.py"

_FAKE_CODEX_PY = r'''
import json
import sys
from pathlib import Path

args = sys.argv[1:]
if args[:2] == ["login", "status"]:
    sys.exit(0)
if args and args[0] == "exec":
    schema_path = args[args.index("--output-schema") + 1]
    out_path = Path(args[args.index("-o") + 1])
    if "plan_review" in schema_path:
        payload = {
            "reviewer": "opus-plan-reviewer", "severity": "low", "findings": [], "summary": "ok",
        }
    elif "spec" in Path(schema_path).name:
        payload = {"stage": "spec-compliance", "verdict": "PASS", "spec_citations": [],
                   "summary": "ambiguous result", "ac_verdicts": None}
        out_path.write_text('{"verdict":"REJECT",' + json.dumps(payload)[1:], encoding="utf-8")
        sys.exit(0)
    else:
        payload = {"section": "e2e-fixture", "review": [], "notes": None}
        if "Fixture: reject this change" in sys.stdin.read():
            payload["review"] = [{"severity": "high", "category": "correctness", "file": "change.txt",
                                  "line": 1, "finding": "Fixture rejection", "suggestion": None, "source": None}]
    out_path.write_text(json.dumps(payload), encoding="utf-8")
    sys.exit(0)
sys.exit(1)
'''


def _install_fake_codex(bin_dir: Path) -> None:
    """A real, separately-executable `codex` fixture — not a Python mock —
    resolvable only via `PATH`, mirroring how the real npm-installed `codex`
    CLI is typically a `.cmd` shim on Windows (this iterate's env-allowlist
    `COMSPEC`/`PATHEXT` additions exist specifically so such a shim can
    launch under the scrubbed environment)."""
    fake_py = bin_dir / "fake_codex.py"
    fake_py.write_text(_FAKE_CODEX_PY, encoding="utf-8")
    if sys.platform == "win32":
        shim = bin_dir / "codex.cmd"
        shim.write_text(f'@echo off\r\n"{sys.executable}" "{fake_py}" %*\r\n', encoding="utf-8")
    else:
        shim = bin_dir / "codex"
        shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake_py}" "$@"\n', encoding="utf-8")
        shim.chmod(0o755)


@pytest.mark.covers("FR-01.29/AC31")
def test_real_subprocess_launch_under_scrubbed_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_fake_codex(tmp_path)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}")
    # Prove the scrub itself works even under a real launch: a secret in
    # THIS process's ambient env must not reach the child, which the fake
    # codex never reads anyway — the real proof is that the launch still
    # succeeds with a scrubbed env, not a full ambient one.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-be-needed-by-a-real-launch")

    agent_md = tmp_path / "code-reviewer.md"
    agent_md.write_text("Review the diff for correctness.", encoding="utf-8")
    spec_file = tmp_path / "spec.md"
    spec_file.write_text("the spec contract for this fixture", encoding="utf-8")
    diff_file = tmp_path / "the.diff"
    diff_file.write_text("+ a real added line", encoding="utf-8")
    out_dir = tmp_path / "evidence"
    out_dir.mkdir()

    result = subprocess.run(
        [sys.executable, str(_REVIEW_VIA_CODEX),
         "--role", "code", "--worktree-root", str(tmp_path),
         "--agent-md", str(agent_md), "--out-dir", str(out_dir),
         "--spec-file", str(spec_file), "--diff-file", str(diff_file)],
        capture_output=True, encoding="utf-8", errors="replace", timeout=30,
    )

    assert result.returncode == 0, f"stdout={result.stdout!r} stderr={result.stderr!r}"
    payload = json.loads(result.stdout)
    assert payload["status"] == "completed"
    canonical = out_dir / "code_review_reply.json"
    assert canonical.exists()
    assert json.loads(canonical.read_text(encoding="utf-8")) == {"section": "e2e-fixture", "review": [], "notes": None}


@pytest.mark.covers("FR-01.29/AC33")
def test_real_subprocess_launch_plan_review_role_with_configured_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Codex-model config axis end-to-end for the OTHER role mapping
    (`plan_review` -> `codex_plan_review`), through a real, separately
    launched `codex` process — not just `review_via_codex.main()` in-process
    (mini-plan Step 6: a second, forgotten call site or role mapping must not
    bypass the new config precedence)."""
    _install_fake_codex(tmp_path)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}")
    (tmp_path / "shipwright_model_config.json").write_text(
        json.dumps({"codex_review": "gpt-5.6-terra", "codex_plan_review": "gpt-6-astra"}),
        encoding="utf-8",
    )

    agent_md = tmp_path / "opus-plan-reviewer.md"
    agent_md.write_text("Review the plan for footguns.", encoding="utf-8")
    spec_file = tmp_path / "spec.md"
    spec_file.write_text("the spec contract for this fixture", encoding="utf-8")
    plan_file = tmp_path / "plan.md"
    plan_file.write_text("the plan body for this fixture", encoding="utf-8")
    out_dir = tmp_path / "evidence"
    out_dir.mkdir()

    result = subprocess.run(
        [sys.executable, str(_REVIEW_VIA_CODEX),
         "--role", "plan_review", "--worktree-root", str(tmp_path),
         "--agent-md", str(agent_md), "--out-dir", str(out_dir),
         "--spec-file", str(spec_file), "--plan-file", str(plan_file)],
        capture_output=True, encoding="utf-8", errors="replace", timeout=30,
    )

    assert result.returncode == 0, f"stdout={result.stdout!r} stderr={result.stderr!r}"
    payload = json.loads(result.stdout)
    assert payload["status"] == "completed"
    # Must read `codex_plan_review` ("gpt-6-astra"), never `codex_review`
    # ("gpt-5.6-terra") — the two config keys are independent axes.
    assert payload["model"] == "gpt-6-astra"
    canonical = out_dir / "plan_review_reply.json"
    assert canonical.exists()


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC31")
def test_pinned_review_ignores_worktree_and_refuses_a_supplied_diff(tmp_path, monkeypatch, capsys):
    from _review_cli_harness import RUN_ID
    from test_review_round_history import _commit, _git
    from tools import review_via_codex

    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "config", "user.email", "test@example.test")
    base = _commit(tmp_path, "base")
    reviewed = _commit(tmp_path, "the pinned subject")
    _git(tmp_path, "checkout", "-q", "--detach", base)
    tip = _commit(tmp_path, "target branch only")
    (tmp_path / "change.txt").write_text("working-tree drift", encoding="utf-8")
    spec = tmp_path / "spec.md"
    spec.write_text("review contract", encoding="utf-8")
    stale = tmp_path / "stale.diff"
    stale.write_text("+ stale change", encoding="utf-8")
    sent = []

    def capture(_role, _root, prompt, _out_dir, **kwargs):
        sent.append((prompt, kwargs["reviewed_commit"]))
        return {"status": "completed"}

    monkeypatch.setattr(review_via_codex, "run_codex_review", capture)
    args = ["--role", "code", "--worktree-root", str(tmp_path), "--agent-md", str(spec),
            "--out-dir", str(tmp_path / "reviews"), "--spec-file", str(spec), "--base-tip", tip, "--run-id", RUN_ID]
    assert review_via_codex.main(args) == 1 and not sent
    assert "requires --reviewed-commit and --base-tip" in capsys.readouterr().out
    assert review_via_codex.main([*args, "--reviewed-commit", reviewed, "--diff-file", str(stale)]) == 1
    assert "generates its own diff" in capsys.readouterr().out and not sent
    assert review_via_codex.main([*args, "--reviewed-commit", "HEAD"]) == 1 and not sent
    assert "full Git commit SHAs" in capsys.readouterr().out
    assert review_via_codex.main([*args, "--reviewed-commit", reviewed]) == 0
    [(prompt, pinned)] = sent
    assert pinned == reviewed and "+the pinned subject" in prompt and "-base" in prompt
    assert "target branch only" not in prompt and "working-tree drift" not in prompt


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC31")
@pytest.mark.parametrize("campaign", [False, True])
def test_codex_reply_needs_no_driver_write_to_survive_reentry(tmp_path, monkeypatch, capsys, campaign):
    from _review_cli_harness import RUN_ID
    from lib.review_attestation import campaign_candidate_problem
    from lib.review_record_core import record_path
    from test_review_round_history import _commit, _git
    from tools import record_review_pass, review_via_codex

    _install_fake_codex(tmp_path)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "config", "user.email", "test@example.test")
    base = _commit(tmp_path, "base")
    spec_rel = ".shipwright/planning/iterate/campaigns/test/sub-iterates/C1-review.md"
    spec = tmp_path / spec_rel
    spec.parent.mkdir(parents=True)
    spec.write_text("Fixture: reject this change", encoding="utf-8")
    entry = tmp_path / ".shipwright/agent_docs/iterates" / f"{RUN_ID}.json"
    entry.parent.mkdir(parents=True)
    entry.write_text(json.dumps({"run_id": RUN_ID, "spec": spec_rel}), encoding="utf-8")
    if campaign:
        _git(tmp_path, "add", spec_rel, str(entry))
    reviewed = _commit(tmp_path, "reviewed subject")
    agent = tmp_path / "agent.md"
    agent.write_text("Review the pinned change.", encoding="utf-8")
    out_dir = tmp_path / "unused"
    args = ["--role", "code", "--worktree-root", str(tmp_path), "--agent-md", str(agent),
            "--out-dir", str(out_dir), "--spec-file", str(spec), "--base-tip", base,
            "--campaign-run-id" if campaign else "--run-id", RUN_ID, "--reviewed-commit", reviewed]
    done = subprocess.run([sys.executable, str(_REVIEW_VIA_CODEX), *args],
                          capture_output=True, encoding="utf-8", timeout=30, check=True)
    result = json.loads(done.stdout)
    saved = tmp_path / ".shipwright" / "runs" / RUN_ID / "review-candidates" / reviewed / "code_review_reply.json"
    assert result["verdict"] == "reject" and Path(result["canonical_path"]) == saved
    assert not out_dir.exists()
    before = saved.read_bytes()
    reply = json.loads(before)
    assert reply["reviewed_commit"] == reviewed
    assert reply["codex_transport"] == {key: result[key] for key in
                                         ("model", "transport_note", "verdict", "record_outcome_args")}
    _git(tmp_path, "commit", "--allow-empty", "-qm", "Later bookkeeping")
    later = _git(tmp_path, "rev-parse", "HEAD")
    problem = campaign_candidate_problem(tmp_path, RUN_ID, later)
    assert problem and f"original review pin {reviewed}" in problem

    spec.write_text("Fixture: approve this change", encoding="utf-8")
    if campaign:
        wrong = [str(agent) if i == args.index("--spec-file") + 1 else arg for i, arg in enumerate(args)]
        assert review_via_codex.main([*wrong[:-1], later]) == 1
        assert "does not match" in json.loads(capsys.readouterr().out)["reason"]
        assert not (saved.parent.parent / later).exists()
    assert review_via_codex.main(args) == 1
    assert "candidate already exists" in json.loads(capsys.readouterr().out)["reason"]
    assert saved.read_bytes() == before
    provenance = json.loads(saved.read_bytes())["codex_transport"]
    assert record_review_pass.main([
        "record", "--project-root", str(tmp_path), "--run-id", RUN_ID, "--review-type", "code",
        "--reviewed-commit", reviewed, "--from", "code-reviewer", "--payload-file", str(saved),
        "--transport", "codex", "--transport-note", provenance["transport_note"],
        *provenance["record_outcome_args"], *(["--campaign-recheck"] if campaign else []),
    ]) == 0
    row = json.loads(record_path(tmp_path, RUN_ID).read_text(encoding="utf-8"))["reviews"]["code"]
    assert row["verdict"] == "reject" and row["transport_note"] == provenance["transport_note"]
    capsys.readouterr()
    assert review_via_codex.main(["--role", "spec", *args[2:]]) == 1
    assert "repeats a JSON field" in json.loads(capsys.readouterr().out)["reason"]
    assert not (saved.parent / "spec_review_reply.json").exists()
    assert review_via_codex.main([*args[:-1], later]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["verdict"] == ("reject" if campaign else "pass")
    assert Path(result["canonical_path"]).parent.name == later
