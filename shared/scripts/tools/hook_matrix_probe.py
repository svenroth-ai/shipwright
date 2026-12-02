#!/usr/bin/env python3
"""Run the hook matrix with the hooks of another commit (root-files campaign R1e-1, BRIEF 14.6 / 14.8).

    hook_matrix_probe.py --ref v0.37.0 [--shared-ref v0.38.0] [--mirror-ref v0.38.0] [--repo .] [--jobs 4]

The per-PR test (``shared/tests/test_hook_matrix_migrated_layout.py``) runs the matrix with the hooks of
HEAD. This tool runs it with the ``plugins/`` and ``shared/`` trees of *ref*, extracted with
``git archive`` into a temp directory (no worktree is registered in the repo, so an interrupted run
leaves nothing behind but a temp folder), against the migrated fixture built by THIS tree's resolver
and stub renderer. Every registered entry runs; nothing is collapsed, because an old version's plugin
copies may differ.

An installed plugin version does not bring its own ``shared/``: every cached version resolves
``${CLAUDE_PLUGIN_ROOT}/../../shared`` to the ONE shared tree of the cache, copied from whichever release
synced it last, and shared code reaches ``<shared>/../plugins`` (the cache's plugin mirror, filled from
the newest installed version). The probe builds that cache shape: plugin roots from ``--ref``, ``shared/``
from ``--shared-ref`` (default ``--ref``), the mirror from ``--mirror-ref`` (default ``--shared-ref``), so
R3's cutover gate runs every combination a consumer can load (14.8) and refuses to create a stub on any
non-zero exit. The report's ``scope`` names the project states that ran: ``idle`` plus an active iterate, an armed gate, a slash command, review transcripts (a state no hook of the ref concerns is not claimed); R3 requires more than ``idle``. The states are built in the file formats of THIS tree: a ref that reads them differently runs them as idle, so use reviewed release refs; a state that cannot be built exits 2.. Use it for reviewed release refs only: it executes that ref's hook
commands with your permissions (GitHub logged out, project root pinned to the fixture). It retires with
the stub (BRIEF 4.6).

Exit 0: every hook ran and none did harm. 1: at least one violation (listed). 2: the probe could not
judge (bad ref, no hooks found, a manifest it cannot read, a hook that could not start) - never 0.
The matrix proves no harm in the migrated layout; it does not prove a feature still works.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import hook_matrix as hm  # noqa: E402
import hook_matrix_fixture as fx  # noqa: E402
import hook_matrix_states as hs  # noqa: E402

EXIT_CLEAN, EXIT_VIOLATION, EXIT_INFRA = 0, 1, 2


def extract(repo: Path, ref: str, dest: Path, *trees: str) -> None:
    """*trees* of *ref* into *dest* (``CalledProcessError`` on a bad ref)."""
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", ref, *trees],
                          capture_output=True, check=True).stdout
    root = dest.resolve()
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for member in tar:  # no extractall: every entry is checked and written here
            target = (dest / member.name).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"archive entry {member.name!r} leaves {dest}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isreg():
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tar.extractfile(member)
                if src is None:
                    raise ValueError(f"archive entry {member.name!r} cannot be read")
                target.write_bytes(src.read())
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
            # links and special files are skipped: the hooks run from plain files


def remove_tree(path: Path) -> None:
    """Delete *path* even where git left read-only object files (Windows); warn if anything stays."""
    def _retry(func, target, _exc):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_retry)
    else:
        shutil.rmtree(path, onerror=_retry)  # the 3.11 spelling of onexc


#: The project states the matrix runs hooks in. R1e-2 adds the stateful ones (BRIEF 16).
def scope_of(runs: list) -> str:
    """The project states that actually ran (a state no hook of this ref concerns is not claimed)."""
    ran = {s.name for _, s in runs if s}
    return "idle" + "".join(f"+{s.name}" for s in hs.STATES if s.name in ran)


def probe(repo: Path, ref: str, jobs: int, work: Path, shared_ref: str | None = None,
          mirror_ref: str | None = None) -> dict:
    """Cache shape: ``cache/pv/<plugin>`` (``--ref``) so that ``<plugin root>/../../shared`` is
    ``cache/shared`` (``--shared-ref``) and ``cache/shared/../plugins`` is the mirror (``--mirror-ref``)."""
    shared_ref = shared_ref or ref
    mirror_ref = mirror_ref or shared_ref
    cache = work / "cache"
    extract(repo, ref, work / "ref", "plugins")
    cache.mkdir(parents=True)
    (work / "ref" / "plugins").rename(cache / "pv")
    extract(repo, shared_ref, cache, "shared")
    extract(repo, mirror_ref, cache, "plugins")
    tree = cache / "pv"
    cases = hm.per_tool(hm.enumerate_hooks(tree))
    if not cases:
        raise hm.HookManifestError(f"no command hooks registered at {ref}")
    templates = fx.build_templates(work / "templates")

    runs = [(case, state) for case in cases for state in (None, *hs.for_event(case.event))]

    def one(item: tuple[int, tuple[hm.HookCase, object]]) -> dict:
        i, (case, state) = item
        found = fx.check_case(case, tree, templates, work / f"case-{i}", head=False, state=state)
        return {"case": case.case_id(), "runtime": case.runtime, "state": state.name if state else "idle",
                "findings": found}

    with ThreadPoolExecutor(max(1, jobs)) as pool:
        results = list(pool.map(one, enumerate(runs)))
    return {"ref": ref, "shared_ref": shared_ref, "mirror_ref": mirror_ref, "scope": scope_of(runs),
            "entries": len(cases), "runs": len(runs), "results": results}


def verdict(report: dict) -> int:
    findings = [f for r in report["results"] for f in r["findings"]]
    if any(f.startswith(fx.INFRA) for f in findings):
        return EXIT_INFRA
    return EXIT_VIOLATION if any(not f.startswith(fx.NOTE) for f in findings) else EXIT_CLEAN


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ref", required=True, help="commit-ish whose hooks run (a reviewed release ref)")
    ap.add_argument("--shared-ref", default=None, help="commit-ish whose shared/ the hooks run with (default --ref)")
    ap.add_argument("--mirror-ref", default=None, help="commit-ish of the cache's plugin mirror (default --shared-ref)")
    ap.add_argument("--repo", default=".", type=Path, help="repository holding the ref (default: cwd)")
    ap.add_argument("--jobs", default=4, type=int, help="hooks run in parallel (default 4)")
    args = ap.parse_args(argv)
    work = Path(tempfile.mkdtemp(prefix="hook-matrix-probe-"))
    try:
        report = probe(args.repo, args.ref, args.jobs, work, args.shared_ref, args.mirror_ref)
        code = verdict(report)
    except (subprocess.CalledProcessError, hm.HookManifestError, OSError, tarfile.TarError, ValueError) as exc:
        detail = exc.stderr.decode("utf-8", "replace").strip() if isinstance(exc, subprocess.CalledProcessError) \
            and exc.stderr else str(exc)
        report, code = {"ref": args.ref, "error": f"{type(exc).__name__}: {detail}"}, EXIT_INFRA
    except Exception as exc:  # noqa: BLE001 - anything else is still "could not judge", never "harm"
        report, code = {"ref": args.ref, "error": f"unexpected {type(exc).__name__}: {exc}"}, EXIT_INFRA
    finally:
        try:
            remove_tree(work)
        except OSError as exc:
            print(f"hook_matrix_probe: could not remove {work}: {exc}", file=sys.stderr)
    report["exit"] = code
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
