"""Shared fixtures for the campaign Stop-guard tests (FR-01.28/AC100).

Fixture-based: a temporary main root with a campaign worktree, a lock, a
``loop_state.json`` and a run pointer. No model, no PR, no permission change.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib import campaign_stop_guard as csg  # noqa: E402

SESSION = "sess-camp"
RUN = "iterate-2026-12-05-campaign-demo"


#: the environment of the record tool in a test: the session that owns the seeded lock
TOOL_ENV = {**os.environ, "SHIPWRIGHT_SESSION_ID": SESSION}


def _seed(tmp_path: Path, units: list[dict], *, owner: str = SESSION, finalized: bool = False) -> Path:
    main = tmp_path / "main"
    wt = main / ".worktrees" / "campaign-demo"
    (wt / ".shipwright").mkdir(parents=True)
    (wt / ".shipwright" / "campaign_session.lock.json").write_text(
        json.dumps({"session_id": owner, "last_touch": datetime.now(timezone.utc).timestamp()}), "utf-8")
    (wt / ".shipwright" / "loop_state.json").write_text(
        json.dumps({"loop_id": "L", "kind": "sub_iterate", "units": units, **({"finalized": True} if finalized else {})}), "utf-8")
    ptr = main / ".shipwright" / "iterate_active"
    ptr.mkdir(parents=True)
    (ptr / f"{SESSION}.json").write_text(json.dumps({
        "run_id": RUN, "slug": "campaign-demo", "branch": "iterate/campaign-demo",
        "worktree_path": str(wt), "main_root": str(main), "session_id": SESSION,
        "created_at": datetime.now(timezone.utc).isoformat()}), "utf-8")
    return main


def _transcript(tmp_path: Path, tools: int = 1) -> Path:
    lines = [json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Bash", "input": {}}]}}) for _ in range(tools)]
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return path


def _stop(main: Path, tmp_path: Path, *, tools: int = 1, bg: list | None = None,
          session: str = SESSION) -> dict | None:
    payload = {"session_id": session, "transcript_path": str(_transcript(tmp_path, tools)),
               "background_tasks": bg or []}
    return csg.run(payload, cwd=main)


def _unit(uid: str, status: str, **kw) -> dict:
    return {"id": uid, "status": status, **kw}


def _codes(main: Path) -> list[str]:
    log = main / ".shipwright" / "runtime" / "campaign-stop-guard" / "campaign-demo.log.jsonl"
    return [json.loads(ln)["reason_code"] for ln in log.read_text("utf-8").splitlines()]
