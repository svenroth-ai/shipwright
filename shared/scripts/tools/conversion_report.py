#!/usr/bin/env python3
"""The conversion reports of a generated plugin conversion campaign (campaign dfp-generator, unit G7).

    uv run shared/scripts/tools/conversion_report.py gate1     --definition <file> [--repo-root .] [--use-pin] [--t0-dir DIR] [--out FILE] [--template FILE]
    uv run shared/scripts/tools/conversion_report.py decisions --definition <file> [--repo-root .] [--use-pin] [--t0-dir DIR] [--file FILE] [--json]

``gate1`` renders the one document the operator answers after T0 (``lib.conversion_gate1``): inventory, promise list, truth table, pins,
questions, findings, the weight list with its ``W-nn`` ids, model runs and canary. It reads T0's four outputs (``inventory.json``,
``coverage.json``, ``pins.json``, ``weight.json``) from ``--t0-dir`` (default: the folder ``conversion_campaign.py init`` names for T0), the
findings file and the requirements text; it prints the document (or writes ``--out``). ``--template [FILE]`` also writes an empty decisions file
(default ``<t0-dir>/decisions.json``; refused if the file exists). ``decisions`` validates the answers (default ``<t0-dir>/decisions.json``) and names each problem.

Exit 0 = rendered / valid, 1 = the decisions file is incomplete or wrong (``gate1``: the binding data of T0 names a gap, nothing is rendered), 2 = unusable input (no definition, a T0 output missing, unreadable file).
Writes only the files named by ``--out`` and ``--template``; never anything else, and an answers file that exists is kept (reported on stderr), so a resumed gate can render the document again.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import conversion_binding, conversion_decisions, conversion_gate1, conversion_gate1_binding, gate_hold  # noqa: E402
from lib import conversion_panel_record as panel_record  # noqa: E402
from lib.conversion_panel_record import verify as panel_verify  # noqa: E402
from lib.conversion_coverage import spec_ac_texts  # noqa: E402
from lib.conversion_definition import DefinitionError, load_definition  # noqa: E402
from lib.conversion_repo_view import ViewError, open_view  # noqa: E402
from lib.conversion_gate1_text import plain_language_problems  # noqa: E402
from lib.findings_disposition import analyse, retire_findings, titles  # noqa: E402

T0_FILES = {"inventory": "inventory.json", "coverage": "coverage.json", "pins": "pins.json", "weight": "weight.json", "binding": "binding.json"}   # = conversion_campaign_units.T0_OUTPUTS
BINDING_MARKER = "binding_version.json"   # = conversion_campaign_units.BINDING_MARKER: ``init`` writes it into the campaign directory (G11); without it binding.json is "not run"
PANEL_MARKER = "panel_version.json"   # = conversion_campaign_units.PANEL_MARKER (G12): ``init`` writes it; PANEL_FILE is the sealed record the panel unit leaves in T0's folder
PANEL_FILE = panel_record.PANEL_FILE
DECISIONS_FILE = "decisions.json"


class Unusable(Exception):
    """An input is missing or unreadable (exit 2)."""


def _campaign_slug(definition: dict) -> str:
    """The campaign's name (= ``conversion_campaign_units.campaign_slug_for``: that module lives in another plugin tree, a test pins the two)."""
    return "dfp-" + str(definition["plugin"]).removeprefix("shipwright-")


def t0_dir_for(definition: dict, repo_root: Path, given: str | None) -> Path:
    """``--t0-dir``, else the folder ``conversion_campaign.py init`` names for T0 (same rule as ``conversion_campaign_units.t0_dir``; a test pins them)."""
    if given:
        return Path(given)
    return repo_root / f".shipwright/planning/campaigns/{_campaign_slug(definition)}-t0"


