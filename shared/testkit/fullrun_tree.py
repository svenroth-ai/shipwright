"""Full-run harness, tree part: where a run lives, the exported repository tree, and the golden scenario modules.

Moved from the maintainer's external harness (``runscenario.py``, stop 3 of the changelog pilot) into the shared testkit.
The changelog case is unchanged: the scenario modules are imported FROM THE EXPORTED TREE (``git archive`` of the repo at HEAD,
read-only), never from the live checkout. Two things differ from the original, both because the file no longer sits in a
harness folder of its own: the exported trees and the per-run directories live under ``WORK_ROOT`` (override with
``SHIPWRIGHT_FULLRUN_HOME``), and the default repository is the one this file belongs to. Standard library + the repo testkit.
"""

from __future__ import annotations

import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK_ROOT = Path(os.environ.get("SHIPWRIGHT_FULLRUN_HOME") or Path.home() / "shipwright-fullrun").expanduser().resolve()
DEFAULT_REPO = HERE.parents[1]
MODULES = ("scenarios_release", "scenarios_version", "scenarios_rerun", "scenarios_assets", "scenarios_branches",
           "scenarios_modes", "scenarios_refusals")


def repo_roots(repo: Path) -> list[Path]:
    """The work tree of ``repo`` and, for a linked worktree, the main checkout that holds it."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")}  # -C must decide
    roots = []
    for args in (["--show-toplevel"], ["--path-format=absolute", "--git-common-dir"]):
        done = subprocess.run(["git", "-C", str(repo), "rev-parse", *args], capture_output=True, text=True, env=env)
        if done.returncode != 0:
            raise SystemExit(f"--repo {repo} is not a git work tree: {done.stderr.strip()[-200:]}")
        roots.append(Path(done.stdout.strip()).resolve())
    return [roots[0], roots[1].parent]


def refuse_inside_repo(path: Path, repo: Path, what: str) -> None:
    """Exported trees and run directories hold nested git repositories: never inside the repository (or its main checkout)."""
    resolved = Path(path).resolve()
    for root in repo_roots(repo):
        if resolved.is_relative_to(root):
            raise SystemExit(f"{what} {resolved} is inside the repository {root}: a run holds nested git repositories, put it elsewhere")


def export_tree(repo: Path) -> tuple[Path, str]:
    refuse_inside_repo(WORK_ROOT, repo, "SHIPWRIGHT_FULLRUN_HOME")
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    tree = WORK_ROOT / f"t-{sha[:8]}"  # short: Windows MAX_PATH
    if not (tree / ".complete").is_file():
        if tree.exists():
            shutil.rmtree(tree)
        data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", sha, "--", "plugins", "shared", "scripts",
                               "pyproject.toml", "conftest.py"], capture_output=True, check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(tree, filter="data")
        (tree / ".complete").write_text(sha + "\n", encoding="utf-8")
    return tree, sha


def import_golden(tree: Path):
    sys.path[:0] = [str(tree / "shared" / "testkit"), str(tree / "plugins" / "shipwright-changelog" / "tests")]
    golden = importlib.import_module("golden")
    assert Path(golden.__file__).resolve().is_relative_to(tree), f"golden imported from {golden.__file__}, not {tree}"
    mods = {m: importlib.import_module(f"golden.{m}") for m in MODULES}
    return golden, mods


def all_scenarios(mods) -> dict:
    out = {}
    for name, mod in mods.items():
        for sid, sc in mod.SCENARIOS.items():
            out[sid] = (name, sc)
    return out


def warm_uv(tree: Path, tmp: Path) -> None:
    """conftest.py:_provision_uv plus the SessionStart hook's deps: one online resolve, the runs are UV_OFFLINE."""
    env = {k: v for k, v in os.environ.items() if k != "UV_OFFLINE"}
    tmp.mkdir(parents=True, exist_ok=True)
    for cmd in (["uv", "run", "--with", "pyyaml", "python", "-c", "import yaml"],
                ["uv", "run", "--no-project", "--with", "pyyaml", "--with", "jsonschema", "python", "-c", "import yaml, jsonschema"],
                ["uv", "run", str(tree / "shared" / "scripts" / "tools" / "publish_release_notes.py"), "--help"]):
        done = subprocess.run(cmd, env=env, cwd=str(tmp), capture_output=True, text=True, timeout=600)
        if done.returncode != 0:
            raise SystemExit(f"uv warm-up failed: {' '.join(cmd[:4])}: {done.stderr[-300:]}")


def load(out: Path):
    """The built run again: its run.json, the scratch handle, the golden package and the scenario modules."""
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    tree = Path(run["tree"])
    golden, mods = import_golden(tree)
    import release_scratch
    s = release_scratch.Scratch(root=Path(run["root"]), repo=Path(run["repo"]), origin=Path(run["origin"]),
                                stub_state=Path(run["stub_state"]), env=run["env"])
    return run, s, golden, mods
