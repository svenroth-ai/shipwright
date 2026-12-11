"""Capture affected running screens using the Test screenshot and fidelity checks.

JSON input: {"screens": [{"id", "route", "state", "ready", "steps"?, "mockup"?,
"mockup_html"?, "artifact_html"?}]}. Exit 0 = captured, 2 = invalid or unavailable.
The caller creates a fresh private output directory and supplies both viewports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from design_fidelity_check import (
    _extract_implementation_structure,
    _extract_mockup_structure,
    _resolve_route_to_files,
    _run_auto_checks,
)
from screenshot_check import _bad_steps, _route_entries, capture_jobs, png_compare

_SCREEN_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")
_ROUTE = re.compile(r"/(?!/)[A-Za-z0-9_./~%-]*\Z")
_ARTIFACT_PATH = re.compile(r"/(?:code/artifact|public/artifacts|artifact|artifacts)/[A-Za-z0-9-]+/?\Z")


def _inside(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError("design inputs must be inside the worktree; import an authorized copy into .shipwright/runtime first")
    return resolved


def _html(root: Path, path: Path) -> Path:
    path = _inside(root, path)
    if path.suffix.lower() not in (".html", ".htm") or not path.is_file():
        raise ValueError("declared mockup is missing or is not a local HTML file")
    return path


def _design_for(root: Path, screen: dict) -> Path | None:
    if "mockup" in screen:
        reference = screen["mockup"]
        if not isinstance(reference, str) or not reference.strip():
            raise ValueError("declared mockup reference is empty")
        parsed = urlsplit(reference)
        if reference.startswith(("https://", "http://")):
            if (parsed.scheme != "https" or parsed.netloc != "claude.ai"
                    or not _ARTIFACT_PATH.fullmatch(parsed.path) or parsed.query or parsed.fragment):
                raise ValueError("only a Claude Artifact URL may be used as a remote design reference")
            export = screen.get("artifact_html")
            if not isinstance(export, str) or not export.strip():
                raise ValueError("Claude Artifact has no authorized local HTML rendition; read or export it first")
            if "mockup_html" in screen:
                raise ValueError("use artifact_html for the local copy of a Claude Artifact")
            return _html(root, root / export)
        if "artifact_html" in screen:
            raise ValueError("an Artifact rendition needs its declared Claude Artifact URL")
        local = screen.get("mockup_html", reference)
        if not isinstance(local, str) or not local.strip():
            raise ValueError("the authorized local mockup copy must be an HTML path")
        return _html(root, root / local)
    if "artifact_html" in screen or "mockup_html" in screen:
        raise ValueError("a local design copy needs its declared mockup reference")
    designs = _inside(root, root / ".shipwright" / "designs")
    routes = _inside(designs, designs / "screen-routes.json")
    if not routes.exists():
        return None
    raw = json.loads(routes.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise ValueError("Shipwright screen-routes.json is malformed")
    _, entries = _route_entries(raw)
    if (("screens" in raw and not isinstance(raw["screens"], list))
            or any(not isinstance(e, dict) or not isinstance(e.get("route"), str)
                   or ("sample_route" in e and (not isinstance(e["sample_route"], str)
                                               or not _ROUTE.fullmatch(e["sample_route"]))) for e in entries)):
        raise ValueError("Shipwright screen-routes.json is malformed")
    matches = [e for e in entries if (e.get("sample_route") or e.get("route")) == screen["route"]]
    if len(matches) > 1:
        raise ValueError("several Shipwright designs match this route; name the mockup explicitly")
    if not matches:
        return None
    ref = matches[0].get("mockup")
    if not isinstance(ref, str) or not ref:
        raise ValueError("the Shipwright route declares no readable mockup")
    # Only legacy bare names may resolve under screens/. A qualified reference
    # identifies one exact file, even if a different file shares its basename.
    ref_path = Path(ref)
    candidate = designs / ref_path
    if ref == ref_path.name and "/" not in ref and "\\" not in ref and not candidate.is_file():
        candidate = designs / "screens" / ref_path
    return _html(designs, candidate)


def _screen_inputs(root: Path, manifest: dict) -> list[tuple[dict, Path | None]]:
    if not isinstance(manifest, dict) or set(manifest) != {"screens"} or not isinstance(manifest["screens"], list):
        raise ValueError("expected a manifest with a 'screens' list")
    result, seen = [], set()
    for s in manifest["screens"]:
        if (not isinstance(s, dict) or any(not isinstance(s.get(k), str) or not s[k].strip()
                                           for k in ("id", "route", "state", "ready"))
                or not _SCREEN_ID.fullmatch(s["id"]) or not _ROUTE.fullmatch(s["route"])):
            raise ValueError("every screen requires a safe id, concrete route, test state and visible ready selector")
        entry = s.get("entry_route", s["route"])
        if not isinstance(entry, str) or not _ROUTE.fullmatch(entry):
            raise ValueError(f"{s['id']}: the entry route must be a concrete local route")
        if s["id"] in seen:
            raise ValueError(f"duplicate screen: {s['id']}")
        seen.add(s["id"])
        if why := _bad_steps(s.get("steps", [])):
            raise ValueError(f"invalid steps for {s['id']}: {why}")
        try:
            design = _design_for(root, s)
        except (OSError, ValueError) as exc:
            raise ValueError(f"{s['id']}: design could not be compared: {exc}") from exc
        result.append((s, design))
    return result


def _fidelity(root: Path, route: str, mockup: Path) -> dict:
    files = _resolve_route_to_files(root, route)
    if not files:
        return {"status": "not-applicable", "reason": "no comparable page source; review the rendered pair"}
    design = _extract_mockup_structure(mockup.read_text(encoding="utf-8-sig"))
    implementation = _extract_implementation_structure((root / files[0]).read_text(encoding="utf-8-sig"))
    return _run_auto_checks(design, implementation)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture_iterate(root: Path, manifest: dict, base: str, output: Path, viewports: dict) -> dict:
    screens = _screen_inputs(root, manifest)
    if not screens:
        return {"screens": [], "files": {}, "structure": {}}
    parsed = urlsplit(base)
    if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1")
            or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("visual review runs only against a local test app at a loopback HTTP origin")
    jobs, files, structure = [], {}, {}
    for screen, design in screens:
        key = screen["id"]
        files[key] = {}
        if design:
            structure[key] = _fidelity(root, screen["route"], design)
        for name, (width, height) in viewports.items():
            vp = {"width": width, "height": height}
            built = str(output / f"{key}-{name}-built.png")
            files[key][name] = {"built": built}
            jobs.append({"url": base.rstrip("/") + screen.get("entry_route", screen["route"]),
                         "expectedUrl": base.rstrip("/") + screen["route"], "out": built, "viewport": vp,
                         "ready": screen["ready"], "steps": screen.get("steps", []), "observeConsole": True})
            if design:
                mock = str(output / f"{key}-{name}-mockup.png")
                files[key][name]["mockup"] = mock
                jobs.append({"mockupFile": str(design), "out": mock, "viewport": vp})
    timeout = 60 + 55 * len(jobs) + 15 * sum(len(job.get("steps", [])) for job in jobs)
    result = capture_jobs(root, jobs, output / "jobs.json", timeout)
    if not result.get("ok"):
        raise ValueError(result.get("error") or "; ".join(e["error"] for e in result.get("errors", [])) or "browser capture failed")
    records = []
    for screen, design in screens:
        key = screen["id"]
        record = {k: screen[k] for k in ("id", "route", "state")}
        record.update(design=design is not None, shots={})
        if "mockup" in screen:
            record["design_ref"] = hashlib.sha256(screen["mockup"].encode("utf-8")).hexdigest()
        for name, (width, height) in viewports.items():
            pair = files[key][name]
            built = Path(pair["built"])
            size, _, occupied = png_compare.cell_grids(built)
            if size != (width, height) or not any(occupied):
                raise ValueError(f"{key} / {name}: built screenshot is blank or the wrong size")
            shot = {"width": width, "built": _sha(built), "console_errors": result.get("consoleErrors", {}).get(str(built))}
            if design:
                mock = Path(pair["mockup"])
                diff = png_compare.compare_images(mock, built)
                if "error" in diff:
                    raise ValueError(f"{key} / {name}: design comparison failed: {diff['error']}")
                shot.update(mockup=_sha(mock), distance=diff["diff_ratio"])
            record["shots"][name] = shot
        records.append(record)
    return {"screens": records, "files": files, "structure": structure,
            "mockup_inputs": result.get("mockupInputs", {})}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cwd", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--base-url", required=True)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--viewports", required=True)
    a = p.parse_args()
    try:
        result = capture_iterate(a.cwd.resolve(), json.loads(a.manifest.read_text(encoding="utf-8-sig")),
                                 a.base_url, a.output.resolve(), json.loads(a.viewports))
    except (OSError, ValueError, png_compare.PngError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
