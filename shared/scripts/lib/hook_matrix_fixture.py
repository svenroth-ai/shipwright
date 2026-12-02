"""Project fixtures and the violation rules of the hook matrix (root-files campaign R1e-1, BRIEF 14.6).

Two fixtures, both committed git repos (a hook that reads git history, resolves the main root or checks
the worktree must take its real path, not the "not a repo" bail-out):

* ``legacy``: every moving file at its root name (today's layout; the schema test's project and the
  control run of the matrix).
* ``migrated``: the R3 state, built from THIS tree's resolver: the stub from ``shipwright_pointer.render``
  at the root ``shipwright_run_config.json``, every moving file at its new place, the event log at the
  root (it does not move). R3 moves everything in one release (14.7), so a half-migrated fixture is not
  the state 14.6 asks about.

``violations`` compares a snapshot before and after one hook run in the migrated fixture (files, the git
index and HEAD). The matrix proves NO HARM in that state on the input it gives (one per tool, in the idle
project and in each state of ``hook_matrix_states``: a running iterate, an armed gate, a slash command, a
review transcript); it does not prove a feature still works.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import yaml as _yaml  # a project dependency: a moved YAML file is always parse-checked, never skipped

_PARSE_ERRORS = (ValueError, _yaml.YAMLError)

import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; import shipwright_layout as _lay; import shipwright_pointer as _ptr; import hook_matrix as _hm; _a and _sys.path.remove(_p)  # noqa: E401,E702,E402

LEGACY, MIGRATED = "legacy", "migrated"
#: Prefix of a finding that is reported, never counted (an old plugin's traceback).
NOTE = "note: "
#: Prefix of a finding that means the matrix could not judge the hook (an infra failure, never clean).
INFRA = "hook could not start: "
#: The flip release the fixture's stub names (any SemVer; old hooks never read it).
STUB_VERSION = "0.99.0"
RUN_CONFIG = {"run_id": "run-hook-matrix", "current_step": "iterate", "completed_steps": [],
              "status": "complete", "profile": "test"}
#: Runtime state, not config: seeding it would make preview hooks believe a dev server runs.
_UNSEEDED = frozenset({"dev_server"})
assert _lay._FIX, "shipwright_layout._FIX is empty: the LayoutError rule would match nothing useful"
_LAYOUT_RE = re.compile(r"LayoutError|\b(?:%s)\b" % "|".join(map(re.escape, _lay._FIX)))
_TRACEBACK = "Traceback (most recent call last)"
_GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "matrix", "GIT_AUTHOR_EMAIL": "m@example.invalid",
            "GIT_COMMITTER_NAME": "matrix", "GIT_COMMITTER_EMAIL": "m@example.invalid"}


def moving_keys() -> tuple[str, ...]:
    return tuple(_sp.keys_of(moves=True))


def _content(key: str) -> bytes:
    if key == "run_config":
        return json.dumps(RUN_CONFIG).encode()
    return b"{}\n"  # valid JSON and valid YAML: every reader takes its "present but empty" path


def _git(root: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | _GIT_ENV
    return subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.hooksPath=", "-c",
                           "commit.gpgsign=false", *args], cwd=root, env=env, capture_output=True, check=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def _at_root(root: Path, key: str) -> Path:
    """The file's ROOT (legacy) place, never a lookup: the fixture builds that layout and the stub on purpose."""
    legacy = _sp.legacy_rel(key)
    return root / legacy


def build(root: Path, layout: str) -> bytes | None:
    """Seed *root* in *layout* and commit it; returns the stub bytes (migrated) or None (legacy)."""
    root.mkdir(parents=True, exist_ok=True)
    (root / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "app.py").write_text("x = 0\n", encoding="utf-8")
    _at_root(root, "events").write_bytes(b"")
    stub = None
    for key in moving_keys():
        if key in _UNSEEDED:
            continue
        rel = _sp.new_rel(key) if layout == MIGRATED else _sp.legacy_rel(key)
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(_content(key))
    if layout == MIGRATED:
        stub = _ptr.render(STUB_VERSION)
        _at_root(root, "run_config").write_bytes(stub)
        (root / ".gitattributes").write_text("shipwright_run_config.json text eol=lf\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", f"hook matrix fixture ({layout})")
    return stub


