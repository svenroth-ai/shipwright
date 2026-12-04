"""Full (model) runs of the shipwright-changelog skill against the golden scenarios' scratch projects.

    uv run shared/testkit/runscenario.py list
    uv run shared/testkit/runscenario.py build   <scenario-id> --out DIR [--layout legacy|drops] [--repo PATH]
    uv run shared/testkit/runscenario.py launch  --out DIR                          # DISABLED: the model step is an Opus subagent
    uv run shared/testkit/runscenario.py collect --out DIR [--transcript FILE]      # evidence + golden-format trace + diff vs replay

The build, collect and report parts of the stop-3 harness, moved into the shared testkit (campaign dfp-generator, G10a);
the modules are ``fullrun_*.py`` next to this file. The generic scenario loader, the ``dry`` command (replay as a stand-in
model) and the operator procedure are G10b. Exported trees live under ``SHIPWRIGHT_FULLRUN_HOME``
(default ``~/shipwright-fullrun``); a run directory (``--out``) is yours: outside the repository, no whitespace in the path.
Standard library + the repo testkit only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fullrun_build import cmd_build
from fullrun_collect import cmd_collect
from fullrun_tree import DEFAULT_REPO, all_scenarios, export_tree, import_golden


def cmd_launch(a) -> None:
    """DISABLED (operator decision 2026-11-22): no headless claude -p with bypassPermissions. Model runs are Opus
    subagents given <out>/prompt-sub.md."""
    raise SystemExit("launch is disabled: give <out>/prompt-sub.md to an Opus subagent instead")


def cmd_list(a) -> None:
    tree, _ = export_tree(Path(a.repo))
    _, mods = import_golden(tree)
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
    l_ = sub.add_parser("launch")
    l_.add_argument("--out", required=True)
    l_.add_argument("--model", default="opus")  # launch only refuses; the flags stay so old command lines still parse
    l_.add_argument("--timeout", type=int, default=3600)
    c = sub.add_parser("collect")
    c.add_argument("--out", required=True)
    c.add_argument("--transcript")
    ls = sub.add_parser("list")
    ls.add_argument("--repo", default=str(DEFAULT_REPO))
    a = p.parse_args(argv)
    {"build": cmd_build, "launch": cmd_launch, "collect": cmd_collect, "list": cmd_list}[a.cmd](a)


if __name__ == "__main__":
    main(sys.argv[1:])
