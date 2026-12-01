"""An autouse fixture for the tests that run ``shared/scripts/hooks/audit_compliance_on_stop.py``.

That hook puts the compliance plugin root on ``sys.path`` and imports ``scripts.audit...``, so ``sys.modules["scripts"]`` becomes
the compliance plugin's package and stays that way for every later test of the process, which then fails on
``from scripts.tools import ...`` (meant: ``shared/scripts``). Import ``restore_scripts_namespace`` into a test module that runs
the hook; it puts ``sys.path`` and every ``scripts`` / ``scripts.*`` module back after each test.

It lives here, not in ``conftest.py``: that file sits at its size cap, and only the hook's tests pollute.
"""

from __future__ import annotations

import sys

import pytest


def _is_scripts(name: str) -> bool:
    return name == "scripts" or name.startswith("scripts.")


@pytest.fixture(autouse=True)
def restore_scripts_namespace():
    path = list(sys.path)
    before = {name: mod for name, mod in sys.modules.items() if _is_scripts(name)}
    yield
    sys.path[:] = path
    for name in [n for n in sys.modules if _is_scripts(n) and n not in before]:
        del sys.modules[name]
    sys.modules.update(before)
