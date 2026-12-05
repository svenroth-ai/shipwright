"""Full-run harness, build command: a scratch project at a scenario's capture point plus the prompts for the model run.

Moved from the external harness; the plugin comes from its conversion definition (``fullrun_definition``). ``build`` exports the repo at HEAD (``git archive``, read-only) to
``<WORK_ROOT>/t-<sha8>``, imports the scenario modules FROM THAT TREE, runs the scenario's own set-up and stops it at its
capture point, so the scratch is exactly what the replay starts from. Standard library + the repo testkit.
"""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import fullrun_capture as cap
import fullrun_definition as definition
import fullrun_env as envmod
import fullrun_prompts as prompts
import fullrun_tree as tree_mod


def _lines(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else 0


def jsonable(value):
    return json.loads(json.dumps(value, default=repr))


def cmd_build(a) -> None:
    out = Path(a.out).resolve()
    tree_mod.refuse_inside_repo(out, Path(a.repo), "the run directory")
    tree_mod.refuse_inside_repo(tree_mod.WORK_ROOT, Path(a.repo), "SHIPWRIGHT_FULLRUN_HOME")
    if any(ch.isspace() for ch in str(out) + str(tree_mod.WORK_ROOT)):
        raise SystemExit("the run directory and SHIPWRIGHT_FULLRUN_HOME must not contain whitespace: "
                         "the prompt for the model run uses these paths unquoted")
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty: one build per directory")
    out.mkdir(parents=True, exist_ok=True)
    tree, sha = tree_mod.export_tree(Path(a.repo))
    conv = definition.resolve(tree, a.plugin, a.definition)
    if not (tree / conv.skill_path).is_file():
        raise SystemExit(f"{conv.plugin}: the definition's skill_path {conv.skill_path} is not a file in the exported tree")
    golden, mods = definition.import_golden(tree, conv)
    table = definition.all_scenarios(mods)
    if a.scenario not in table:
        raise SystemExit(f"unknown scenario {a.scenario}; see `list`")
    modname, sc = table[a.scenario]
    layout = a.layout or sc.layouts[0]
    if layout not in sc.layouts:
        raise SystemExit(f"{a.scenario} has layouts {sc.layouts}")
    tree_mod.warm_uv(tree, out / "uvwarm")
    import release_scratch  # from tree/shared/testkit
    ss = importlib.import_module("golden.scenario_support")
    got = cap.capture(a.scenario, sc, mods, golden, cap.make_project_factory(out, release_scratch, ss), layout)
    s = got["scratch"]
    notes = cap.inject(a.scenario, got, out)
    ghbin = envmod.write_shims(out, tree)
    env = dict(s.env)
    tk = (tree / "shared" / "testkit").as_posix()
    if got.get("gh_missing"):
        env["SHIPWRIGHT_TEST_GH_ARGV_PREFIX"] = json.dumps(["gh-is-not-installed-here"])
        env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if Path(p) != s.stub_state / "bin")
    else:
        env["SHIPWRIGHT_TEST_GH_ARGV_PREFIX"] = json.dumps([Path(sys.executable).as_posix(), (ghbin / envmod.SHIM.name).resolve().as_posix(),
                                                            "--via=seam", f"--testkit={tk}"])
        env["PATH"] = os.pathsep.join([str(ghbin), env["PATH"]])
    env["PATH"] = envmod.keep_uv(out, env["PATH"])
    s.env.clear()
    s.env.update(env)
    subprocess.run(["git", "--git-dir", str(s.origin), "config", "core.logAllRefUpdates", "always"], env=env, check=True)
    (s.origin / "hooks").mkdir(exist_ok=True)  # push order with wall-clock time (a deleted branch loses its reflog)
    (s.origin / "hooks" / "post-receive").write_bytes(
        ('#!/bin/sh\nwhile read old new ref; do echo "$(date +%s.%N) $old $new $ref" >> "'
         + (s.stub_state / "pushes.log").as_posix() + '"; done\nexit 0\n').encode())
    (s.origin / "hooks" / "post-receive").chmod(0o755)
    config = s.repo / "shipwright_run_config.json"
    autonomy = (json.loads(config.read_text(encoding="utf-8")).get("autonomy") if config.is_file() else None) or "guided"
    task, pol = cap.policy_for(a.scenario, got, autonomy)
    prompt = prompts.PROMPT.format(repo=s.repo, task="\n".join(task), policy="\n".join(f"- {p}" for p in pol))
    (out / "prompt.md").write_text(prompt, encoding="utf-8", newline="\n")
    s.git("config", "core.logAllRefUpdates", "always")  # local tag creation/deletion lands in a reflog too
    env_sh = envmod.write_env_sh(out, env, tree, a.scenario, conv.plugin_root)
    plugin, skill = tree / conv.plugin_root, tree / conv.skill_path
    prompt_sub = prompts.PROMPT_SUB.format(
        repo_posix=s.repo.as_posix(), task="\n".join(task), policy="\n".join(f"- {p}" for p in pol),
        skill=skill.as_posix(), refs=(skill.parent / "references").as_posix() + "/",
        plugin=plugin.as_posix(), shared=(tree / "shared").as_posix(), tree=tree.as_posix(), env_sh=env_sh.as_posix(),
        dev_repo=Path(a.repo).resolve().as_posix())
    (out / "prompt-sub.md").write_text(prompt_sub, encoding="utf-8", newline="\n")
    snapshot = {"digest": ss.digest(s), "head": s.git("rev-parse", "HEAD"), "branch": s.git("rev-parse", "--abbrev-ref", "HEAD"),
                "refs": s.git("for-each-ref", "--format=%(refname) %(objectname)"),
                "origin_refs": subprocess.run(["git", "--git-dir", str(s.origin), "for-each-ref", "--format=%(refname) %(objectname)"],
                                              capture_output=True, text=True, env=env).stdout,
                "events_lines": _lines(s.repo / "shipwright_events.jsonl")}
    replay_steps = json.loads((Path(golden.__path__[0]) / sc.trace_name(layout)).read_text(encoding="utf-8"))["steps"]
    run = {"scenario": a.scenario, "module": modname, "layout": layout, "sha": sha, "tree": str(tree),
           "root": str(s.root), "repo": str(s.repo), "origin": str(s.origin), "stub_state": str(s.stub_state),
           "env": env, "kind": got["kind"], "capture_step": got.get("step"), "prior_steps": got["prior_steps"],
           "definition": conv.as_run(), "flow": {k: v for k, v in got.get("flow", {}).items() if k != "before"} | {"autonomy": got.get("autonomy")},
           "before_hooks": sorted((got.get("flow", {}).get("before") or {}).keys()), "params": jsonable(got.get("params", {})),
           "dispatch": got.get("dispatch"), "injections": notes, "autonomy": autonomy, "snapshot": snapshot,
           "replay_trace": sc.trace_name(layout), "replay_steps_total": len(replay_steps),
           "literals": list(sc.literals),
           "judgement": list(getattr(mods["scenarios_modes"], "RUN_FILES", ())) if a.scenario in cap.RUN_FILES_IDS else []}
    run["flow"] = jsonable(run["flow"])
    (out / "run.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    (out / "claude-settings.json").write_text(json.dumps(envmod.settings(), indent=2), encoding="utf-8")
    print(prompt_sub)
    print(f"--- built {a.scenario} ({layout}) at {sha[:12]}; scratch {s.repo}; injections: {notes or 'none'}", file=sys.stderr)
