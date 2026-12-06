"""Where the drift reviewer's inputs come from (intent pyramid U3b): the criteria catalog and the confirmed intent.

Two sources each, so the same reviewer runs on a real project and on the U3a fixtures:

* catalog: the project's specs (``ac_catalog.load_catalog``), or one markdown file in the fixture shape (``--catalog-file``);
* intent: the project's ``intent.md`` plus the ``Capability`` column (the same reading as the audit's I11), or a fixture JSON
  (``intent_fixture.json``: ``caps``, ``fr_caps``, ``non_goals``).

Intent is ``{"caps": {id: text}, "fr_caps": {fr: cap}, "non_goals": {id: text}}``. A project without ``intent.md`` gives empty parts
(the reviewer then compares against the requirement text only); the second value of :func:`project_intent` says what was missing.
"""

from __future__ import annotations

import json
from pathlib import Path

__all__ = ["change_diff", "fixture_catalog", "fixture_intent", "project_catalog", "project_intent"]


def _libs(*names: str):
    from scripts.audit.audit_adapters import load_shared_lib  # the compliance plugin is on sys.path (the tool arranges it)
    return [load_shared_lib(n) for n in names]


def project_catalog(root: Path, base_ref: str | None = None) -> dict:
    """``{"acs", "titles", "fr_text"}`` of the project's specs (as of ``base_ref`` when given). ``acs`` keeps document order."""
    (catalog_lib,) = _libs("ac_catalog")
    cat = catalog_lib.load_catalog(root, base_ref)
    if cat.get("unparsed"):
        raise ValueError("no spec.md, or a spec.md without a requirement this check can parse")
    return {"acs": cat["acs"], "titles": cat["titles"], "fr_text": cat.get("fr_text") or {}}


def change_diff(root: Path, base_ref: str) -> str:
    """The unified diff from ``base_ref`` to the working tree, without ``.shipwright/`` (the record of the work itself). Raises ``ValueError`` when git cannot answer."""
    import subprocess  # noqa: PLC0415
    try:
        done = subprocess.run(["git", "-C", str(root), "diff", "--no-color", "--unified=0", base_ref, "--", ".", ":(exclude).shipwright"],
                              capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("git diff timed out") from exc
    if done.returncode != 0:
        raise ValueError(f"git diff against {base_ref} failed")
    return done.stdout + _untracked_as_added(root)


def _untracked_as_added(root: Path, limit_bytes: int = 200_000) -> str:
    """New files git does not track yet (F1 runs before the commit) as ``+`` lines of a diff, so an FR marker in a new test file counts."""
    import subprocess  # noqa: PLC0415
    try:
        listed = subprocess.run(["git", "-C", str(root), "ls-files", "--others", "--exclude-standard", "-z", "--", ".", ":(exclude).shipwright"],
                                capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("git ls-files timed out") from exc
    if listed.returncode != 0:
        raise ValueError("git ls-files failed")
    out = []
    for rel in listed.stdout.split("\0"):
        path = root / rel
        try:
            if rel and path.is_file() and path.stat().st_size <= limit_bytes:
                out.append("diff --git a/x b/x\n@@ -0,0 +1 @@\n" + "".join("+" + ln + "\n" for ln in path.read_text(encoding="utf-8", errors="replace").splitlines()))
        except OSError:
            continue
    return "\n".join(out)


def fixture_catalog(path: Path) -> dict:
    """The same shape from one markdown file (the U3a fixtures)."""
    from lib import ac_catalog  # noqa: PLC0415 - shared/scripts is on sys.path (the tool arranges it)
    text = path.read_text(encoding="utf-8")
    acs, titles = ac_catalog.parse_catalog(text)
    return {"acs": acs, "titles": titles, "fr_text": {k: v["description"] for k, v in ac_catalog.parse_fr_table(text).items()}}


def _marked(el: dict) -> str:
    """An element the operator has not confirmed is no reference: the comparison sees it, labelled, so a finding against it reads as such."""
    return el["text"] if el.get("status") == "confirmed" else f"(not confirmed by the operator) {el['text']}"


def project_intent(root: Path) -> tuple[dict, str]:
    """``(intent, note)``: ``note`` is empty when capabilities, the column and non-goals were all read, else says what is missing."""
    parser, = _libs("intent_parser")
    try:
        doc = parser.read_intent(root)
    except (ValueError, OSError):
        return {"caps": {}, "fr_caps": {}, "non_goals": {}}, "intent.md does not parse"
    if doc is None:
        return {"caps": {}, "fr_caps": {}, "non_goals": {}}, "no .shipwright/planning/intent.md"
    from scripts.audit import group_p  # noqa: PLC0415 - lazy, as in group_i_drift
    non_goals = {el["id"]: _marked(el) for el in doc["non_goals"]}
    caps = {el["id"]: _marked(el) for el in doc["capabilities"]}
    live, _retired, _rows = group_p._read_specs(root)
    column = any(named for cells in live.values() for _cell, named in cells)
    if not caps or not column:
        return {"caps": caps, "fr_caps": {}, "non_goals": non_goals}, "no capabilities or no Capability column"
    frs_of, _bad = group_p._assign(live, set(caps), column)
    return {"caps": caps, "fr_caps": {fr: cap for cap, frs in frs_of.items() for fr in frs}, "non_goals": non_goals}, ""


def fixture_intent(path: Path, key: str) -> dict:
    """One entry of ``intent_fixture.json``; its non-goal list (texts only) gets the ids ``NG-1``, ``NG-2``, ..."""
    entry = json.loads(path.read_text(encoding="utf-8"))[key]
    return {"caps": dict(entry["caps"]), "fr_caps": dict(entry["fr_caps"]),
            "non_goals": {f"NG-{n}": text for n, text in enumerate(entry.get("non_goals") or [], 1)}}
