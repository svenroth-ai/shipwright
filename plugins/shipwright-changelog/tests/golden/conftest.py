"""Fixtures and constants of the changelog golden-trace tests (harness: ``shared/testkit``).

Scenarios (unit P2b) and the promise tests (P2p) get a scratch project here and drive it
through the per-step driver interface of ``golden_trace`` - never through a module path or a
``SKILL.md`` block. The replay driver (today's prose) and, later, the CLI driver implement it.
"""

from __future__ import annotations

import inspect
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
GOLDEN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "shared" / "testkit"))

import release_scratch  # noqa: E402

# The steps of today's release flow, in prose order. A driver implements a subset; the replay
# driver all of them, a CLI driver the steps it moved (P3: prepare, aggregate; P4: sync,
# commit-and-tag, record-event, close-phase), through ``golden_trace.CompositeDriver``.
STEPS = (
    "prepare",         # A-D, Step 0-3: banner, mode, setup script, history, commit types, version
    "aggregate",       # Step 4 (the dry run) and Step 5 (the real run after Accept, P8a F2): render the section, number the ADRs
    "preview",         # Step 5: the dry run's result, accept, cancel or edit
    "fold-events",     # Step 5.3
    "sync",            # Step 5.4: published package manifests
    "evidence",        # Step 5.5: the compliance evidence documents
    "commit-and-tag",  # Step 6
    "push-branch",     # Step 7: the head is pushed right before the PR is opened (P8a F3, D7)
    "open-pr",         # Step 7: the release pull request
    "record-event",    # Step 7: the changelog event, before the merge
    "merge-pr",        # Step 7: autonomous and unattended only
    "push-tags",       # Step 7
    "release-page",    # Step 7: best-effort release page
    "close-phase",     # the phase-complete block
)

LOCK_PATH = GOLDEN_DIR / "golden.lock.json"
DELTAS_PATH = GOLDEN_DIR / "approved_deltas.json"


@pytest.fixture(params=["legacy", "drops"])
def events_layout(request) -> str:
    """Scenarios pin the event layout and run under both (brief, start condition 3)."""
    return request.param


# The built template of each shape, at most once per pytest process (an xdist worker is a process of its own, with its own
# basetemp): a module-level cache reached through the builtin ``tmp_path_factory``, so the test modules that re-export
# ``make_scratch``/``make_project`` need no new fixture name. Tests only ever get copies (``release_scratch.copy_scratch``).
_TEMPLATES: dict[tuple, release_scratch.Scratch] = {}


def _template(factory: pytest.TempPathFactory, scaffolded: bool, kwargs: dict) -> release_scratch.Scratch:
    """The shape is the resolved ``build_scratch`` arguments (a default given explicitly is the same shape) plus
    ``scaffolded`` and today's UTC date (the minimal project dates its ``v0.1.0`` release today). Cached only once built."""
    shape = inspect.signature(release_scratch.build_scratch).bind(None, **kwargs)
    shape.apply_defaults()
    key = (str(factory.getbasetemp()), datetime.now(timezone.utc).date().isoformat(), scaffolded,
           tuple(sorted((k, v) for k, v in shape.arguments.items() if k != "root")))
    if key not in _TEMPLATES:
        template = release_scratch.build_scratch(factory.mktemp("tpl"), **kwargs)
        if scaffolded:
            from . import scenario_support as support

            support.scaffold(template)
        _TEMPLATES[key] = template
    return _TEMPLATES[key]


@pytest.fixture
def make_scratch(tmp_path, tmp_path_factory):
    """``make_scratch(tagged=True, default_branch="main", events_layout=None)`` -> a new scratch project: a fresh copy
    of the template of that shape, never shared with another test. ``scaffolded=True`` is ``make_project``'s shape."""
    count = 0

    def build(*, scaffolded: bool = False, **kwargs):
        nonlocal count
        count += 1
        return release_scratch.copy_scratch(_template(tmp_path_factory, scaffolded, kwargs), tmp_path / f"scratch{count}")

    return build


@pytest.fixture
def scratch(make_scratch):
    return make_scratch()


_DEAD_PROXY = "http://127.0.0.1:9"


