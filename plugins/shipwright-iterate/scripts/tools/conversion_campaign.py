#!/usr/bin/env python3
"""Start a plugin conversion campaign from its definition (campaign dfp-generator, unit G6).

    conversion_campaign.py check <plugin> [--definition FILE] [--repo-root DIR] [--use-pin] [--skip NAME]... [--ignore-ref REF]... [--json]
    conversion_campaign.py extend <plugin> --confirmed-by NAME --session-id ID [--t0-dir DIR] [--decisions FILE] [--allow-root]
    conversion_campaign.py init  <plugin> [--definition FILE] [--repo-root DIR] [--use-pin] [--skip NAME]... [--ignore-ref REF]...
                                          [--campaign-slug SLUG] [--allow-root] [--json]

``check`` runs programme section 2 (Q1 artifacts, cache sync, cluster report per FR, overlap with open branches and
worktrees) and prints the problems; exit 0 = no blocking problem, 1 = blocking problems, 2 = unusable input (no or
invalid definition). (``init`` writes T0 and the panel unit Tq, which depends on T0; ``extend`` waits for both.) ``--skip`` (one of q1, cache-sync, cluster, overlap) is the operator's explicit choice not to run a
check; it is echoed in the report, and so is each ``--ignore-ref`` (one branch or worktree the operator knows is not an overlap).

``init`` must run in the campaign worktree (``.worktrees/campaign-<slug>``, the directory campaign mode uses as its project root:
the campaign directory is gitignored, so a campaign written elsewhere is invisible to it); it refuses any other root unless
``--allow-root`` is given. It runs the same check first and writes nothing when it blocks. Otherwise it writes **T0 and the panel unit Tq** (G12; Tq depends on T0), through
``campaign_init.py`` (``status.json``, ``campaign.md``, the unit spec; it refuses a ``large`` unit), writes ``UNITS.json``
beside them, then ``autonomous_loop.py init``, then sets the gate hold (``lib.gate_hold``): the loop stays open after T0
merges, ``next-batch`` answers exit 7, and ``extend`` (G8) continues after gate 1. It refuses a campaign directory or a
loop state that already exists. Exit 0 = done, 1 = refused or failed part-way (the message names what was written).

``extend`` runs after gate 1 (``lib.conversion_extend``): it reads the validated decisions file once, appends Ts (only if T0 planned a test seam), T1, Tp,
T2..Tn (one per extraction block of T0's inventory), Tw, Tr, Tz and the fix-wave units (after Tz) to the held loop, and clears the hold in the same write.

Reference: ``skills/iterate/references/campaign-step-gate-hold.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
sys.path.insert(0, str(_HERE.parent))
sys.path.insert(0, str(_HERE.parents[1] / "lib"))


def _shared_scripts() -> Path:
    for parent in _HERE.parents:
        if (parent / "shared" / "scripts").is_dir():
            return parent / "shared" / "scripts"
    return _HERE.parents[4] / "shared" / "scripts"  # historical fallback, as campaign_init.py


SHARED_SCRIPTS = _shared_scripts()
sys.path.insert(0, str(SHARED_SCRIPTS))

try:
    import jsonschema  # noqa: F401  (the definition validator needs it; the monorepo root declares it)
except ImportError:
    sys.exit("conversion_campaign: the 'jsonschema' package is missing; run this with `uv run` from the repository root.")

import conversion_campaign_check as ccheck  # noqa: E402
import conversion_campaign_units as cunits  # noqa: E402
import conversion_extend as cextend  # noqa: E402
from campaign_init import init_campaign  # noqa: E402
from lib.conversion_definition import DefinitionError, default_path, load_definition  # noqa: E402
from lib.gate_hold import LockTimeout, set_hold  # noqa: E402  (LockTimeout of the module that raises it)

EXIT_OK, EXIT_BLOCKED, EXIT_UNUSABLE = 0, 1, 2
STATE_REL = ".shipwright/loop_state.json"


def _find_definition(plugin: str, repo_root: Path, given: str | None) -> Path:
    if given:   # a relative path is read from the current directory when it exists there, else from the repository root
        return Path(given) if Path(given).exists() or Path(given).is_absolute() else repo_root / given
    for name in dict.fromkeys((plugin, f"shipwright-{plugin}")):
        if default_path(name, repo_root).is_file():
            return default_path(name, repo_root)
    return default_path(plugin, repo_root)   # the load error then names where it looked


def _definition_ref(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _load(args) -> tuple[dict, Path, Path, str] | None:
    repo_root = Path(args.repo_root).resolve()
    path = _find_definition(args.plugin, repo_root, args.definition)
    try:
        definition = load_definition(path, repo_root, use_pin=args.use_pin)
    except DefinitionError as exc:
        print("conversion_campaign: the definition is unusable:\n  " + "\n  ".join(str(p) for p in exc.problems), file=sys.stderr)
        return None
    slug = args.campaign_slug or cunits.campaign_slug_for(definition)
    return definition, repo_root, path, slug


def _render(report: dict) -> str:
    lines = [f"conversion campaign check for {report['plugin']}: " + ("ok" if report["ok"] else "BLOCKED")]
    lines += [f"  skipped (operator's choice): {s}" for s in report["skipped"]]
    lines += [f"  ignored (operator's choice): {r}" for r in report.get("ignored_refs", [])]
    for r in report.get("cluster", []):
        lines.append(f"  {r['fr']}: {r['ac_count']} criteria, splittable = {r['verdict']}")
    for r in report.get("overlap", []):
        lines.append(f"  overlap: {r['source']} touches {', '.join(r['files'][:3])}")
    lines += [f"  [{p['severity']}] {p['check']}: {p['message']}" for p in report["problems"]]
    return "\n".join(lines)


def _check(args, definition: dict, repo_root: Path, slug: str) -> dict:
    return ccheck.run_check(definition, str(repo_root), own_slug=slug, skip=tuple(args.skip), ignore_refs=tuple(args.ignore_ref))


def cmd_check(args) -> int:
    loaded = _load(args)
    if loaded is None:
        return EXIT_UNUSABLE
    definition, repo_root, _path, slug = loaded
    report = _check(args, definition, repo_root, slug)
    print(json.dumps(report, indent=2) if args.json else _render(report))
    return EXIT_OK if report["ok"] else EXIT_BLOCKED


def _recovery(state: Path, slug: str) -> str:
    return (f"Recovery: `gate_hold.py status --state {state}`; a loop without a hold gets one with "
            f"`gate_hold.py set --state {state} --campaign {slug}`; a crash between the T0 write and the hold shows as UNITS.json present "
            "with no gate_hold in the status output; a half-written campaign directory is removed by hand")


def _run_loop_init(repo_root: Path, state: Path, status: Path) -> tuple[int, str]:
    argv = [sys.executable, str(SHARED_SCRIPTS / "lib" / "autonomous_loop.py"), "init", "--state", str(state),
            "--units-from", str(status), "--kind", "sub_iterate", "--branch-strategy", "serial",
            "--root-session-id", os.environ.get("SHIPWRIGHT_ROOT_SESSION_ID", "")]
    r = subprocess.run(argv, cwd=str(repo_root), capture_output=True, timeout=120)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", errors="replace").strip()


def cmd_init(args) -> int:
    loaded = _load(args)
    if loaded is None:
        return EXIT_UNUSABLE
    definition, repo_root, path, slug = loaded
    if repo_root.name != f"campaign-{slug}" and not args.allow_root:
        print(f"conversion_campaign init: refused, {repo_root} is not the campaign worktree campaign-{slug} (campaign mode reads the "
              "gitignored campaign directory only from there; create it with setup_iterate_worktree.py --slug "
              f"campaign-{slug}, or pass --allow-root on purpose)", file=sys.stderr)
        return EXIT_BLOCKED
    report = _check(args, definition, repo_root, slug)
    if not report["ok"]:
        print(json.dumps(report, indent=2) if args.json else _render(report))
        print("conversion_campaign init: refused, nothing written (fix the blocking problems or skip a check on purpose)", file=sys.stderr)
        return EXIT_BLOCKED
    state = repo_root / STATE_REL
    campaign_dir = repo_root / ".shipwright" / "planning" / "iterate" / "campaigns" / slug
    if campaign_dir.exists() or state.exists():
        print(f"conversion_campaign init: refused, {campaign_dir if campaign_dir.exists() else state} already exists "
              f"(init writes a new campaign; it never overwrites or resumes one). {_recovery(state, slug)}", file=sys.stderr)
        return EXIT_BLOCKED
    ref = _definition_ref(path, repo_root)
    if ref.startswith("/") or ref[1:2] == ":":
        print(f"conversion_campaign init: refused, the definition {path} is outside the repository; the generated unit would name a "
              "path no other checkout has", file=sys.stderr)
        return EXIT_BLOCKED
    units = cunits.units_for(definition, slug, ref)
    try:
        written = init_campaign(repo_root, slug, f"Convert {definition['plugin']} to deterministic-first (generated from its definition).",
                                units, "serial")
    except (ValueError, OSError) as exc:
        print(f"conversion_campaign init: campaign_init refused: {exc}. {_recovery(state, slug)}", file=sys.stderr)
        return EXIT_BLOCKED
    campaign_dir = Path(written["campaign_dir"])
    try:
        (campaign_dir / "UNITS.json").write_text(json.dumps(units, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (campaign_dir / cunits.BINDING_MARKER).write_text(json.dumps({"binding_version": cunits.BINDING_VERSION}) + "\n", encoding="utf-8")   # gate 1 then requires binding.json
        (campaign_dir / cunits.PANEL_MARKER).write_text(json.dumps({"panel_version": cunits.PANEL_VERSION}) + "\n", encoding="utf-8")   # the loop carries Tq: gate 1 shows the panel
        rc, out = _run_loop_init(repo_root, state, Path(written["status_path"]))
    except (OSError, subprocess.SubprocessError) as exc:
        rc, out = 1, f"{type(exc).__name__}: {exc}"
    if rc != 0:
        print(f"conversion_campaign init: the campaign files are written ({campaign_dir}) but autonomous_loop init failed "
              f"(exit {rc}): {out}. {_recovery(state, slug)}", file=sys.stderr)
        return EXIT_BLOCKED
    try:
        hold = set_hold(state, campaign=slug)
    except (ValueError, OSError, LockTimeout) as exc:
        print(f"conversion_campaign init: the loop is initialized but the gate hold could not be set: {exc}. {_recovery(state, slug)}", file=sys.stderr)
        return EXIT_BLOCKED
    loop_id = json.loads(state.read_text(encoding="utf-8")).get("loop_id")
    unverified = [f"{p['check']}: {p['message']}" for p in report["problems"] if p["severity"] == "advisory"]
    result = {"campaign": slug, "loop_id": loop_id, "unverified": unverified, "campaign_dir": str(campaign_dir), "state": str(state), "units": [u["id"] for u in units],
              "gate_hold": hold, "skipped_checks": report["skipped"], "ignored_refs": report["ignored_refs"]}
    print(json.dumps(result, indent=2) if args.json else
          f"initialized campaign {slug} (loop {loop_id}): unit(s) {', '.join(result['units'])}; gate hold set ({hold['set_at']}). Start it with campaign mode."
          + "".join(f"{chr(10)}  not verified: {u}" for u in unverified))
    return EXIT_OK


def cmd_extend(args) -> int:
    loaded = _load(args)
    if loaded is None:
        return EXIT_UNUSABLE
    definition, repo_root, path, slug = loaded
    if repo_root.name != f"campaign-{slug}" and not args.allow_root:
        print(f"conversion_campaign extend: refused, {repo_root} is not the campaign worktree campaign-{slug}", file=sys.stderr)
        return EXIT_BLOCKED
    return cextend.extend(definition=definition, repo_root=repo_root, definition_file=str(path), definition_ref=_definition_ref(path, repo_root), slug=slug,
                          confirmed_by=args.confirmed_by, session_id=args.session_id, shared_scripts=SHARED_SCRIPTS, use_pin=args.use_pin,
                          t0_dir=Path(args.t0_dir) if args.t0_dir else None, decisions_file=Path(args.decisions) if args.decisions else None)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("check", cmd_check), ("init", cmd_init), ("extend", cmd_extend)):
        sp = sub.add_parser(name)
        sp.add_argument("plugin", help="plugin name, e.g. grade or shipwright-grade")
        sp.add_argument("--definition", default=None, help="definition file (default: plugins/<plugin>/conversion_definition.json)")
        sp.add_argument("--repo-root", default=".")
        sp.add_argument("--use-pin", action="store_true", help="read the facts at the definition's base_commit (fixtures)")
        sp.add_argument("--skip", action="append", default=[], choices=ccheck.CHECKS, help="do not run this check (repeatable)")
        sp.add_argument("--ignore-ref", action="append", default=[], help="a branch or ref the overlap check should not count (repeatable)")
        sp.add_argument("--json", action="store_true")
        if name == "extend":
            sp.add_argument("--campaign-slug", default=None)
            sp.add_argument("--allow-root", action="store_true", help="run in a root that is not .worktrees/campaign-<slug>")
            sp.add_argument("--confirmed-by", required=True, help="the operator who wrote the decisions file (recorded; an agent never writes it)")
            sp.add_argument("--session-id", required=True, help="this session's id: the campaign session lock is taken fresh under it")
            sp.add_argument("--t0-dir", default=None, help="T0's output folder (default: the one init names)")
            sp.add_argument("--decisions", default=None, help="the decisions file (default <t0-dir>/decisions.json)")
        elif name == "init":
            sp.add_argument("--campaign-slug", default=None)
            sp.add_argument("--allow-root", action="store_true", help="run in a root that is not .worktrees/campaign-<slug>")
        else:
            sp.set_defaults(campaign_slug=None, allow_root=True)
        sp.set_defaults(fn=fn)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
