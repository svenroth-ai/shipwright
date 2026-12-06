"""The dependency inventory as a CycloneDX 1.5 JSON document (U6d).

Pure function of ``ComplianceData.dependencies`` (the collector's merged list: one row per
ecosystem, name and version) and the document's pinned ``timestamp``; no clock, no random
numbers, so two runs over the same data write the same bytes. The serial number is a
version-5 UUID over the serialized components, so a change of license or scope changes it too.

What the file claims and what it does not:

* The structure follows the CycloneDX 1.5 JSON format (``bomFormat``, ``specVersion``,
  ``serialNumber``, ``version``, ``metadata``, ``components``). No copy of the official schema
  ships in this repository, so the tests check the required structure, not the schema.
* A license goes into ``license.id`` only when it is one of the SPDX identifiers in
  :data:`_SPDX_IDS` (a deliberately short list); anything else goes into ``license.name``,
  which the format allows for free text. An unresolved license is NOT written as a license: the
  component carries the property ``shipwright:license-status`` instead.
* A version that is only declared (an npm range ``^1.2.3``, a pyproject floor ``>=2.31``, or ``any``)
  is written as declared and marked with the property ``shipwright:version-kind = declared-range``
  (``DependencyInfo.declared``, set by the collector when no installed version was found); it is not
  an installed version.
"""

from __future__ import annotations

import json
import uuid
from urllib.parse import quote

from scripts.lib.collectors import NOT_INSTALLED, UNKNOWN_LICENSE
from scripts.lib.collectors._dep_merge import canonical_name

_SPDX_IDS = frozenset({
    "0BSD", "AGPL-3.0-only", "AGPL-3.0-or-later", "Apache-2.0", "BlueOak-1.0.0", "BSD-2-Clause",
    "BSD-3-Clause", "CC0-1.0", "GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only", "GPL-3.0-or-later",
    "ISC", "LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later", "MIT",
    "MPL-2.0", "PSF-2.0", "Python-2.0", "Unlicense", "Zlib",
})
_PURL_TYPE = {"npm": "npm", "pypi": "pypi"}


def purl(dep) -> str:
    """Package URL: ``pkg:<type>/<name>@<version>`` with the parts percent-encoded (``@scope/pkg`` keeps its slash)."""
    kind = _PURL_TYPE.get(dep.ecosystem, "generic")
    name = canonical_name(dep.name, "pypi") if dep.ecosystem == "pypi" else dep.name
    return f"pkg:{kind}/{quote(name, safe='/')}@{quote(dep.version, safe='')}"


def _license(value: str) -> dict:
    return {"license": {"id": value}} if value in _SPDX_IDS else {"license": {"name": value}}


def _component(dep) -> dict:
    ref = purl(dep)
    comp: dict = {"type": "library", "bom-ref": ref, "name": dep.name, "version": dep.version,
                  "purl": ref, "scope": "required" if dep.dep_type == "runtime" else "optional"}
    props = []
    if dep.license in (NOT_INSTALLED, UNKNOWN_LICENSE):
        props.append({"name": "shipwright:license-status",
                      "value": "declared-none" if dep.license == UNKNOWN_LICENSE else "not-resolved"})
    else:
        comp["licenses"] = [_license(dep.license)]
    if dep.declared:
        props.append({"name": "shipwright:version-kind", "value": "declared-range"})
    if props:
        comp["properties"] = props
    return comp


def build_bom(data) -> dict:
    """The CycloneDX document for ``data.dependencies`` as a dict."""
    deps = sorted(data.dependencies, key=lambda d: (d.ecosystem, canonical_name(d.name, d.ecosystem), d.version))
    components = [_component(d) for d in deps]
    serial = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(components, sort_keys=True))
    metadata: dict = {"tools": {"components": [{"type": "application", "name": "shipwright-compliance"}]}}
    if data.timestamp:
        metadata = {"timestamp": data.timestamp, **metadata}
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{serial}",
            "version": 1, "metadata": metadata, "components": components}


def render_bom(data) -> str:
    """The document as JSON text (LF, trailing newline, keys in a fixed order)."""
    return json.dumps(build_bom(data), indent=2, ensure_ascii=True) + "\n"
