"""Skills run inside the TARGET repository, so a documented script call must bring its packages.

A plain ``uv run <script>`` resolves the environment from the current directory.
A package the plugin declares is then missing at runtime. A call is safe when it
names an environment (``--project`` / ``--with``), the script declares inline
dependencies (``# /// script``), or the script needs the standard library only.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_DOCS = sorted(
    doc
    for pattern in ("plugins/*/skills/**/*.md", "plugins/*/agents/*.md", "shared/prompts/**/*.md")
    for doc in _ROOT.glob(pattern)
)
_CALL = re.compile(r"uv run\b(?P<flags>[^`\n]*?)[\"']?(?P<script>[^\s\"'`]+\.py)\b")
_HEADER = re.compile(r"^# /// script\s*$(?P<body>.*?)^# ///\s*$", re.M | re.S)
# Plugin conversion only runs inside the Shipwright checkout, whose root declares the packages.
_MONOREPO_ONLY = {"conversion_campaign.py", "conversion_report.py", "conversion_wave.py"}
# Open defect with another cause: shared/contracts/iterate.py expects the checkout layout.
_OTHER_CAUSE = {"boundary_coverage_report.py"}
# Import the module (not as __main__) with no site-packages: only the standard library resolves.
_PROBE = (
    "import runpy, sys; sys.path.insert(0, sys.argv[2]); "
    "runpy.run_path(sys.argv[1], run_name='_probe')"
)


def _calls() -> list[tuple[Path, str, str]]:
    found = []
    for doc in _DOCS:
        text = re.sub(r"\\\n\s*", " ", doc.read_text(encoding="utf-8"))
        found += [(doc, m.group("flags"), m.group("script")) for m in _CALL.finditer(text)]
    return found


def _resolve(doc: Path, written: str) -> Path | None:
    """The file a documented path points at. ``None`` for a script this repo does not ship."""
    tail = re.sub(r"^(\$?\{[^}]*\}|\.\.)/", "", written)
    tail = re.sub(r"^(\.\./)+", "", tail)
    parts = doc.relative_to(_ROOT).parts
    # shipwright-security: iterate's F11 calls its pr_review.py via {security_plugin_root}.
    bases = [_ROOT, _ROOT / "shared", _ROOT / "plugins" / "shipwright-security"]
    if parts[0] == "plugins":
        bases.insert(0, _ROOT / "plugins" / parts[1])
    return next((base / tail for base in bases if (base / tail).is_file()), None)


def _declared(script: Path) -> str:
    match = _HEADER.search(script.read_text(encoding="utf-8"))
    return match.group("body") if match else ""


def _unflagged_scripts() -> dict[Path, str]:
    scripts: dict[Path, str] = {}
    for doc, flags, written in _calls():
        # A path written as `shared/...` only exists inside the Shipwright checkout.
        if "--project " in flags or "--with " in flags or written.startswith("shared/"):
            continue
        script = _resolve(doc, written)
        if script and script.name not in _MONOREPO_ONLY | _OTHER_CAUSE and not _declared(script):
            scripts[script] = doc.relative_to(_ROOT).as_posix()
    return scripts


@pytest.mark.covers("FR-01.10/AC01")
def test_a_call_without_an_environment_needs_the_standard_library_only():
    scripts = _unflagged_scripts()
    assert any(path.name == "write_doc_bullet.py" for path in scripts)
    broken = []
    for script, doc in sorted(scripts.items()):
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", _PROBE, str(script), str(script.parent)],
            capture_output=True, text=True, timeout=60, check=False,
        )
        # Any abort counts: imports after the failing line were never checked.
        if proc.returncode != 0:
            broken.append(f"{script.name} ({doc}): {proc.stderr.strip().splitlines()[-1]}")
    assert not broken, "documented without --project/--with/inline dependencies:\n" + "\n".join(broken)


@pytest.mark.covers("FR-01.10/AC01")
def test_every_compliance_call_uses_the_plugin_environment():
    # The packages load late inside these scripts, so the import probe cannot see them.
    calls = [
        (flags, written) for doc, flags, written in _calls()
        if "shipwright-compliance" in doc.parts
        and written.endswith(("run_audit.py", "update_compliance.py"))
    ]
    assert len({written.rsplit("/", 1)[-1] for _, written in calls}) == 2
    assert not [w for f, w in calls if '--project "{plugin_root}"' not in f]


@pytest.mark.covers("FR-01.10/AC01")
def test_every_grade_call_uses_the_plugin_environment():
    flags = [f for doc, f, written in _calls()
             if "shipwright-grade" in doc.parts and written.endswith("/grade.py")]
    assert flags and all('--project "${CLAUDE_PLUGIN_ROOT}"' in f for f in flags)


@pytest.mark.covers("FR-01.10/AC01")
@pytest.mark.parametrize(
    ("script", "packages"),
    [
        # deliver_pr starts verify_iterate_finalization with its own interpreter.
        ("deliver_pr.py", ("jsonschema", "pyyaml")),
        ("review_via_codex.py", ("jsonschema",)),
        ("verify_iterate_finalization.py", ("jsonschema", "pyyaml")),
    ],
)
def test_shared_scripts_declare_what_they_import_late(script, packages):
    declared = _declared(_ROOT / "shared" / "scripts" / "tools" / script)
    assert [p for p in packages if p not in declared] == []


@pytest.mark.covers("FR-01.10/AC01")
@pytest.mark.parametrize(
    "spawner",
    ["lib/deliver_pr_compliance_audit.py", "tools/release_audit_candidate.py",
     "tools/release_audit_flow.py"],
)
def test_the_lifecycle_audit_runs_in_the_compliance_environment(spawner):
    text = (_ROOT / "shared" / "scripts" / spawner).read_text(encoding="utf-8")
    assert "*lifecycle_argv(lifecycle)" in text
