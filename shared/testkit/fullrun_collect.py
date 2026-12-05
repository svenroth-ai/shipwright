"""Full-run harness, collect command: the evidence of one run, a golden-format trace and the human diff against the replay.

Changelog case, moved from the external harness (``fullrun_report.collect`` and ``cmd_collect``). Inputs: ``<out>/run.json``
(from build), the scratch, and a model transcript (``claude -p --output-format stream-json`` JSONL), a subagent's
``final.txt`` or ``<out>/dry_steps.json`` (the replay stand-in). Outputs under ``<out>/collected/``: ``trace.json``,
``evidence.json``, ``commands.json``, ``diff.md``. Standard library + the repo testkit.
"""

from __future__ import annotations

import difflib
import importlib
import json
import shutil
from pathlib import Path

from fullrun_classify import model_commands, parse_transcript, synth_steps
from fullrun_diff import write_diff
from fullrun_evidence import evidence
from fullrun_tree import load


def collect(out: Path, run: dict, s, golden, transcript: Path | None) -> None:
    gt = importlib.import_module("golden_trace")
    core = importlib.import_module("golden.scenario_core")
    ss = importlib.import_module("golden.scenario_support")
    (out / "collected").mkdir(exist_ok=True)
    transcript = transcript or (out / "transcript.jsonl" if (out / "transcript.jsonl").is_file() else None)
    cmds, questions = [], []
    if any((out / n).exists() for n in ("dry_steps.json", "dry.started")) and (transcript or (out / "final.txt").is_file()):
        raise SystemExit(f"{out} holds a dry replay and model evidence: the scratch is mixed, build a new run")
    if transcript:
        source = "model"
        tr = parse_transcript(transcript)
        cmds, questions = model_commands(tr), tr["questions"]
        steps = synth_steps(cmds, questions, gt)
        (out / "collected" / "commands.json").write_text(json.dumps(cmds, indent=2, ensure_ascii=False), encoding="utf-8")
    elif (out / "final.txt").is_file():  # an Agent-tool subagent: its final text is all there is besides the evidence
        source = "subagent"
        final = (out / "final.txt").read_text(encoding="utf-8", errors="replace")
        questions = [ln.strip() for ln in final.splitlines() if ln.strip().startswith("OPERATOR-")]
        reported = [ln.strip()[4:].strip() for ln in final.splitlines() if ln.strip().startswith("CMD:")]
        cmds = model_commands({"calls": [{"tool": "Bash", "input": {"command": c}, "exit": 0, "output_head": ""} for c in reported]})
        steps = synth_steps(cmds, questions, gt)
        (out / "collected" / "commands.json").write_text(json.dumps(cmds, indent=2, ensure_ascii=False), encoding="utf-8")
    elif (out / "dry_steps.json").is_file():
        source = "dry"
        steps = [gt.StepResult(d["step"], d["exit_code"], d["output"])
                 for d in json.loads((out / "dry_steps.json").read_text(encoding="utf-8"))]
    else:
        raise SystemExit("nothing to collect: no transcript, no final.txt and no dry_steps.json")
    if run.get("dispatch"):  # S13: the master applies the phase result with the gate on, as the replay does
        applied = ss.apply_phase(s, run["dispatch"], ["CHANGELOG.md"])
        (out / "collected" / "applied.json").write_text(json.dumps(applied, indent=2), encoding="utf-8")
    trace = gt.collect(s, steps, files=core.FILES, judgement_globs=(*core.JUDGEMENT, *run["judgement"]),
                       literals=dict(run["literals"]), whitelist=core.WHITELIST)
    text = gt.dumps(trace)
    (out / "collected" / "trace.json").write_text(text, encoding="utf-8")
    ev = evidence(out, run, s, ss)
    (out / "collected" / "evidence.json").write_text(json.dumps(ev, indent=2, ensure_ascii=False), encoding="utf-8")
    if ev["changelog"] is not None:
        shutil.copyfile(s.repo / "CHANGELOG.md", out / "collected" / "CHANGELOG.md")
    replay_path = Path(golden.__path__[0]) / run["replay_trace"]
    replay_text = replay_path.read_bytes().decode("utf-8")
    replay = json.loads(replay_text)
    write_diff(out, run, replay, trace, ev, cmds, questions, source, s)
    committed = replay_text.replace("\r\n", "\n")
    differs = source == "dry" and committed != text
    if source == "dry":
        print("dry trace " + ("differs from the committed replay trace" if differs else "IDENTICAL to the committed replay trace"))
    if differs:
        print("\n".join(list(difflib.unified_diff(committed.splitlines(), text.splitlines(), "committed", "dry", n=1, lineterm=""))[:60]))
    print(f"collected -> {out / 'collected'}")
    if differs:  # after the evidence is written: a dry replay that differs is a harness problem, not a model finding
        raise SystemExit(1)


def cmd_collect(a) -> None:
    out = Path(a.out).resolve()
    run, s, golden, _ = load(out)
    collect(out, run, s, golden, Path(a.transcript) if a.transcript else None)