_TOOLS = REPO_ROOT / "shared" / "scripts" / "tools"
# One probe per uv environment a release step resolves offline, in the shape the step runs it: the evidence step's
# audit (refresh_compliance_docs: ``--with pyyaml``), the compliance regeneration (finalize_iterate: ``--project``), the page.
UV_PROBES = (["uv", "run", "--with", "pyyaml", "python", "-c", "import yaml"],
             ["uv", "run", "--with", "pyyaml", str(_TOOLS / "audit_compliance_lifecycle.py"), "--help"],
             ["uv", "run", str(_TOOLS / "publish_release_notes.py"), "--help"],
             ["uv", "run", "--project", str(REPO_ROOT / "plugins" / "shipwright-compliance"), "python", "-c", "pass"])


def _uv_cache_dir(env: dict[str, str], cwd: Path) -> Path | str:
    """The cache directory uv uses under ``env`` (resolved), or the problem as text."""
    try:
        where = subprocess.run(["uv", "cache", "dir"], env=env, cwd=str(cwd), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"uv cache dir: {exc}"
    if where.returncode != 0 or not where.stdout.strip():
        return f"uv cache dir: exit {where.returncode}: {where.stderr.strip()[-200:]}"
    return Path(where.stdout.strip()).resolve()


def _provision_uv(tmp: Path) -> str | None:
    """One online resolve per probe fills uv's cache; the scenarios then run with ``UV_OFFLINE=1`` (as
    ``test_release_offline_proof``). The probes run in the scenarios' own environment (``release_scratch.build_env``), so
    they fill the cache the scenarios read; the parent's cache directory is created first, because ``build_env`` passes
    it on only when it exists (otherwise each scratch would get an empty cache in its own empty home; trg-15f0cc94).
    The interpreter is assumed to be one uv finds outside the scratch home (CI's setup-python, a system Python): a
    uv-managed Python downloaded here would land in the probe's own empty home."""
    parent = _uv_cache_dir({k: v for k, v in os.environ.items() if k != "UV_OFFLINE"}, tmp)
    if not isinstance(parent, Path):
        return parent
    parent.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in release_scratch.build_env(tmp / "stub").items() if k != "UV_OFFLINE"}
    scratch = _uv_cache_dir(env, tmp)
    if not isinstance(scratch, Path):
        return scratch
    if scratch != parent:  # e.g. a platform where build_env's guess of uv's default differs: warming would fill another cache
        return f"the scenario environment uses uv cache {scratch}, not the parent's {parent}"
    for cmd in UV_PROBES:
        try:
            done = subprocess.run(cmd, env=env, cwd=str(tmp), capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"{cmd[:3]}: {exc}"
        if done.returncode != 0:
            return f"{' '.join(cmd[:4])}: {done.stderr.strip()[-200:]}"
    return None


@pytest.fixture(scope="session")
def warm_uv(tmp_path_factory) -> None:
    problem = _provision_uv(tmp_path_factory.mktemp("uvwarm"))
    if problem:
        if os.environ.get("CI", "").lower() in ("true", "1"):
            raise AssertionError(f"the scenarios need uv's cache warm: {problem}")  # never a silent skip in CI
        pytest.skip(f"uv could not provision the scenario dependencies: {problem}")


@pytest.fixture
def make_project(make_scratch, warm_uv):
    """``make_project(tagged=True, default_branch="main", events_layout="drops")``: a scaffolded scratch project.

    The scenario environment adds ``UV_OFFLINE=1`` and a dead proxy (nothing may reach the network) and the
    condensation fixture model (``ok``), which ``create_github_release`` only accepts together with the ``gh`` seam.
    """
    def build(events_layout: str = "drops", **kwargs):
        scratch = make_scratch(events_layout=events_layout, scaffolded=True, **kwargs)  # scenario_support.scaffold's commit is in the template
        scratch.env.update(UV_OFFLINE="1", HTTP_PROXY=_DEAD_PROXY, HTTPS_PROXY=_DEAD_PROXY, http_proxy=_DEAD_PROXY,
                           https_proxy=_DEAD_PROXY, SHIPWRIGHT_TEST_CONDENSE_FIXTURE_MODEL="ok")
        return scratch

    return build
