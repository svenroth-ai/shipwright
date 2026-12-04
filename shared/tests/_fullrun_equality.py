"""Inputs and computations for the full-run harness equality tests (campaign dfp-generator, G10a).

``compute_*`` run one responsibility of the harness (build, collect, report) over the fixed inputs in
``fixtures/fullrun/inputs.json`` through ``api``, a namespace of the harness functions. The expected values in
``fixtures/fullrun/expected.json`` were produced by running the same computations through the ORIGINAL external harness
(``runscenario.py`` and ``fullrun_report.py`` of the stop-3 run) once; the tests run them through the moved modules.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "fullrun"


def inputs() -> dict:
    return json.loads((FIXTURES / "inputs.json").read_text(encoding="utf-8"))


def norm(value):
    return json.loads(json.dumps(value, default=repr))


class FakeScratch:
    """Just what the harness reads of a scratch project: paths, env, the gh-stub readers and a recording git."""

    def __init__(self, root: Path, state: dict | None = None):
        self.root = root
        self.repo, self.origin, self.stub_state = root / "repo", root / "origin.git", root / "stub"
        for d in (self.repo, self.origin, self.stub_state):
            d.mkdir(parents=True, exist_ok=True)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "XDG_CONFIG_HOME": str(root / "xdg"), "HOME": str(root)}
        self.state = state or {}
        self.calls: list = []

    def git(self, *args):
        self.calls.append(list(args))
        return ""

    def gh_argv_log(self):
        return self.state.get("gh_argv", [])

    def gh_state(self):
        return self.state.get("gh_state", {})


def _real_git(s: FakeScratch) -> None:
    for target in (["init", "-q", str(s.repo)], ["init", "-q", "--bare", str(s.origin)]):
        subprocess.run(["git", *target], env=s.env, check=True, capture_output=True)


def _plain(text: str, work: Path) -> str:
    return text.replace(work.as_posix(), "<work>").replace(str(work), "<work>")


def compute_build(api, work: Path) -> dict:
    inp, res = inputs(), {}
    res["policy"] = [norm(api.policy_for(c["sid"], copy.deepcopy(c["got"]), c["autonomy"])) for c in inp["policy"]]
    res["inject"] = []
    for i, case in enumerate(inp["inject"]):
        s, out = FakeScratch(work / f"inj{i}"), work / f"inj{i}" / "out"
        out.mkdir()
        got = {**copy.deepcopy(case["got"]), "scratch": s}
        notes = api.inject(case["sid"], got, out)
        files = {p.relative_to(s.root).as_posix(): p.read_bytes().decode("utf-8")
                 for p in sorted(s.root.rglob("*")) if p.is_file() and p.parent.name == "hooks"}
        res["inject"].append({"notes": notes, "gh_missing": got.get("gh_missing"), "files": files,
                              "git": [[_plain(a, s.root) for a in c] for c in s.calls]})
    env = dict(inp["env"]["run_env"], PATH=os.pathsep.join(inp["env"]["run_env"]["PATH"]))
    (work / "envout").mkdir()
    path = api.write_env_sh(work / "envout", env, Path("/work/t-abc"), inp["env"]["scenario"], "plugins/shipwright-changelog")
    res["env_sh"] = path.read_bytes().decode("utf-8")
    (work / "shimout").mkdir()
    ghbin = api.write_shims(work / "shimout", Path("/work/t-abc"))
    exe, shim = sys.executable, api.shim_path
    res["shims"] = {p.name: p.read_bytes().decode("utf-8").replace(Path(exe).as_posix(), "<py>").replace(exe, "<py>")
                    .replace(Path(shim).as_posix(), "<shim>").replace(str(shim), "<shim>")
                    .replace((ghbin / "gh_model_shim.py").resolve().as_posix(), "<shim>").replace(str((ghbin / "gh_model_shim.py").resolve()), "<shim>") for p in sorted(ghbin.iterdir()) if p.name in ("gh", "gh.cmd")}
    p = inp["prompt"]
    pol = {k: p[k] for k in ("repo", "task", "policy")}
    res["prompt"] = api.PROMPT.format(**pol)
    res["prompt_sub"] = api.PROMPT_SUB.format(repo_posix=p["repo"], task=p["task"], policy=p["policy"], skill=p["skill"],
                                              refs=p["refs"], plugin=p["plugin"], shared=p["shared"], tree=p["tree"], env_sh=p["env_sh"],
                                              dev_repo="C:/01_Development/shipwright")  # the original ignores it: its text is this literal
    for name, content in (("with", inp["settings"]), ("without", None)):
        home = work / f"home-{name}"
        (home / ".claude").mkdir(parents=True)
        if content is not None:
            (home / ".claude" / "settings.json").write_text(json.dumps(content), encoding="utf-8")
        with mock.patch.object(Path, "home", return_value=home):
            res[f"settings_{name}"] = api.settings()
    return res


def _transcript_file(inp: dict, work: Path) -> Path:
    path = work / "transcript.jsonl"
    path.write_text("\n".join(x if isinstance(x, str) else json.dumps(x) for x in inp["transcript"]) + "\n", encoding="utf-8")
    return path


def _steps(steps) -> list:
    return [[s.step, s.exit_code, s.output] for s in steps]


def compute_collect(api, work: Path) -> dict:
    import golden_trace as gt
    inp, res = inputs(), {}
    res["classify"] = [norm(api.classify(c)) for c in inp["classify"]]
    tr = api.parse_transcript(_transcript_file(inp, work))
    cmds = api.model_commands(tr)
    res["transcript"], res["commands"] = norm(tr), norm(cmds)
    res["steps"] = norm(_steps(api.synth_steps(cmds, tr["questions"], gt)))
    final = inp["final_txt"]
    questions = [ln.strip() for ln in final.splitlines() if ln.strip().startswith("OPERATOR-")]
    reported = [ln.strip()[4:].strip() for ln in final.splitlines() if ln.strip().startswith("CMD:")]
    sub = api.model_commands({"calls": [{"tool": "Bash", "input": {"command": c}, "exit": 0, "output_head": ""} for c in reported]})
    res["subagent_commands"] = norm(sub)
    res["subagent_steps"] = norm(_steps(api.synth_steps(sub, questions, gt)))
    return res


def compute_report(api, work: Path) -> dict:
    inp, res = inputs(), {}
    s = FakeScratch(work / "diffscratch")
    _real_git(s)
    res["diff"] = {}
    for source in ("subagent", "model"):
        out = work / f"out-{source}"
        (out / "collected").mkdir(parents=True)
        text = api.write_diff(out, {**inp["run"], "prior_steps": list(inp["run"]["prior_steps"])}, inp["replay"], inp["model"],
                              inp["diff_ev"], inp["diff_cmds"], inp["diff_questions"], source, s)
        res["diff"][source] = {"text": text, "file": (out / "collected" / "diff.md").read_text(encoding="utf-8")}
    res["improvisations"] = api.evidence_improvisations(inp["run"], inp["replay"], inp["model"], inp["diff_ev"], s)
    res["timeline"], res["order_flags"] = api.timeline(inp["diff_ev"]), api.order_flags(inp["diff_ev"])
    e = inp["evidence"]
    es = FakeScratch(work / "evscratch", {"gh_argv": e["gh_argv"], "gh_state": e["gh_state"]})
    _real_git(es)
    (es.repo / "CHANGELOG.md").write_text(e["changelog"], encoding="utf-8")
    (es.repo / "shipwright_events.jsonl").write_text("\n".join(e["events_lines"]) + "\n", encoding="utf-8")
    (es.stub_state / "pushes.log").write_text(e["pushes_log"], encoding="utf-8")
    (es.stub_state / "timed_gh.jsonl").write_text("\n".join(json.dumps(g) for g in e["timed_gh"]) + "\n", encoding="utf-8")
    out = work / "evout"
    out.mkdir()
    (out / "run.json").write_text("{}", encoding="utf-8")
    os.utime(out / "run.json", (1000.0, 1000.0))
    ss = SimpleNamespace(digest=lambda _s: e["after"])
    res["evidence"] = norm(api.evidence(out, {"snapshot": e["snapshot"]}, es, ss))
    base = work / "aggbase"
    for name, case in inp["agg"].items():
        d = base / "r" / name
        (d / "collected").mkdir(parents=True)
        (d / "collected" / "diff.md").write_text(case["diff"], encoding="utf-8")
        if case["final"] is not None:
            (d / "final.txt").write_text(case["final"], encoding="utf-8")
    res["agg"] = api.summarize(str(base / "r"))
    return res
