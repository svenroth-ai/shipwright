"""Fixed byte ceiling for the always-loaded agent docs (campaign agent-docs, unit C2).

The docs every agent loads before it works (``conventions.md``, ``architecture.md``, ``decision_log_index.md``, the
constitution, root ``CLAUDE.md``) must fit one ``Read`` call. This module measures each against one byte ceiling and says
how much of an oversized doc a single read covers ("read K of N bytes"), so a caller declares the shortfall instead of
proceeding as if the whole doc was seen (the same promise ``lib.mandated_load_coverage`` makes for spec files, in lines).

Two values, two homes:

* the ceiling, the doc list and the default mode live in ``shared/config/conventions.json`` (section
  ``agent_doc_ceiling``), which ships to every project: the default there is **report only**;
* *blocking* is a per-project override, ``agent_doc_ceiling.blocking`` in the project's ``shipwright_iterate_config.json``
  (resolved through ``shipwright_paths``), which is project-owned and never shipped. A caller may also force a mode.

Stdlib only; reads sizes from disk (``stat``), never file content.
"""

from __future__ import annotations

import json
import stat
from pathlib import Path
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402

__all__ = ["CONFIG_FILE", "SECTION", "SHARED_PREFIX", "CeilingConfigError", "load_ceiling", "resolve_blocking", "measure"]

SECTION = "agent_doc_ceiling"
CONFIG_FILE = _sp.name("iterate_config")
#: A doc that ships with Shipwright itself (the constitution) is listed under this prefix and measured in the
#: Shipwright installation, not in the project: a customer project has no ``shared/`` folder.
SHARED_PREFIX = "{shared_root}/"
_SHARED_ROOT = Path(__file__).resolve().parents[2]


class CeilingConfigError(ValueError):
    """The shipped section or the project override is unreadable or has the wrong shape (never a silent default)."""


def load_ceiling(conventions_path: Path) -> dict:
    """The validated ``agent_doc_ceiling`` section: ``{max_bytes: int > 0, blocking: bool, docs: [str, ...]}``."""
    try:
        data = json.loads(Path(conventions_path).read_text(encoding="utf-8-sig"))
        section = data["sections"][SECTION]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CeilingConfigError(f"{conventions_path}: section {SECTION!r} is missing or unreadable ({exc})") from exc
    if not isinstance(section, dict):
        raise CeilingConfigError(f"{conventions_path}: section {SECTION!r} must be a JSON object, not {type(section).__name__}")
    max_bytes, blocking, docs = section.get("max_bytes"), section.get("blocking"), section.get("docs")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise CeilingConfigError(f"{SECTION}.max_bytes must be a positive integer, not {max_bytes!r}")
    if not isinstance(blocking, bool):
        raise CeilingConfigError(f"{SECTION}.blocking must be true or false, not {blocking!r}")
    if not isinstance(docs, list) or not docs or not all(isinstance(d, str) and d for d in docs):
        raise CeilingConfigError(f"{SECTION}.docs must be a non-empty list of project-relative paths")
    return {"max_bytes": max_bytes, "blocking": blocking, "docs": list(docs)}


def resolve_blocking(project_root: str | Path, default: bool, forced: bool | None = None) -> tuple[bool, str]:
    """``(blocking, where it came from)``: a forced mode, then the project's ``agent_doc_ceiling.blocking``, then ``default``."""
    if forced is not None:
        return forced, "flag"
    try:
        data = json.loads(_sp.path("iterate_config", Path(project_root)).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default, "default"
    except (OSError, ValueError, _sp.LayoutError) as exc:  # a layout fault (two copies, an unfinished move) fails closed with its own text
        raise CeilingConfigError(f"{CONFIG_FILE} is unreadable ({exc}); fix it or pass a mode flag") from exc
    if not isinstance(data, dict):
        raise CeilingConfigError(f"{CONFIG_FILE} must hold a JSON object, not {type(data).__name__}; fix it or pass a mode flag")
    block = data.get(SECTION)
    if block is None:
        return default, "default"
    if not isinstance(block, dict):
        raise CeilingConfigError(f"{CONFIG_FILE}: {SECTION} must be an object like {{\"blocking\": true}}, not {block!r}")
    if "blocking" not in block:
        return default, "default"
    if not isinstance(block["blocking"], bool):
        raise CeilingConfigError(f"{CONFIG_FILE}: {SECTION}.blocking must be true or false, not {block['blocking']!r}")
    return block["blocking"], CONFIG_FILE


def measure(project_root: str | Path, docs: list[str], max_bytes: int, shared_root: str | Path = _SHARED_ROOT) -> dict:
    """One row per doc (``{shared_root}/...`` entries resolve against ``shared_root``, the rest against ``project_root``): bytes, whether it exceeds ``max_bytes`` and, if so, the ``read K of N bytes`` shortfall.

    A missing doc is reported (``exists: false``), never an error: a project need not have every doc. A doc that cannot
    be measured carries ``error`` and ``exceeds: null`` (unknown, not fine): blocking mode fails on it, report-only shows it.
    Sizes are working-copy bytes (a Windows CRLF checkout is a few percent larger than a Linux one).
    """
    root = Path(project_root)
    rows: list[dict] = []
    for rel in docs:
        path = Path(shared_root) / rel[len(SHARED_PREFIX):] if rel.startswith(SHARED_PREFIX) else root / rel
        try:
            info = path.stat()
        except (FileNotFoundError, NotADirectoryError):
            rows.append({"path": rel, "exists": False})
            continue
        except OSError as exc:
            rows.append({"path": rel, "exists": True, "error": str(exc), "bytes": None, "max_bytes": max_bytes, "exceeds": None})
            continue
        if not stat.S_ISREG(info.st_mode):
            rows.append({"path": rel, "exists": True, "error": "not a regular file", "bytes": None, "max_bytes": max_bytes, "exceeds": None})
            continue
        size = info.st_size
        row = {"path": rel, "exists": True, "bytes": size, "max_bytes": max_bytes, "exceeds": size > max_bytes}
        if size > max_bytes:
            row["note"] = f"over the {max_bytes}-byte ceiling: read about {max_bytes} of {size} bytes of {path.as_posix() if rel.startswith(SHARED_PREFIX) else rel} - not fully read (the {max_bytes} is the ceiling, an estimate of one read, not a measurement)"
        rows.append(row)
    return {
        "files": rows,
        "any_exceeds": any(r.get("exceeds") is True for r in rows),
        "any_unmeasurable": any(r.get("exceeds") is None and r.get("exists") for r in rows),
    }