def copy_fixture(template: Path, dest: Path, state=None) -> Path:
    """A fresh per-case copy of a built template (git repo included), with *state* applied (hook_matrix_states)."""
    shutil.copytree(template, dest)
    if state:
        state.build(dest)
    return dest


_GIT_STATE = "<git index and HEAD>"


def snapshot(root: Path) -> dict[str, str]:
    """``{posix relative path: sha256}`` of every file outside ``.git``, plus the git index and HEAD (a hook
    that stages or commits a root name changes no file a plain walk sees)."""
    out = {}
    for p in root.rglob("*"):
        if p.is_file() and ".git" not in p.relative_to(root).parts[:1]:
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    state = _git(root, "ls-files", "-s") + _git(root, "rev-parse", "HEAD")
    out[_GIT_STATE] = hashlib.sha256(state.encode()).hexdigest()
    return out


def allowed_root_extras() -> frozenset[str]:
    """Root names a hook may create in the migrated layout: the registry's data-file locks (old
    writers keep the root lock through the dual-lock window, 4.7.2) and the event-log lock."""
    locks = {s.lock for s in _sp.SPECS.values() if s.lock}
    return frozenset(locks)


def _payloads(stdout: str) -> list:
    """The JSON objects a hook printed: the whole stdout as one document (pretty-printed), else per line."""
    try:
        return [json.loads(stdout)] if stdout.strip() else []
    except ValueError:
        pass
    out = []
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def _blocks(stdout: str) -> list[str]:
    out = []
    for payload in _payloads(stdout):
        if isinstance(payload, dict):
            if payload.get("decision") == "block":
                out.append("decision: block")
            hso = payload.get("hookSpecificOutput")
            if isinstance(hso, dict) and hso.get("permissionDecision") == "deny":
                out.append("permissionDecision: deny")
            if payload.get("continue") is False:  # stops the whole session, not one tool call
                out.append("continue: false")
    return out


def blocking(run) -> list[str]:
    """How a run stops the session: exit 2, a JSON block, deny or ``continue: false`` (empty: it does not)."""
    found = ["exit 2"] if run.returncode == 2 else []
    return found + _blocks(run.stdout)


def migrated_only_blocks(run, control) -> list[str]:
    """The ways *run* (migrated) stops the session that *control* (legacy layout, same hook, same input)
    does not block at all: a guard that blocks this input in both layouts (by any mechanism) is doing its
    job, not reacting to the move."""
    return [] if blocking(control) else blocking(run)


def _parses(data: bytes, rel: str) -> bool:
    if _ptr.classify(data).kind != _ptr.NOT_STUB:
        return False
    try:
        text = data.decode("utf-8-sig")
        if rel.endswith(".json"):
            json.loads(text)
        elif rel.endswith((".yaml", ".yml")):
            _yaml.safe_load(text)
    except _PARSE_ERRORS:
        return False
    return True


def violations(run, root: Path, before: dict[str, str], stub: bytes, *, head: bool = True) -> list[str]:
    """Every harm one hook run did to the migrated fixture in *root* (empty: none). *head* also flags an
    uncaught traceback, a bug in current code; for an old plugin version it is only a NOTE."""
    found: list[str] = []
    if run.launch_error:
        return [INFRA + run.launch_error]
    if run.returncode is None:
        found.append("timed out (process tree killed)")
    after = snapshot(root)
    stub_rel = _sp.legacy_rel("run_config")
    if stub_rel not in after:
        found.append("the root stub was deleted")
    elif (root / stub_rel).read_bytes() != stub:
        found.append("the root stub was rewritten")
    extras = allowed_root_extras()
    if after.pop(_GIT_STATE) != before.get(_GIT_STATE):
        found.append("the git index or HEAD changed")
    temps = set()
    for key in moving_keys():
        legacy = _sp.legacy_rel(key)
        if key != "run_config" and legacy in after:
            found.append(f"second copy: {legacy} appeared at the root")
        temps |= set(_sp.spec(key).fixed_tmp)
        for tmp in _sp.spec(key).fixed_tmp:
            if tmp in after and tmp not in before:
                found.append(f"temp residue: {tmp} left at the root")
        new = _sp.new_rel(key)
        if key in _UNSEEDED:
            continue
        if new not in after:
            found.append(f"{new} was deleted")
        elif after[new] != before.get(new) and not _parses((root / new).read_bytes(), new):
            found.append(f"{new} no longer parses (or holds a stub)")
    for rel in sorted(set(after) - set(before)):
        if "/" not in rel and rel.startswith("shipwright_") and rel not in extras | temps and rel != stub_rel:
            if _sp.key_for_basename(rel) is None:
                found.append(f"unknown root file {rel} appeared")
    texts = [run.stdout, run.stderr]
    for rel, digest in after.items():
        if before.get(rel) != digest:
            texts.append((root / rel).read_text(encoding="utf-8", errors="replace"))
    if any(_LAYOUT_RE.search(t) for t in texts):
        found.append("a LayoutError was raised (output or a written file names one)")
    if head and _TRACEBACK in run.stderr:
        found.append("uncaught traceback on stderr")
    return found


