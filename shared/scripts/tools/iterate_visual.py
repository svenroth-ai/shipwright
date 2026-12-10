#!/usr/bin/env python3
"""Iterate visual review: scope, capture, record, and check.

All commands emit JSON. Exit 0 = success / not applicable, 1 = gate refused,
2 = input or capture failure. Capture inputs and pictures stay gitignored;
record installs only the strictly validated, revision-bound receipt for F6.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dev_server import _load_state, cmd_start, cmd_stop  # noqa: E402
from lib.iterate_visual_evidence import SCREEN_ID, SCHEMA_VERSION, VIEWPORTS, evidence_digest, validate_evidence  # noqa: E402
from lib.worktree_tree import working_tree_id  # noqa: E402
from tools.verifiers.git_helpers import _run_git  # noqa: E402
from tools.verifiers.visual_review_check import (  # noqa: E402
    application_revision, check_visual_review, receipt_path, scope,
)


def _read(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError("visual review input must be a JSON object")
    return value


def _snapshot(root: Path, run_id: str) -> tuple[str, bool, bool]:
    rc, head, _ = _run_git(root, "rev-parse", "HEAD", timeout=15)
    tree = working_tree_id(root)
    if rc or not tree:
        raise ValueError("cannot fingerprint the application worktree")
    frontend, required = scope(root, head.strip(), run_id, tree=tree)
    return application_revision(root, tree), frontend, required


def _write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write((json.dumps(value, indent=2, ensure_ascii=True) + "\n").encode("utf-8"))
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _declare(root: Path, path: str, manifest: dict) -> dict:
    screens = manifest.get("screens")
    if not isinstance(screens, list):
        raise ValueError("declare needs a screens list")
    refs: dict[str, str | None] = {}
    for screen in screens:
        name = screen.get("id") if isinstance(screen, dict) else None
        if not isinstance(name, str) or not SCREEN_ID.fullmatch(name) or name in refs:
            raise ValueError("declared screen ids must be safe and unique")
        source = screen.get("mockup")
        if "mockup" in screen and (not isinstance(source, str) or not source.strip()):
            raise ValueError("each declared mockup must have a reference")
        refs[name] = hashlib.sha256(source.encode("utf-8")).hexdigest() if source else None
    plan = path.replace("/visual-review.json", "/visual-scope.json")
    _write(root / plan, {"screens": refs})
    return {"declared": plan}


def _capture(root: Path, a: argparse.Namespace, revision: str, frontend: bool) -> dict:
    private = root / ".shipwright/runtime/visual-review" / a.run_id
    rc, _, _ = _run_git(root, "check-ignore", "--", str(private / "capture"), timeout=15)
    if rc:
        raise ValueError("visual screenshots require an ignored .shipwright/runtime directory")
    private.mkdir(parents=True, exist_ok=True)
    if not private.resolve().is_relative_to(root):
        raise ValueError("visual capture directory is outside the worktree")
    output = Path(tempfile.mkdtemp(prefix="capture-", dir=private))
    script = a.test_plugin_root.resolve() / "scripts/lib/iterate_visual_capture.py"
    manifest = _read(a.manifest)
    if not isinstance(manifest.get("screens"), list) or (frontend and not manifest["screens"]):
        raise ValueError("capture needs a screens list, non-empty when frontend files changed")
    snapshot = output / "input.json"
    _write(snapshot, manifest)
    server = cmd_start(root, a.profile) if manifest["screens"] else {}
    try:
        if manifest["screens"] and (not server.get("started_by_us") or not server.get("url")):
            raise ValueError("could not start a fresh worktree server: " + (server.get("error") or "an existing server is in use"))
        proc = subprocess.run([sys.executable, str(script), "--cwd", str(root), "--manifest", str(snapshot),
                               "--base-url", server.get("url", ""), "--output", str(output),
                               "--viewports", json.dumps(VIEWPORTS)], cwd=root, capture_output=True,
                              encoding="utf-8", errors="replace", check=False)
    finally:
        if server.get("started_by_us") and (_load_state(root) or {}).get("services") == server["services"]:
            cmd_stop(root)
    try:
        data = json.loads(proc.stdout)
    except ValueError as exc:
        raise ValueError("browser capture returned no readable result; check Playwright installation") from exc
    if proc.returncode != 0:
        raise ValueError(f"browser capture failed: {data.get('error', 'see local browser run')}")
    if frontend and not data["screens"]:
        raise ValueError("changed frontend files need at least one real browser capture")
    if any(s["console_errors"] != 0 for screen in data["screens"] for s in screen["shots"].values()):
        raise ValueError("a running screen reported console errors or missing console observations")
    if _snapshot(root, a.run_id)[0] != revision:
        raise ValueError("application changed while the browser was taking screenshots")
    capture = {"schema_version": SCHEMA_VERSION, "run_id": a.run_id, "revision": revision,
               "screens": data["screens"]}
    bundle = output / "capture.json"
    payload = {"capture": capture, "files": data["files"], "structure": data["structure"],
               "mockup_inputs": data.get("mockup_inputs", {})}
    _check_mockup_inputs(root, payload, recording=False)
    _write(bundle, {**payload, "digest": evidence_digest(capture)})
    return {"bundle": str(bundle), "digest": evidence_digest(capture)}


def _check_mockup_inputs(root: Path, bundle: dict, *, recording: bool) -> None:
    for screen in bundle["capture"]["screens"]:
        if not screen["design"]:
            continue
        by_view = {}
        for view in screen["shots"]:
            image = bundle["files"][screen["id"]][view]["mockup"]
            inputs = bundle["mockup_inputs"].get(image)
            if not isinstance(inputs, dict) or not inputs:
                raise ValueError("design capture did not report its local inputs")
            for filename, expected in inputs.items():
                source = Path(filename).resolve()
                if not source.is_relative_to(root):
                    raise ValueError("a rendered design input is outside the worktree")
                if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                    raise ValueError("a rendered design input changed; capture again")
            by_view[view] = sorted(inputs.values())
        digest = evidence_digest(by_view)
        if not recording:
            screen["design_inputs"] = digest
        elif screen.get("design_inputs") != digest:
            raise ValueError("design input evidence does not match the reviewed capture")


def _checked_files(bundle: dict, directory: Path) -> None:
    for screen in bundle["capture"]["screens"]:
        for view, shot in screen["shots"].items():
            for field in ("built", "mockup"):
                if field not in shot:
                    continue
                file = Path(bundle["files"][screen["id"]][view][field]).resolve()
                if not file.is_relative_to(directory) or hashlib.sha256(file.read_bytes()).hexdigest() != shot[field]:
                    raise ValueError("reviewed screenshot is missing or changed; capture again")


def _arguments() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root", type=Path, default=Path.cwd())
    p.add_argument("--run-id", required=True)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("scope")
    declare = sub.add_parser("declare")
    declare.add_argument("--manifest", type=Path, required=True)
    capture = sub.add_parser("capture")
    capture.add_argument("--test-plugin-root", type=Path, required=True)
    capture.add_argument("--manifest", type=Path, required=True)
    capture.add_argument("--profile", help="project's existing dev server profile (auto-detected when omitted)")
    record = sub.add_parser("record")
    record.add_argument("--bundle", type=Path, required=True)
    record.add_argument("--review", type=Path, required=True)
    check = sub.add_parser("check")
    check.add_argument("--commit", default="HEAD")
    return p.parse_args()


def main() -> int:
    a = _arguments()
    root = a.project_root.resolve()
    try:
        path = receipt_path(a.run_id)
        if a.action == "check":
            result = check_visual_review(root, a.run_id, a.commit)
            print(json.dumps({"ok": not result.is_failure, "detail": result.detail,
                              "required": not result.is_skipped}))
            return 1 if result.is_failure else 0
        if a.action == "declare":
            print(json.dumps(_declare(root, path, _read(a.manifest))))
            return 0
        revision, frontend, required = _snapshot(root, a.run_id)
        if a.action == "scope":
            result = {"frontend": frontend, "review_required": required, "revision": revision}
        elif a.action == "capture":
            result = _capture(root, a, revision, frontend)
        else:
            bundle = _read(a.bundle)
            receipt = {"capture": bundle.get("capture"), "review": _read(a.review)}
            if problem := validate_evidence(receipt, a.run_id, revision, frontend=frontend):
                print(json.dumps({"error": problem}))
                return 1
            _checked_files(bundle, a.bundle.resolve().parent)
            _check_mockup_inputs(root, bundle, recording=True)
            _write(root / path, receipt)
            result = {"receipt": path, "verdict": receipt["review"]["verdict"]}
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
