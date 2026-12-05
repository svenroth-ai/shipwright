"""Render ``intent.md`` as a read page, or with ``--detail`` as the capability map (intent pyramid U2a2).

    uv run shared/scripts/tools/intent_render.py [--project-root .] [--detail | --summary] [--out FILE]

The page shows every element with id, text and status, the ``Stand vN <hex6>`` line the confirmation questions carry,
and the FR mapping greyed as information. ``--detail`` is one block per capability with one line per FR title,
the scenarios that cross it and test counts; no acceptance-criterion text. Output is a pure function of the files
(no clock), UTF-8 with LF newlines on every platform. A project without ``intent.md`` gets one line and exit 0
(no intent declared); an unparseable file exits 1 with the reason.

``--summary`` (U4, the end of the project phase) writes the read page to ``.shipwright/runtime/intent-page.md`` and prints a short
summary: one line per capability and the path of that page as the link.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.intent_page import load_context, render_detail, render_page  # noqa: E402
from lib.intent_parser import INTENT_RELPATH, parse_intent  # noqa: E402
from lib.intent_stand import stand_line  # noqa: E402
from lib.intent_summary import PAGE_RELPATH, render_summary  # noqa: E402


def render(root: Path, detail: bool, summary: bool = False) -> str:
    path = root / INTENT_RELPATH
    if not path.is_file():
        return f"No intent declared: {INTENT_RELPATH} does not exist.\n"
    doc = parse_intent(path.read_text(encoding="utf-8"))
    stand, ctx = stand_line(doc, root), load_context(root)
    if summary:
        page = root / PAGE_RELPATH
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_bytes(render_page(doc, stand, ctx).encode("utf-8"))
        return render_summary(doc, ctx, str(page.resolve()))
    return render_detail(doc, stand, ctx) if detail else render_page(doc, stand, ctx)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project-root", default=".")
    shape = ap.add_mutually_exclusive_group()
    shape.add_argument("--detail", action="store_true", help="the capability map instead of the page")
    shape.add_argument("--summary", action="store_true", help="write the page to the runtime folder, print a short summary and its link")
    ap.add_argument("--out", help="write here instead of stdout")
    args = ap.parse_args(argv)
    try:
        data = render(Path(args.project_root), args.detail, args.summary).encode("utf-8")
    except (ValueError, OSError) as exc:
        print(f"intent_render: {exc}", file=sys.stderr)
        return 1
    if args.out:
        Path(args.out).write_bytes(data)
    else:
        sys.stdout.buffer.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