def _no_duplicate_keys(pairs: list) -> dict:
    keys = [k for k, _ in pairs]
    repeated = sorted({k for k in keys if keys.count(k) > 1})
    if repeated:
        raise ValueError(f"the key {', '.join(repeated)} appears twice (the second answer would silently win)")
    return dict(pairs)


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_no_duplicate_keys)
    except (OSError, ValueError) as exc:
        raise Unusable(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise Unusable(f"{path} is not a JSON object")
    return data


def binding_required(definition: dict, repo_root: Path, t0_dir: Path) -> bool:
    """True for a campaign that ``init`` stamped with a binding version (G11): it must hold binding.json before gate 1. An older loop has no stamp.

    The stamp lives in the campaign directory, which git ignores: another checkout does not have it. A binding.json in T0 without a stamp is
    therefore not read as "an older loop" (that would switch the check off in the wrong checkout): run gate 1 and extend in the campaign worktree."""
    stamp = repo_root / ".shipwright" / "planning" / "iterate" / "campaigns" / _campaign_slug(definition) / BINDING_MARKER
    if not stamp.is_file():
        if (t0_dir / T0_FILES["binding"]).is_file():
            raise Unusable(f"{t0_dir / T0_FILES['binding']} exists but the campaign has no {BINDING_MARKER} here ({stamp.parent}): this is not the campaign's own checkout, "
                           "so the check cannot tell a new campaign from an older one. Run gate 1 and extend in the campaign worktree")
        return False
    try:
        ok = _read_json(stamp).get("binding_version") == conversion_binding.VERSION
    except (Unusable, AttributeError):
        ok = False
    if not ok:   # a stamp this tool does not understand never turns the check off
        raise Unusable(f"{stamp} names a binding version this tool does not support ({conversion_binding.VERSION} is supported)")
    return True


def load_inputs(definition: dict, repo_root: Path, t0_dir: Path, view) -> dict:
    need = {k: f for k, f in T0_FILES.items() if k != "binding" or binding_required(definition, repo_root, t0_dir)}
    missing = [str(t0_dir / f) for f in need.values() if not (t0_dir / f).is_file()]
    if missing:
        raise Unusable("T0 has not produced its outputs yet: " + ", ".join(missing))
    findings = repo_root / definition["findings_file"]
    if not findings.is_file():   # T0 must have written it; a wrong path would otherwise read as "no findings" and be approved
        raise Unusable(f"the findings file {findings} does not exist (T0 writes it; an empty file means no findings)")
    try:
        ftext = findings.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Unusable(f"cannot read {findings}: {exc}") from exc
    report, found = analyse(ftext), titles(ftext)
    weight_ids = sorted(i for i in report.findings if i.startswith("W-"))
    if weight_ids:   # W-nn is the weight list's id space: such a row would be missing from the document and its number could clash
        raise Unusable(f"{findings} holds rows named {', '.join(weight_ids)}; findings are named F-nn and the gate document numbers the gates W-nn itself. Rename these rows, then render again")
    if report.errors or report.repeated_ids or set(found) != set(report.findings):
        raise Unusable(f"{findings} cannot be read in full (" + ("; ".join(report.errors) or (f"an id heads two findings: {', '.join(report.repeated_ids)}" if report.repeated_ids else "its findings differ from the disposition reader's")) + "); fix the file first")
    retire, retire_problems = retire_findings(ftext)
    if retire_problems:   # a half-written retire finding must not read as an ordinary finding that can be taken along
        raise Unusable(f"{findings}: " + "; ".join(retire_problems) + "; fix the file first")
    present = {k: f for k, f in need.items()}   # an unstamped campaign (from before G11) never reads binding.json: "not run", its fingerprint stays as it was
    data = {k: _read_json(t0_dir / f) for k, f in present.items()}
    if "binding" in data:
        b = data["binding"]
        if not isinstance(b, dict) or b.get("version") != conversion_binding.VERSION or not isinstance(b.get("blocking"), list) or not isinstance(b.get("chain"), dict):
            raise Unusable(f"{t0_dir / T0_FILES['binding']} is not binding data of version {conversion_binding.VERSION}; produce it again with conversion_tools.py binding")
        if b.get("plugin") != definition["plugin"] or b.get("scope_frs") != definition["scope_frs"]:
            raise Unusable(f"{t0_dir / T0_FILES['binding']} was produced for another plugin or another scope than this definition; produce it again with conversion_tools.py binding")
    return {**data, "ac_texts": spec_ac_texts(view, definition["scope_frs"]), **_panel_inputs(definition, repo_root, t0_dir),
            "finding_titles": found, "findings_text": ftext, "retire": retire}


def _panel_ended_unmerged(repo_root: Path) -> bool:
    state = repo_root / ".shipwright" / "loop_state.json"
    try:
        return gate_hold.panel_ended_unmerged(json.loads(state.read_text(encoding="utf-8-sig"))) if state.is_file() else False
    except (OSError, ValueError, AttributeError):
        return False


def _panel_inputs(definition: dict, repo_root: Path, t0_dir: Path) -> dict:
    """The panel record (G12) and whether the campaign has a panel at all. A record is read back and checked, never taken on its word; a campaign with
    the stamp but no record renders "panel not run" (the unit failed), and one without both predates the panel."""
    stamp = repo_root / ".shipwright" / "planning" / "iterate" / "campaigns" / _campaign_slug(definition) / PANEL_MARKER
    path = t0_dir / PANEL_FILE
    if not path.is_file() or _panel_ended_unmerged(repo_root):   # a panel that ended without a merge left no result: a record on disk is not read
        return {"panel": None, "panel_applies": stamp.is_file()}
    panel = _read_json(path)
    if (problems := panel_verify(panel)):
        raise Unusable(f"{path} is not a sound panel record ({'; '.join(problems)}); the panel unit must produce it again")
    if not panel.get("sealed_at"):
        raise Unusable(f"{path} is not sealed: the panel unit has not finished; gate 1 renders after it")
    return {"panel": panel, "panel_applies": True}


_RENDERED_FIELDS = ("plugin", "scope_frs", "truth_table_axes", "scenarios", "model_for_real_runs", "outward_commands")   # what the document asks approval for


def _fp(d: dict, inp: dict) -> str:
    """Everything the approvals rest on: T0's outputs, the findings text, the criteria wording and the definition fields the document renders."""
    return conversion_decisions.fingerprint({**{k: inp[k] for k in T0_FILES if k in inp}, "findings": inp["findings_text"], "ac_texts": inp["ac_texts"],
                                             "definition": {k: d.get(k) for k in _RENDERED_FIELDS},
                                             **({"panel": inp["panel"]} if inp.get("panel") else {})})   # the record joins the check code: an edit after the panel merged fails ``decisions``


def _write_new(path: Path, text: str) -> bool:
    """Create ``path`` with ``text``; an answers file that exists is kept as it is (False): a resumed gate renders the document again."""
    try:
        with open(path, "x", encoding="utf-8") as fh:   # never overwrite an answer file
            fh.write(text)
    except FileExistsError:
        return False
    except OSError as exc:
        raise Unusable(f"cannot create {path}: {exc}") from exc
    return True


def _protected(out: Path, t0: Path, repo_root: Path, definition: dict, template: str | None, definition_file: str) -> bool:
    """True when writing the document to ``out`` would overwrite the answers, a T0 output or the findings file."""
    mine = out.resolve()
    named = {(t0 / DECISIONS_FILE).resolve(), (repo_root / definition["findings_file"]).resolve(), Path(definition_file).resolve(),
             *([Path(template).resolve()] if template else [])}
    return mine in named or (mine.parent == t0.resolve() and mine.suffix.lower() == ".json")


def _shown(path: Path, repo_root: Path) -> str:
    """The path as the operator should read it: repo-relative when inside the repository (an absolute temp or home path says nothing)."""
    try:
        return path.resolve().relative_to(repo_root).as_posix()
    except ValueError:
        return path.as_posix()


def chain_stops(inp: dict, d: dict, t0: Path, view) -> list[str]:
    """The gaps in the chain from requirement to test, worked out again from the chain in binding.json against the criteria and scope as they are now.

    The stored ``blocking`` list is not read, and the chain is checked against its own test rows and the present intent.md. Binding data whose
    criteria, requirements, intent state or tests do not fit is unusable (exit 2): it was produced for something else, or edited."""
    if "binding" not in inp:
        return []   # an older loop (no stamp, no binding.json): the check does not apply
    try:
        return conversion_gate1_binding.check(inp["binding"], inp["ac_texts"], d["scope_frs"], view)
    except ValueError as exc:
        raise Unusable(f"{t0 / T0_FILES['binding']} {exc}; produce it again with conversion_tools.py binding") from exc


def cmd_gate1(a, d, repo_root, t0, view) -> int:
    inp = load_inputs(d, repo_root, t0, view)
    stops = chain_stops(inp, d, t0, view)
    if stops:   # a gap in the chain from requirement to test: nothing is rendered, nothing is written
        print("conversion_report: gate 1 is not rendered, the chain from requirement to test has gaps:\n  " + "\n  ".join(stops), file=sys.stderr)
        return 1
    name = _shown(Path(a.template) if a.template else t0 / DECISIONS_FILE, repo_root)   # the file the answers really go into
    text = conversion_gate1.render(definition=d, decisions_name=name, fingerprint=_fp(d, inp), **{k: v for k, v in inp.items() if k != "findings_text"})
    if a.out and _protected(Path(a.out), t0, repo_root, d, a.template, a.definition):
        raise Unusable("--out must not be the answers file, the definition, a T0 output or the findings file")   # checked before anything is written
    for problem in plain_language_problems(text):   # data copied from the plugin may carry shorthand: say so, never silently
        print(f"conversion_report: plain-language warning: {problem}", file=sys.stderr)
    if a.out:
        try:
            Path(a.out).write_text(text, encoding="utf-8")
        except OSError as exc:
            raise Unusable(f"cannot write {a.out}: {exc}") from exc
    else:
        sys.stdout.write(text)
    if a.template is not None:   # after the document, so a failed document leaves no file behind
        rows = conversion_decisions.weight_rows(inp["weight"])
        empty = conversion_decisions.template(d["plugin"], list(inp["finding_titles"]), rows, _fp(d, inp), sorted(inp["retire"]))
        target = Path(a.template or t0 / DECISIONS_FILE)
        if not _write_new(target, json.dumps(empty, indent=2, ensure_ascii=False) + "\n"):
            print(f"conversion_report: {target} already exists and is kept as it is (the answers in it are not touched)", file=sys.stderr)
    return 0


def cmd_decisions(a, d, repo_root, t0, view) -> int:
    inp = load_inputs(d, repo_root, t0, view)
    stops = chain_stops(inp, d, t0, view)
    if stops:   # the gate itself is closed: answers to a document that cannot be rendered are not read (extend cannot be answered around the gate)
        print("conversion_report: the answers are not read, the chain from requirement to test has gaps:\n  " + "\n  ".join(stops), file=sys.stderr)
        return 1
    rows = conversion_decisions.weight_rows(inp["weight"])
    path = Path(a.file) if a.file else t0 / DECISIONS_FILE
    data = _read_json(path)
    problems = conversion_decisions.validate(data, d["plugin"], list(inp["finding_titles"]), rows, _fp(d, inp), sorted(inp["retire"]))
    approvals = data.get("approvals") if isinstance(data.get("approvals"), dict) else {}
    summary = {"valid": not problems, "problems": problems, "all_approved": not problems and all(approvals.get(k) == "yes" for k in conversion_decisions.APPROVALS)}
    if not problems:
        summary["resolved"] = conversion_decisions.resolve(data)   # the one reading G8 and G9 use; what a "no" approval stops is G8's decision
    if a.json:
        print(json.dumps(summary, indent=2))
    elif problems:
        print("\n".join(problems))
    else:
        print("decisions file is valid" + ("" if summary["all_approved"] else " (at least one approval is no; the generator's extend decides what that stops)"))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["gate1", "decisions"])
    ap.add_argument("--definition", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--use-pin", action="store_true")
    ap.add_argument("--t0-dir")
    ap.add_argument("--out", help="gate1: write the document here instead of printing it")
    ap.add_argument("--template", nargs="?", const="", help="gate1: also write an empty decisions file (default <t0-dir>/decisions.json; refused if it exists)")
    ap.add_argument("--file", help="decisions: the answer file (default <t0-dir>/decisions.json)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        repo_root = Path(a.repo_root).resolve()
        d = load_definition(a.definition, a.repo_root, use_pin=a.use_pin)
        view = open_view(a.repo_root, d.get("base_commit") if a.use_pin else None)
        fn = {"gate1": cmd_gate1, "decisions": cmd_decisions}[a.command]
        return fn(a, d, repo_root, t0_dir_for(d, repo_root, a.t0_dir), view)
    except (DefinitionError, ViewError, Unusable, ValueError, OSError) as exc:
        print(f"conversion_report: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, AttributeError) as exc:   # a T0 output of the wrong shape
        print(f"conversion_report: a T0 output or the answers file has an unexpected shape ({type(exc).__name__}: {exc})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):   # the document holds non-ASCII text; a Windows console would otherwise raise
        _stream.reconfigure(encoding="utf-8")
    sys.exit(main())