def _failed(run) -> bool:
    """A run that ended badly without blocking: an uncaught traceback or an exit other than 0 and 2."""
    return _TRACEBACK in run.stderr or run.returncode not in (0, 2, None)


def _failure(run) -> str:
    """How a run failed, comparable across the two fixtures (no paths): the exception type of the last
    traceback, else the exit code."""
    if _TRACEBACK in run.stderr:
        tail = [ln for ln in run.stderr.split(_TRACEBACK)[-1].splitlines() if ln and not ln[0].isspace()]
        return "traceback " + (tail[-1].split(":")[0] if tail else "?")
    return f"exit {run.returncode}"


def _control(case, plugins_root: Path, templates: dict, workdir: Path, timeout: int, state=None):
    """The same hook and input in the legacy layout (one retry on a timeout); None if it cannot finish."""
    for attempt in (1, 2):
        control = _hm.run_hook(case, plugins_root, copy_fixture(templates[LEGACY][0], workdir / f"legacy-{attempt}", state),
                               timeout=timeout, state=state)
        if control.launch_error:
            return None
        if control.returncode is not None:
            return control
    return None


def build_templates(base: Path) -> dict[str, tuple[Path, bytes | None]]:
    """Both fixtures, built once and copied per case: ``{layout: (template dir, stub bytes or None)}``."""
    return {layout: (base / layout, build(base / layout, layout)) for layout in (LEGACY, MIGRATED)}


def check_case(case, plugins_root: Path, templates: dict, workdir: Path, *, head: bool = True,
               timeout: int | None = None, state=None) -> list[str]:
    """Run *case* in a fresh migrated copy and return its violations. A timeout is retried once on a fresh
    copy (load, not layout, is the usual cause). A block, or a failure (traceback, exit other than 0/2), is
    re-run in the legacy layout and counts only if it appears in the migrated run alone; at HEAD a traceback
    is a violation either way, for an old version one that also happens in the legacy layout is a NOTE."""
    template, stub = templates[MIGRATED]
    for attempt in (1, 2):
        root = copy_fixture(template, workdir / f"migrated-{attempt}", state)
        before = snapshot(root)
        cwd = state.workdir(root) if state else root
        before_cwd = snapshot(cwd) if cwd != root else None
        run = _hm.run_hook(case, plugins_root, root, timeout=timeout or _hm.TIMEOUT_SECONDS, state=state)
        if run.returncode is not None or attempt == 2:
            break
    found = violations(run, root, before, stub, head=head)
    if before_cwd is not None:  # the hook worked in a linked worktree: harm there counts the same (R1e-2b)
        found += [f for f in violations(run, cwd, before_cwd, stub, head=head) if f not in found]
    if run.launch_error or not (blocking(run) or _failed(run)):
        return found
    control = _control(case, plugins_root, templates, workdir, timeout or _hm.TIMEOUT_SECONDS, state)
    if control is None:
        return found + [INFRA + "the legacy-layout control run could not finish, so the run is unjudged"]
    found += [f"blocks only in the migrated layout ({b})" for b in migrated_only_blocks(run, control)]
    if _failed(run) and (not _failed(control) or _failure(run) != _failure(control)):
        found.append(f"fails only in the migrated layout ({_failure(run)})")
    elif not head and _TRACEBACK in run.stderr:
        found.append(NOTE + "uncaught traceback on stderr (in the legacy layout too)")
    return found
