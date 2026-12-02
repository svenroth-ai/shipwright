"""Project states a moving file can be in that no reader may act on (R1e-2, BRIEF 12.c).

One helper for every per-module ``LayoutError`` test, so a module's test names the state and the key
and nothing else. ``both_copies`` is the state R3 can leave behind most easily: the root file AND its
migrated copy, each a real file.

The resolver is loaded the way the plugins load it (path appended, imported, path removed again): a
plugin test root must not find ``shared/scripts`` at the FRONT of ``sys.path``, where its ``tools`` and
``lib`` packages would shadow the plugin's own. A fault is matched by ``.code``, never by class: every
tree can hold its own copy of the class.
"""

from __future__ import annotations

import sys
from pathlib import Path

_LIB = str(Path(__file__).resolve().parents[1] / "scripts" / "lib")
_added = _LIB not in sys.path
if _added:
    sys.path.append(_LIB)
import shipwright_paths as _sp  # noqa: E402
import shipwright_pointer as _pointer  # noqa: E402

if _added:
    sys.path.remove(_LIB)

LayoutError = _sp.LayoutError


def both_copies(root: Path, key: str, text: str = "{}") -> tuple[Path, Path]:
    """Write *key* at its root place and at its new place; ``path(key, root)`` then raises ``both_copies``."""
    paths = []
    for rel in (_sp.legacy_rel(key), _sp.new_rel(key)):
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        paths.append(p)
    return paths[0], paths[1]


def unfinished_move(root: Path) -> Path:
    """The root run config is a pointer stub and its migrated file is missing: ``incomplete_migration``."""
    p = Path(root) / _sp.legacy_rel("run_config")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(_pointer.render("0.40.0"))
    try:
        _sp.path("run_config", root)
    except Exception as exc:  # noqa: BLE001 - matched by code
        assert getattr(exc, "code", None) == "incomplete_migration", repr(exc)
        return Path(root)
    raise AssertionError(f"no fault at {root}")


def assert_two_copies(root: Path, key: str) -> None:
    """The fixture really is the failing state (a test of a handler must not pass on a healthy tree)."""
    try:
        _sp.path(key, root)
    except Exception as exc:  # noqa: BLE001 - matched by code below
        assert getattr(exc, "code", None) == "both_copies", repr(exc)
        return
    raise AssertionError(f"{key} did not raise at {root}")


def two_copies(root: Path, key: str, text: str = "{}") -> Path:
    """``both_copies`` plus the proof that it is the failing state; returns *root*."""
    both_copies(root, key, text)
    assert_two_copies(root, key)
    return Path(root)
