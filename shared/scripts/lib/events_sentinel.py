"""Layout sentinel: fail closed on an event-log layout this plugin does not understand (issue 978, S7).

Mixed versions (DESIGN section 6): a plugin from step 2 on knows ``SUPPORTED_LAYOUTS``. When a repo
declares anything else (``events_layout`` in ``shipwright_sync_config.json`` set by a LATER plugin
generation) this plugin must neither write events nor produce release evidence: ``events_layout()``
alone would read the unknown value as ``legacy`` and silently write the wrong layout. Two refusals:

* unknown layout declaration -> :class:`UnsupportedEventsLayout` ("update the plugin");
* legacy write while drop files exist and the key is ABSENT -> :class:`UnsupportedEventsLayout`: the
  repo defaults to ``legacy`` yet already holds ``.shipwright/events/drops/*.jsonl`` -- a config that lost its
  key must not split the log. An EXPLICIT ``events_layout: legacy`` is a deliberate rollback (the folds
  set it, and may leave unfoldable corrupt drops behind) and is honoured, never a lockout.

Both are no-ops on a repo without drop files and with ``legacy``/``drops``/absent (the default). The
declaration is read raw with the TEST-ONLY env override deliberately ignored: the sentinel judges what
is committed, not what a harness forces.

Stdlib only; safe to flat-load (no package-relative imports).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402

SUPPORTED_LAYOUTS = ("legacy", "drops")
SYNC_CONFIG = _sp.name("sync_config")
DROPS_DIR = ".shipwright/events/drops"
UPDATE_HINT = "Update the Shipwright plugins to a version that supports this layout."
#: Where the event folders lived before they moved under ``.shipwright/events/`` (old root name -> new name).
#: A repo that still has one of these at its root is refused outright: no compatibility reader (decided).
MOVED_FOLDERS = {
    "shipwright_events.d": ".shipwright/events/drops",
    "shipwright_events.archive": ".shipwright/events/archive",
    "shipwright_events.quarantine": ".shipwright/events/quarantine",
}


class UnsupportedEventsLayout(RuntimeError):
    """The repo's event layout is one this plugin must not write or produce evidence for."""


_SAID: set[str] = set()


def _say(exc: Exception) -> None:  # a faulty sync config is said once per process (R1e-2); writes are refused in require_writable_layout
    if str(exc) not in _SAID:
        _SAID.add(str(exc))
        print(f"[shipwright:events] {exc}", file=_sys.stderr)


def declared_layout(project_root: Path | str) -> object:
    """The raw ``events_layout`` value (``None`` = absent, unreadable or not an object)."""
    try:
        cfg = json.loads((_sp.path("sync_config", Path(project_root))).read_text(encoding="utf-8-sig"))
    except _sp.LayoutError as exc:  # two copies: nothing declared that anyone can trust, said once (R1e-2)
        _say(exc)
        return None
    except (OSError, ValueError):
        return None
    return cfg.get("events_layout") if isinstance(cfg, dict) else None


def unsupported_layout(project_root: Path | str) -> str | None:
    """The unsupported declared value as text, or ``None`` when absent / supported."""
    try:
        cfg = json.loads((_sp.path("sync_config", Path(project_root))).read_text(encoding="utf-8-sig"))
    except _sp.LayoutError as exc:
        _say(exc)
        return None
    except (OSError, ValueError):
        return None
    if not isinstance(cfg, dict) or "events_layout" not in cfg:
        return None
    value = cfg["events_layout"]  # an explicit JSON null is a declaration too, and an unknown one
    return None if isinstance(value, str) and value in SUPPORTED_LAYOUTS else repr(value)


def drops_present(project_root: Path | str) -> bool:
    """True when the drops folder holds at least one ``*.jsonl`` file."""
    folder = Path(project_root) / DROPS_DIR
    try:
        return any(p.suffix == ".jsonl" for p in folder.iterdir())
    except OSError:
        return False


OS_JUNK_NAMES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})  # mirrors events_log (this module is flat-loaded)


def old_event_folders(project_root: Path | str) -> list[str]:
    """Old root-level event folders that still hold something (a real directory; OS junk alone does not count)."""
    root = Path(project_root)
    found = []
    for old in MOVED_FOLDERS:
        if (root / old).is_dir() and not (root / old).is_symlink():
            try:
                if any(p.name not in OS_JUNK_NAMES for p in (root / old).iterdir()):
                    found.append(old)
            except OSError:
                found.append(old)
    return found


