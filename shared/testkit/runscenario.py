"""Full (model) runs of a converted plugin's skill against its golden scenarios' scratch projects.

    uv run shared/testkit/runscenario.py list
    uv run shared/testkit/runscenario.py build   <scenario-id> --out DIR [--layout legacy|drops] [--repo PATH]
                                                 [--plugin NAME] [--definition FILE]
    uv run shared/testkit/runscenario.py dry     --out DIR                          # replay driver as a stand-in model (no model)
    uv run shared/testkit/runscenario.py launch  --out DIR                          # DISABLED: the model step is an Opus subagent
    uv run shared/testkit/runscenario.py collect --out DIR [--transcript FILE]      # evidence + golden-format trace + diff vs replay

The build, collect and report parts of the stop-3 harness, moved into the shared testkit (campaign dfp-generator, G10a);
the modules are ``fullrun_*.py`` next to this file. G10b: the plugin and its scenario modules come from its conversion
definition (``fullrun_definition``; ``--plugin`` defaults to the changelog pilot), ``dry`` replays a built run without a model
(``fullrun_dry``), and ``docs/harness-model-runs.md`` is the operator procedure. Exported trees live under ``SHIPWRIGHT_FULLRUN_HOME``
(default ``~/shipwright-fullrun``); a run directory (``--out``) is yours: outside the repository, no whitespace in the path.
Standard library + the repo testkit only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fullrun_build import cmd_build
from fullrun_collect import cmd_collect
from fullrun_definition import all_scenarios, import_golden, resolve
from fullrun_dry import cmd_dry
from fullrun_tree import DEFAULT_REPO, export_tree


def cmd_launch(a) -> None:
    """DISABLED (operator decision 2026-11-22): no headless claude -p with bypassPermissions. Model runs are Opus
    subagents given <out>/prompt-sub.md."""
    raise SystemExit("launch is disabled: give <out>/prompt-sub.md to an Opus subagent instead")


def cmd_list(a) -> None:
    tree, _ = export_tree(Path(a.repo))
    _, mods = import_golden(tree, resolve(tree, a.plugin, a.definition))
    for sid, (mod, sc) in all_scenarios(mods).items():
        print(f"{mod:20s} {sid:6s} layouts={','.join(sc.layouts)}")


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("scenario")
    b.add_argument("--out", required=True)
    b.add_argument("--layout")
    b.add_argument("--repo", default=str(DEFAULT_REPO))
    ls = sub.add_parser("list")
    for each in (b, ls):
        each.add_argument("--plugin", help="default: the changelog pilot, or the plugin the --definition file names")
        each.add_argument("--definition")
    l_ = sub.add_parser("launch")
    l_.add_argument("--out", required=True)
    l_.add_argument("--model", default="opus")  # launch only refuses; the flags stay so old command lines still parse
    l_.add_argument("--timeout", type=int, default=3600)
    c = sub.add_parser("collect")
    c.add_argument("--out", required=True)
    c.add_argument("--transcript")
    ls.add_argument("--repo", default=str(DEFAULT_REPO))
    sub.add_parser("dry").add_argument("--out", required=True)
    a = p.parse_args(argv)
    {"build": cmd_build, "launch": cmd_launch, "dry": cmd_dry, "collect": cmd_collect, "list": cmd_list}[a.cmd](a)


if __name__ == "__main__":
    main(sys.argv[1:])
