"""Unit tests for feature_inferrer.infer_features_ast."""

from pathlib import Path

import pytest

from lib.feature_inferrer import infer_features_ast
from lib.stack_detector import detect_stack


def test_nextjs_app_router(nextjs_repo: Path) -> None:
    stack = detect_stack(nextjs_repo)
    features = infer_features_ast(nextjs_repo, stack)
    routes = {f["route"] for f in features}
    assert "/" in routes
    assert "/dashboard" in routes
    # (auth) is a route group, should not appear in route path
    assert "/login" in routes  # from src/app/(auth)/login/page.tsx
    # FR-IDs assigned sequentially
    fr_ids = [f["fr_id"] for f in features]
    assert all(fid.startswith("FR-01.") for fid in fr_ids)


def test_python_fastapi(python_cli: Path) -> None:
    stack = detect_stack(python_cli)
    features = infer_features_ast(python_cli, stack)
    routes = {f["route"] for f in features}
    assert "/health" in routes
    assert "/users" in routes


def test_empty_project(tmp_path: Path) -> None:
    stack = detect_stack(tmp_path)
    features = infer_features_ast(tmp_path, stack)
    assert features == []


@pytest.mark.covers("FR-01.13")
def test_python_route_scan_never_enters_excluded_dirs(tmp_path: Path, monkeypatch) -> None:
    """An excluded dir is pruned before the walk: one unreadable entry in it (a Windows path over
    260 chars in a stale ``.worktrees`` copy) must not crash the scan or hide the real routes."""
    import os

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    (tmp_path / "app.py").write_text(
        'from fastapi import FastAPI\napp = FastAPI()\n\n@app.get("/health")\ndef h():\n    return 1\n',
        encoding="utf-8",
    )
    stale = tmp_path / ".worktrees" / "old"
    stale.mkdir(parents=True)
    (stale / "other.py").write_text('@app.get("/stale")\ndef s():\n    return 1\n', encoding="utf-8")

    real_scandir = os.scandir

    entered: list[str] = []

    def guarded(path="."):
        if ".worktrees" in str(path):
            entered.append(str(path))
            raise FileNotFoundError(3, "The system cannot find the path specified", str(path))
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", guarded)
    stack = detect_stack(tmp_path)
    features = infer_features_ast(tmp_path, stack, {".worktrees"})
    routes = {f["route"] for f in features}
    assert "/health" in routes
    assert "/stale" not in routes
    assert entered == [], f"the walk entered an excluded dir: {entered}"
