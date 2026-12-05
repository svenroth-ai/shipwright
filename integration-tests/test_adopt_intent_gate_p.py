"""Adopt on a fixture repo writes an all-assumption ``intent.md`` that passes gate P (campaign intent-pyramid, U5).

Drives the REAL CLIs as subprocesses (adopt's artifact generator, then the compliance audit
restricted to group P), because the chain crosses two plugins and the shared parser:

* the generated ``intent.md`` parses, holds only ``assumption`` elements, and group P finds no
  advisory hit on it (each FR names a capability, each capability a scenario path);
* a MIXED file (one element later confirmed, as the confirmation dialogs would leave it) passes the
  same gate: status never changes a rule;
* an existing ``intent.md`` with a confirmed element survives a re-adopt byte for byte.

@FR-01.13
@FR-01.10
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.13/AC09")

REPO_ROOT = Path(__file__).resolve().parents[1]
ADOPT = REPO_ROOT / "plugins" / "shipwright-adopt" / "scripts" / "tools" / "generate_adoption_artifacts.py"
AUDIT = REPO_ROOT / "plugins" / "shipwright-compliance" / "scripts" / "audit" / "run_audit.py"
SHARED_LIB = REPO_ROOT / "shared" / "scripts" / "lib"
INTENT = ".shipwright/planning/intent.md"

ENRICHMENT = {
    "product_description": "A small shop app for ordering flowers.",
    "features": [
        {"route": "/api/catalogue", "label": "Catalogue", "description": "Shows the flowers on offer.", "acceptance_draft": "TBD"},
        {"route": "/api/orders", "label": "Orders", "description": "Takes an order for flowers.", "acceptance_draft": "TBD"},
    ],
    "architecture_prose": "One service.",
    "architecture_diagram": "```\nservice\n```",
    "conventions_prose": "Plain code.",
    "adrs": [],
    "intent": {
        "intent": ["A small shop app that lets customers order flowers online."],
        "non_goals": ["It does not handle deliveries."],
        "capabilities": [
            {"name": "Browse", "text": "A customer looks through the flowers on offer.", "routes": ["/api/catalogue"]},
            {"name": "Order", "text": "A customer places an order for flowers.", "routes": ["/api/orders"]},
        ],
        "scenarios": [
            {"text": "A customer finds a bouquet and orders it.", "routes": ["/api/catalogue", "/api/orders"]},
            {"text": "A customer only looks at the flowers on offer.", "routes": ["/api/catalogue"]},
        ],
    },
}


def _env() -> dict[str, str]:
    return {**os.environ, "PYTHONIOENCODING": "utf-8"}


def _fixture(root: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "--allow-empty", "-m", "init", "-q"], cwd=root, check=True)
    adopt = root / ".shipwright" / "adopt"
    adopt.mkdir(parents=True)
    (adopt / "snapshot.json").write_text(json.dumps({
        "stack": {"primary_language": "typescript", "backend": {"hono": "^4.7.0"}},
        "profile": {"matched": "vite-hono"},
        "commands": {"dev": None, "build": None, "test": "npx vitest run"},
        "features": [
            {"route": "/api/catalogue", "source_file": "server/src/catalogue.ts", "framework": "hono", "method": "GET"},
            {"route": "/api/orders", "source_file": "server/src/orders.ts", "framework": "hono", "method": "POST"},
        ],
        "git": {"commits_total": 5, "contributors_total": 1, "major_refactor_commits": []},
        "folders": {"layers": [{"name": "domain", "paths": ["server/src"]}], "loc_by_layer": {"domain": 100}},
        "conventions": {}, "ci_pipeline": {}, "excludes": [],
    }), encoding="utf-8")
    (adopt / "enrichment.json").write_text(json.dumps(ENRICHMENT), encoding="utf-8")


def _adopt(root: Path) -> dict:
    r = subprocess.run(["uv", "run", "python", str(ADOPT), "--project-root", str(root)],
                       capture_output=True, text=True, env=_env(), timeout=180, check=False)
    assert r.returncode == 0, f"adopt failed: {r.stdout[-1200:]}\n{r.stderr[-1200:]}"
    return json.loads(r.stdout[r.stdout.find("{"):])


def _group_p(root: Path) -> dict[str, dict]:
    r = subprocess.run(["uv", "run", "python", str(AUDIT), "--project-root", str(root), "--only", "P", "--format", "json"],
                       capture_output=True, text=True, env=_env(), timeout=180, check=False)
    assert r.returncode == 0, f"audit failed: {r.stdout[-1200:]}\n{r.stderr[-1200:]}"
    report = json.loads((root / ".shipwright" / "compliance" / "audit-report.json").read_text(encoding="utf-8"))
    return {f["check_id"]: f for f in report["findings"] if f["group"] == "P"}


def _statuses(root: Path) -> set[str]:
    """Every element status in the file (plain reading, so no `lib` package is bound in this process)."""
    lines = (root / INTENT).read_text(encoding="utf-8").splitlines()
    return {line.rsplit("[", 1)[1].rstrip("]") for line in lines if line.startswith("- ")}


@pytest.fixture
def adopted(tmp_path: Path) -> tuple[Path, dict]:
    _fixture(tmp_path)
    return tmp_path, _adopt(tmp_path)


def test_adopt_yields_an_all_assumption_intent_that_passes_gate_p(adopted) -> None:
    root, payload = adopted
    assert _statuses(root) == {"assumption"}
    assert payload["intent"]["status"] == "planned" and payload["intent"]["confirmed"] == 0
    spec = (root / ".shipwright/planning/01-adopted/spec.md").read_text(encoding="utf-8")
    assert "| ID | Area | Capability | Name |" in spec and "## Scenario paths" in spec
    assert not (root / ".shipwright" / "intent-confirmations.d").exists()
    findings = _group_p(root)
    assert {cid: f["status"] for cid, f in findings.items() if f["status"] != "pass"} == {}
    advisory = [cid for cid, f in findings.items() if str(f["detail"]).startswith("advisory") and cid != "P6"]
    assert advisory == [], findings
    assert "0 element(s) not confirmed" not in findings["P6"]["detail"] and "6 element(s) not confirmed" in findings["P6"]["detail"]


def test_a_mixed_confirmed_and_assumption_file_passes_gate_p(adopted) -> None:
    root, _payload = adopted
    path = root / INTENT
    text = path.read_text(encoding="utf-8")
    path.write_bytes(text.replace("online. [assumption]", "online. [confirmed]", 1).encode("utf-8"))
    assert _statuses(root) == {"assumption", "confirmed"}
    findings = _group_p(root)
    assert {cid: f["status"] for cid, f in findings.items() if f["status"] != "pass"} == {}
    assert [cid for cid, f in findings.items() if str(f["detail"]).startswith("advisory") and cid != "P6"] == []
    assert set(findings) == {"P0", "P1", "P2", "P3", "P4", "P5", "P6"}
    assert "5 element(s) not confirmed" in findings["P6"]["detail"]


def test_a_re_adopt_keeps_an_existing_intent_md_byte_for_byte(adopted) -> None:
    root, _payload = adopted
    path = root / INTENT
    path.write_bytes(path.read_bytes().replace(b"online. [assumption]", b"online. [confirmed]", 1))
    before = path.read_bytes()
    payload = _adopt(root)
    assert path.read_bytes() == before
    assert payload["intent"]["status"] == "preserved_existing" and payload["intent"]["confirmed"] == 1
    assert "| Capability |" in (root / ".shipwright/planning/01-adopted/spec.md").read_text(encoding="utf-8")
    questions = json.loads((root / ".shipwright/adopt/intent-questions.json").read_text(encoding="utf-8"))["questions"]
    assert "INT-01" not in [q["element"] for q in questions]
