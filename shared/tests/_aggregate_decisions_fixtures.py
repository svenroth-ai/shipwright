"""Shared helpers for the aggregate_decisions test modules (drop writer + decision-log paths)."""

from __future__ import annotations

from tools.write_decision_drop import write_decision_drop


def _drop(tmp_path, run_id, **over):
    fields = dict(
        run_id=run_id,
        section=f"Iterate — change: {run_id}",
        title=f"Title {run_id}",
        context="ctx",
        decision="dec",
        consequences="cons",
        supersedes="none",
        kind="decision",
    )
    fields.update(over)
    return write_decision_drop(tmp_path, **fields)


def _log(tmp_path):
    return tmp_path / ".shipwright" / "agent_docs" / "decision_log.md"


def _seed_log(tmp_path, content):
    log = _log(tmp_path)
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(content, encoding="utf-8")