def moved_folders_message(old: list[str]) -> str:
    """The refusal text: what moved, and the exact commands that fix it (run once at the repo root)."""
    cmds = " && ".join(f"git mv {o} {MOVED_FOLDERS[o]}" for o in old)
    return (f"the event folders moved under .shipwright/events/ (found at the repo root: {', '.join(old)}). "
            "Move them once with the migration tool: uv run "
            "<shipwright>/shared/scripts/tools/migrate_events_folder.py --project-root . "
            "(it moves file by file, so it also works when the new folder already exists or holds untracked files), "
            f"then commit. Never use a plain mv/cp -r for this. By hand, ONLY when .shipwright/events/ does not exist yet (otherwise git nests the folder "
            f"inside the new one and the events are never read): mkdir -p .shipwright/events && {cmds}. "
            "Nothing is read from or written to the old location. If you just moved them and they came back, a Shipwright "
            "plugin that predates the move wrote them: update the plugins (and restart open sessions) first.")


def layout_fault(project_root: Path | str) -> str | None:
    """The fix text when the sync config is in two places (or half moved), else ``None``: drops-only tools never guess ``legacy``."""
    try:
        _sp.path("sync_config", Path(project_root))
    except _sp.LayoutError as exc:
        return str(exc)
    return None


def require_writable_layout(project_root: Path | str, effective_layout: str) -> None:
    """Raise unless an event may be written under ``effective_layout`` (what ``events_layout()`` answered)."""
    old = old_event_folders(project_root)
    if old:
        raise UnsupportedEventsLayout(moved_folders_message(old))
    try:
        _sp.path("sync_config", Path(project_root))
    except _sp.LayoutError as exc:  # the declared layout is unknowable: appending to a guessed one could split the log (R1e-2)
        raise UnsupportedEventsLayout(str(exc)) from exc
    bad = unsupported_layout(project_root)
    if bad is not None:
        raise UnsupportedEventsLayout(
            f"events_layout {bad} is not supported by this plugin (supported: "
            f"{', '.join(SUPPORTED_LAYOUTS)}); refusing to write events. {UPDATE_HINT}")
    if effective_layout == "legacy" and declared_layout(project_root) is None and drops_present(project_root):
        raise UnsupportedEventsLayout(
            f"{DROPS_DIR}/ holds drop files but shipwright_sync_config.json has no events_layout key; "
            "refusing to append to shipwright_events.jsonl (it would split the log). Set events_layout "
            "to drops (or, for a deliberate rollback, to legacy).")


def evidence_refusal(project_root: Path | str, producer: str) -> dict | None:
    """A refusal record for a release-evidence producer, or ``None`` when it may run."""
    old = old_event_folders(project_root)
    if old:
        return {"status": "refused_events_folder_moved", "producer": producer, "old_folders": old,
                "error": f"{producer} will not produce release evidence: {moved_folders_message(old)}"}
    try:
        _sp.path("sync_config", Path(project_root))
    except _sp.LayoutError as exc:  # unverifiable is never a pass: no evidence from a guessed layout (R1e-2)
        return {"status": "refused_layout_error", "producer": producer, "error": f"{producer} will not produce release evidence: {exc}"}
    bad = unsupported_layout(project_root)
    if bad is None:
        return None
    return {"status": "refused_unsupported_events_layout", "producer": producer, "events_layout": bad,
            "supported": list(SUPPORTED_LAYOUTS),
            "error": f"{producer} will not produce release evidence for events_layout {bad}. {UPDATE_HINT}"}


def ensure_layout_key(project_root: Path | str) -> bool:
    """Write ``events_layout: legacy`` into the sync config when the key is absent (init / adopt).

    Never removes or overwrites an existing key ("absent = legacy" stays valid forever, but an
    explicit key survives a later plugin that changes the default). Creates a minimal config when
    none exists; leaves an unparsable one alone. Returns True when the file was written. An ``OSError`` on the
    write (a config folder that leaves the project, R3-3) propagates to the init / adopt caller on purpose.
    """
    try:
        path = _sp.path("sync_config", Path(project_root))
    except _sp.LayoutError as exc:  # never write the declaration into one of two copies (R1e-2)
        _say(exc)
        return False
    try:
        cfg = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    except (OSError, ValueError):
        return False
    if not isinstance(cfg, dict) or "events_layout" in cfg or drops_present(project_root):
        return False  # drops present: writing "legacy" would switch the guard off over a live drops repo
    cfg["events_layout"] = "legacy"
    tmp = path.with_name(path.name + ".tmp")
    try:
        _sp.ensure_parent(path, Path(project_root))  # the new place may not exist yet (R3)
        tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return True
