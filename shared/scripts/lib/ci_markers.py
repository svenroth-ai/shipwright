"""Pytest marker expressions for the CI test groups (iterate-2026-11-29-ci-parallel-groups).

Two questions the plan step must answer from the code, never from a hand-written claim:

* which tests a root's NORMAL run deselects (`addopts_marker`: the `-m` its own pytest
  config carries, read the way pytest would - the last `-m` wins - and refused when the
  config has a shape this parser cannot read, so an unknown shape fails closed);
* whether a slow lane runs exactly those tests (`complements`: for every true/false
  assignment of the markers named, exactly one of the two expressions selects the test).

Pure stdlib.
"""

from __future__ import annotations

import configparser
import itertools
import re
import shlex
import tomllib
from pathlib import Path

_TOKEN = re.compile(r"\s*(\(|\)|[A-Za-z_][A-Za-z0-9_]*)")
_KEYWORDS = {"and", "or", "not"}
#: addopts flags that deselect tests by something other than a marker - not derivable here
_OTHER_SELECTORS = ("-k", "--ignore", "--ignore-glob", "--deselect")


class MarkerError(ValueError):
    """A marker expression or pytest config this module cannot reason about."""


def _names(expr: str) -> tuple[list[str], str]:
    pos, names, out = 0, [], []
    while pos < len(expr.rstrip()):
        m = _TOKEN.match(expr, pos)
        if not m:
            raise MarkerError(f"unsupported marker expression: {expr!r}")
        tok = m.group(1)
        if tok not in _KEYWORDS and tok not in "()":
            names.append(tok)
            tok = f"_m[{tok!r}]"
        out.append(tok)
        pos = m.end()
    return names, " ".join(out)


def complements(gating: str, lane: str) -> bool:
    """True when every test is selected by exactly one of the two expressions."""
    g_names, g_code = _names(gating)
    l_names, l_code = _names(lane)
    names = sorted(set(g_names) | set(l_names))
    for values in itertools.product((False, True), repeat=len(names)):
        env = {"_m": dict(zip(names, values))}
        if eval(g_code, {"__builtins__": {}}, env) == eval(l_code, {"__builtins__": {}}, env):  # nosec B307 - validated tokens only
            return False
    return True


def _ini_addopts(cwd: Path) -> object:
    """addopts from the config pytest would pick in `cwd` (pytest.ini > pyproject > tox > setup.cfg)."""
    if (cwd / "pytest.ini").is_file():
        raise MarkerError(f"{cwd / 'pytest.ini'}: pytest.ini is not read here - use pyproject.toml")
    pyproject = cwd / "pyproject.toml"
    if pyproject.is_file():
        ini = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool", {}).get("pytest", {})
        if "ini_options" in ini:
            return ini["ini_options"].get("addopts", "")
    for name, section in (("tox.ini", "pytest"), ("setup.cfg", "tool:pytest")):
        if (cwd / name).is_file():
            cp = configparser.ConfigParser()
            cp.read(cwd / name, encoding="utf-8")
            if cp.has_section(section):
                raise MarkerError(f"{cwd / name}: [{section}] is not read here - use pyproject.toml")
    return ""


def addopts_marker(cwd: Path) -> str | None:
    """The -m a root's own pytest config adds (the last one wins, as in pytest); None = none."""
    raw = _ini_addopts(Path(cwd))
    if isinstance(raw, list) and all(isinstance(a, str) for a in raw):
        args = list(raw)
    elif isinstance(raw, str):
        args = shlex.split(raw)
    else:
        raise MarkerError(f"{cwd}: addopts has an unreadable shape {raw!r}")
    marker = None
    for i, arg in enumerate(args):
        if arg.split("=", 1)[0] in _OTHER_SELECTORS or (arg.startswith("-k") and arg != "-k"):
            raise MarkerError(f"{cwd}: addopts deselects with {arg!r}; CI cannot tell which tests that leaves out")
        if arg == "-m":
            if i + 1 >= len(args):
                raise MarkerError(f"{cwd}: addopts ends in a bare -m")
            marker = args[i + 1]
        elif arg.startswith("-m") and not arg.startswith("--"):
            marker = arg[2:].lstrip("=")
    return marker


def lane_problems(slow_lane: dict[str, str], lane_exempt: dict[str, dict],
                  gating: dict[str, str | None]) -> list[str]:
    """Each slow lane must be the EXACT complement of its root's normal run (`gating`), and each
    exemption must name exactly what that run deselects - checked at every plan, never trusted."""
    out = []
    for root, lane in sorted(slow_lane.items()):
        g = gating.get(root)
        if not g or not complements(g, lane):
            out.append(f"slow_lane[{root}] = '{lane}' is not the exact complement of its normal run's "
                       f"'{g}' - some tests would run twice or nowhere")
    for root, ex in sorted(lane_exempt.items()):
        if gating.get(root) != ex["deselects"]:
            out.append(f"lane_exempt[{root}] covers '{ex['deselects']}' but its normal run deselects "
                       f"'{gating.get(root)}'")
    return out
