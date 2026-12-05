"""Write ``intent.md`` for the project phase (intent pyramid U4): a draft from plain input, and the confirm step.

    uv run shared/scripts/tools/intent_write.py draft   --from-json FILE [--project-root .]
    uv run shared/scripts/tools/intent_write.py confirm [--project-root .]
    uv run shared/scripts/tools/intent_write.py ready   [--project-root .]

``draft`` reads a JSON file (``product``, ``intent`` / ``non_goals`` / ``scenarios`` as lists of texts, ``capabilities`` as a list
of ``{"name", "text"}``), assigns the ids, marks every element ``assumption`` and writes ``.shipwright/planning/intent.md`` through
the canonical writer. It refuses while the file already holds a ``confirmed`` element. ``confirm`` is run after the confirmation
dialogs: it marks an element ``confirmed`` only when the hook's records in ``.shipwright/intent-confirmations.d/`` show a verified
accept of its CURRENT text, and drops a non-goal the person unticked. It never writes a record. ``ready`` is the guard Step 6 runs
before the first requirement: exit 1 unless ``intent.md`` parses and holds a capability and a key scenario (it prints their ids for the
``Capability`` column). Prints a JSON report; exit 0 ok, 1 refused (message on stderr, no report). A third outcome: ``confirm`` exits 1 with the report on stdout
and the ``unresolved`` lines on stderr, and leaves the file untouched (so ``draft`` still works); run it again after fixing them.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.intent_confirmation import CONFIRM_DIR_REL  # noqa: E402
from lib.intent_draft import confirm_doc, draft_text, ready_report  # noqa: E402
from lib.intent_parser import INTENT_RELPATH  # noqa: E402


def _read(path: Path) -> str | None:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else None


def _record_files(root: Path) -> dict[str, str]:
    folder = root / CONFIRM_DIR_REL
    return {p.name: _read(p) or "" for p in sorted(folder.glob("*.jsonl"))} if folder.is_dir() else {}


_ID_RE = re.compile(r"\b(?:INT|NG|CAP|SCN)-\d{2,}\b")


def _issued_ids(root: Path) -> frozenset[str]:
    """Every intent id the project has used: the confirmation records and the requirement specs name them, so a dropped id is never refilled."""
    found: set[str] = set()
    for text in _record_files(root).values():
        found.update(_ID_RE.findall(text))
    planning = root / ".shipwright" / "planning"
    for spec in sorted(planning.glob("*/spec.md")) if planning.is_dir() else []:
        found.update(_ID_RE.findall(_read(spec) or ""))
    return frozenset(found)


def _emit(report: dict) -> None:
    """The report as UTF-8 bytes: a Windows pipe encodes ``print`` in the console code page and fails on a name like a CJK capability."""
    sys.stdout.buffer.write((json.dumps(report, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def _apply_mode(tmp: Path, path: Path) -> None:
    """mkstemp creates 0600 on POSIX: keep the old file's mode, else the umask default (no effect on Windows)."""
    if path.exists():
        mode = path.stat().st_mode & 0o7777
    else:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    os.chmod(tmp, mode)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")      # unique name: two sessions never share a temp file
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(text.encode("utf-8"))       # LF bytes on every platform: the digest is a hash of the content
        _apply_mode(tmp, path)
        os.replace(tmp, path)                        # an interrupted write never leaves half a file
    finally:
        tmp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=["draft", "confirm", "ready"])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--from-json", help="draft: the input file")
    args = ap.parse_args(argv)
    root = Path(args.project_root)
    target = root / INTENT_RELPATH
    try:
        if args.mode == "draft":
            if not args.from_json:
                raise ValueError("draft needs --from-json FILE")
            spec = json.loads(Path(args.from_json).read_text(encoding="utf-8-sig"))
            _write(target, draft_text(spec, _read(target), _issued_ids(root)))
            report = {"written": INTENT_RELPATH, "status": "all assumption"}
        elif args.mode == "ready":
            report = ready_report(_read(target))
        else:
            text = _read(target)
            if text is None:
                raise ValueError(f"{INTENT_RELPATH} does not exist")
            new_text, report = confirm_doc(text, _record_files(root))
            if report["unresolved"]:      # code, not prose, is the guard: F11 would red on these, so Step 8 does not finish green
                _emit(report)             # the file stays untouched: a confirmed element would freeze it and `draft` could not re-ask the dialog
                print("intent_write: unresolved confirmation problems (ask dialog 1 again or fix the element): " + "; ".join(report["unresolved"]), file=sys.stderr)
                return 1
            if new_text != text:
                if _read(target) != text:      # a draft landed while this ran: single-session contract, so refuse instead of overwriting it
                    raise ValueError(f"{INTENT_RELPATH} changed while confirming: run confirm again")
                _write(target, new_text)
    except (ValueError, OSError) as exc:
        print(f"intent_write: {exc}", file=sys.stderr)
        return 1
    _emit(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
