"""Probe-driven ``.gitignore`` re-include for ``.shipwright/config/`` (root-files campaign, R1d-2).

The canonical block re-includes ``.shipwright/config/`` and, by name, the Shipwright ``.json``/``.yaml``
files and ``audit_config.json`` in it, so a project's own basename rule placed BEFORE the block
(``shipwright_*_config.json``, ``*.json``) cannot hide one. A rule placed AFTER the block wins: git takes
the last matching rule, and the moved or new file silently drops out of ``git add``.

The self-heal therefore asks git itself, never a pattern guess. Only in a repo that already has a file
under ``.shipwright/config/`` (the migrated layout; mirrors the events drops gate), it copies the merged
``.gitignore`` plus the repo's nested ignore files into a throw-away repo and runs
``git check-ignore --no-index -v`` on the post-move path of every moving file. A path hidden by a
WILDCARD rule gets an exact-name re-include appended after every rule, and only when a second probe
shows that works (git cannot re-include under an excluded parent). A path hidden by a rule naming that
very file is the project's deliberate choice: reported in ``still_ignored``, never overridden. Lines are
appended, never rewritten: a later revision adds lines, it does not edit earlier ones.

Mirror of :mod:`lib.events_gitignore` (issue 978, S7) for the event-log drops.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E401,E702,E402

CONFIG_DIR = ".shipwright/config"
#: Nested ignore sources a real ``git add`` honours besides the root file (copied into the probe).
_NESTED = (".shipwright/.gitignore", f"{CONFIG_DIR}/.gitignore")
#: Variables that make git ignore ``-C`` and act on another repo (see ``repo_root._GIT_DISCOVERY_OVERRIDES``).
_GIT_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")
_HEADER = "# Shipwright config files must stay trackable (R1d-2): re-include after a wildcard ignore rule"
_WILDCARDS = set("*?[")


def config_rels() -> tuple[str, ...]:
    """Post-move path of every moving file that lives in ``.shipwright/config/``."""
    rels = (_sp.new_rel(s.key) for s in _sp.SPECS.values())
    return tuple(r for r in rels if r and r.startswith(CONFIG_DIR + "/"))


def is_migrated(repo_root: Path | str) -> bool:
    """True when the repo already has a file under ``.shipwright/config/`` (only then is a heal due)."""
    d = Path(repo_root) / CONFIG_DIR
    return d.is_dir() and any(p.is_file() for p in d.iterdir())


def _git(cwd: str, *args: str, data: bytes | None = None) -> subprocess.CompletedProcess:
    # No operator config either: a machine's global excludes must not decide what a project commits.
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    no_excludes = "core.excludesFile=" + os.path.join(cwd, ".no-global-excludes")   # never created
    return subprocess.run(["git", "-C", cwd, "-c", no_excludes, *args], input=data, capture_output=True,
                          timeout=30, env=env)


def ignored_by(gitignore_text: str, rels: tuple[str, ...] | None = None,
               repo_root: Path | str | None = None) -> dict[str, str] | None:
    """``{path: matching pattern}`` for the paths of *rels* the rules ignore; ``None`` = git could not answer.

    Judged in a throw-away repo holding *gitignore_text* (plus *repo_root*'s nested ignore files and
    ``info/exclude``), so the answer is about the rules, never about what is tracked."""
    rels = config_rels() if rels is None else rels
    if not rels:
        return {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:  # an AV lock on cleanup must not raise
        try:
            if _git(tmp, "init", "-q").returncode != 0:
                return None
            Path(tmp, ".gitignore").write_text(gitignore_text, encoding="utf-8")
            if repo_root is not None:
                for rel in (*_NESTED, ".git/info/exclude"):
                    src = Path(repo_root, rel)
                    if rel.startswith(".git/"):
                        res = _git(str(repo_root), "rev-parse", "--git-path", "info/exclude")
                        src = Path(repo_root, res.stdout.decode("utf-8", "replace").strip()) if res.returncode == 0 else src
                    if src.is_file():
                        Path(tmp, rel).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(src, Path(tmp, rel))
            # -z both ways: NUL-separated bytes, so Windows text mode cannot append a CR to each path
            res = _git(tmp, "check-ignore", "--no-index", "-v", "-n", "-z", "--stdin",
                       data="\0".join(rels).encode("utf-8") + b"\0")
        except (OSError, subprocess.SubprocessError):
            return None
    if res.returncode not in (0, 1):
        return None
    f = res.stdout.decode("utf-8", "replace").split("\0")
    out: dict[str, str] = {}
    for source, _line, pattern, path in zip(f[0::4], f[1::4], f[2::4], f[3::4]):
        if source and not pattern.startswith("!"):     # -n lists non-matches with an empty source
            out[path] = pattern
    return out


def _deliberate(rel: str, pattern: str) -> bool:
    """A rule naming that very file (no wildcard): the project chose to ignore it."""
    return not (_WILDCARDS & set(pattern)) and pattern.strip("/").split("/")[-1] == rel.rsplit("/", 1)[-1]


def apply_config_reinclude(text: str, repo_root: Path | str | None = None) -> tuple[str, list[str], list[str]]:
    """``(new_text, added_lines, still_ignored)`` for a merged ``.gitignore`` text.

    ``added_lines`` holds exact-name re-includes for paths hidden by a wildcard rule, appended only when
    they work; ``still_ignored`` names what stays hidden (a deliberate rule, an excluded parent, or git
    failing the check after the first probe found something) so the caller can warn."""
    hidden = ignored_by(text, repo_root=repo_root)
    if not hidden:
        return text, [], []
    fixable = [r for r, pat in hidden.items() if not _deliberate(r, pat)]
    kept = sorted(r for r in hidden if r not in fixable)
    if not fixable:
        return text, [], kept
    lines = [f"!/{CONFIG_DIR}/"] + [f"!/{r}" for r in fixable]
    sep = "" if not text or text.endswith("\n") else "\n"
    healed = text + sep + _HEADER + "\n" + "\n".join(lines) + "\n"
    still = ignored_by(healed, repo_root=repo_root)
    if still is None:
        return text, [], sorted(hidden)
    if any(r in still for r in fixable):
        return text, [], sorted(hidden)
    return healed, lines, kept
