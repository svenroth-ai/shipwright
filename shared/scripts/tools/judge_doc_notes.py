# /// script
# requires-python = ">=3.11"
# dependencies = ["openai>=1.0.0", "jsonschema>=4.0"]
# ///
"""Have independent reviewers decide the waiting doc notes; the release applies what they agree on.

    judge_doc_notes.py --project-root . [--json] [--budget-seconds 330] [--status]

Run by ``release.py aggregate`` when notes wait. It writes answers into the notes' routing records only
(``lib/note_panel.py``); it edits no document. Off switch: ``SHIPWRIGHT_NOTE_PANEL=off`` or
``{"doc_note_panel": {"enabled": false}}`` in the project's iterate config; ``"external": false`` there keeps the
note texts away from outside models. ``--status`` only says whether it is switched on (``{"enabled": ...}``) and asks
nobody. Exit 0 = ran (or switched off),
1 = it could not run, 2 = usage. The release goes on whatever the code is.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import note_panel  # noqa: E402
from lib.doc_bullets import visible  # noqa: E402
from lib.env import load_shipwright_env  # noqa: E402
from lib.external_review_config import _deep_merge, load_review_config  # noqa: E402
from lib.note_panel_voices import roster  # noqa: E402
from lib.shipwright_paths import LayoutError  # noqa: E402
from lib.shipwright_paths import path as project_path  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402


def project_config(root: Path) -> dict:
    """The review config, never losing the project's opt-out: the shared loader drops a file with a byte order mark or
    a typo and answers with the defaults. Here the mark is accepted, and a file nobody can read keeps the notes inside."""
    config = load_review_config(project_root=root)
    path = project_path("iterate_config", root)
    if not path.exists():
        return config
    try:
        own = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        own = None
    return _deep_merge(config, own if isinstance(own, dict) else {"doc_note_panel": {"external": False}})


def switched_off(config: dict) -> bool:
    section = config.get("doc_note_panel")
    return (os.environ.get("SHIPWRIGHT_NOTE_PANEL", "").strip().lower() == "off"
            or (isinstance(section, dict) and section.get("enabled") is False))


def run(project_root: Path | str, *, budget: float = note_panel.BUDGET_SECONDS) -> dict:
    root = Path(project_root).resolve()
    config = project_config(root)
    if switched_off(config):
        return {"enabled": False}
    load_shipwright_env(root)
    voices, external = roster(config)
    summary = note_panel.judge(root, voices, external=external, budget=budget)
    summary["problems"] = [visible(p) for p in dict.fromkeys(summary["problems"])]
    return {"enabled": True, **summary}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--project-root", default=".")
    p.add_argument("--json", action="store_true")
    p.add_argument("--budget-seconds", type=float, default=note_panel.BUDGET_SECONDS)
    p.add_argument("--status", action="store_true")
    a = p.parse_args(argv)
    ensure_utf8_stdout()
    try:
        if a.status:
            print(json.dumps({"enabled": not switched_off(project_config(Path(a.project_root).resolve()))}))
            return 0
        out = run(a.project_root, budget=a.budget_seconds)
    except LayoutError as exc:  # two copies of a settings file: nobody is asked, the message is the fix
        print(f"ERROR: the doc note reviewers did not run: {visible(exc)}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - reported, never raised into a release
        print(f"ERROR: the doc note reviewers could not run: {visible(exc)}", file=sys.stderr)
        return 1
    if a.json or not out["enabled"]:
        print(json.dumps(out))
    else:
        print(f"reviewers {', '.join(out['voices'])}: {len(out['ruled'])} rule(s), {len(out['removed'])} removed, "
              f"{len(out['operator'])} for the operator, {len(out['undecided'])} undecided, {len(out['skipped'])} skipped")
        for problem in out["problems"]:
            print(f"- {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
