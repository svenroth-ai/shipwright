"""NPM license resolution helpers — lockfile-first, node_modules fallback.

Pure helpers split out of ``sbom.py`` to keep the SBOM orchestrator
under the 300-LOC budget. Public surface: ``detect_npm_license``.

Iterate Campaign B (B2): split out of ``data_collector.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

from ._license_const import NOT_INSTALLED, UNKNOWN_LICENSE


def _read_npm_lockfile_licenses(manifest_dir: Path) -> dict[str, str]:
    """Parse package-lock.json (lockfileVersion 3) and return {name: license}.

    lockfileVersion 3 stores entries under `packages` keyed by path
    (e.g. `"node_modules/foo"`); each entry may carry a `license` field.
    A package PRESENT in the lockfile but without a resolvable license maps to
    ``UNKNOWN_LICENSE`` (it was resolved — the lockfile is authoritative and
    available without install — it just declares no license). That is distinct
    from a package absent from the lockfile entirely (``NOT_INSTALLED``, decided
    by the caller). Returns an empty dict if the lockfile is absent/unparseable.
    """
    lock_path = manifest_dir / "package-lock.json"
    if not lock_path.exists():
        return {}
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    result: dict[str, str] = {}
    for path_key, entry in data.get("packages", {}).items():
        if not isinstance(entry, dict):
            continue
        # path_key is "" for the root project, or "node_modules/<name>" for deps.
        if not path_key.startswith("node_modules/"):
            continue
        name = path_key[len("node_modules/"):]
        license_ = entry.get("license")
        if isinstance(license_, str) and license_.strip():
            result[name] = license_
        elif (isinstance(license_, dict) and isinstance(license_.get("type"), str)
              and license_["type"].strip()):
            result[name] = license_["type"]
        else:
            # Present in lockfile but no (or blank) license declared → Fall 2.
            result[name] = UNKNOWN_LICENSE
    return result


def detect_npm_version(manifest_dir: Path, package_name: str) -> str | None:
    """The installed version of a JS package (lockfile entry, then ``node_modules``), else ``None``.

    ``package.json`` only holds a declared range (``^5.6.0``); two ranges that install the same
    version are one package, so the SBOM reports the installed version whenever it can be read.
    """
    lock_path = manifest_dir / "package-lock.json"
    candidates = [lock_path] if lock_path.exists() else []
    for path in candidates:
        try:
            entry = json.loads(path.read_text(encoding="utf-8")).get("packages", {}).get(f"node_modules/{package_name}")
        except (json.JSONDecodeError, OSError, AttributeError):
            entry = None
        if isinstance(entry, dict) and isinstance(entry.get("version"), str) and entry["version"].strip():
            return entry["version"]
    try:
        data = json.loads((manifest_dir / "node_modules" / package_name / "package.json").read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    version = data.get("version") if isinstance(data, dict) else None
    return version if isinstance(version, str) and version.strip() else None


def detect_npm_license(manifest_dir: Path, package_name: str) -> str:
    """Resolve a JS package license — lockfile-first, node_modules fallback.

    Phase 0f: prefer package-lock.json (centralized + works without `npm
    install`); fall back to node_modules/<pkg>/package.json (legacy path).

    Returns ``NOT_INSTALLED`` only when the package is neither in the lockfile
    nor on disk under node_modules — a scan artifact, not a license finding.
    A package that IS present (lockfile entry or installed package.json) but
    declares no license returns ``UNKNOWN_LICENSE`` (a genuine concern).
    """
    lockfile_licenses = _read_npm_lockfile_licenses(manifest_dir)
    if package_name in lockfile_licenses:
        return lockfile_licenses[package_name]
    pkg_json = manifest_dir / "node_modules" / package_name / "package.json"
    if pkg_json.exists():
        # Installed on disk → resolved. Missing/garbage license is Fall 2.
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8"))
            license_ = data.get("license", UNKNOWN_LICENSE)
            if isinstance(license_, dict):
                license_ = license_.get("type", UNKNOWN_LICENSE)
            return license_ if isinstance(license_, str) and license_.strip() else UNKNOWN_LICENSE
        except (json.JSONDecodeError, OSError):
            return UNKNOWN_LICENSE
    return NOT_INSTALLED
