"""Release-time aggregator for ``CHANGELOG-unreleased.d/``.

Called from ``/shipwright-changelog`` at release time. Reads the Keep-a-
Changelog drop files written by iterate F4, groups them into a versioned
Markdown section, inserts the section at the structural point in
``CHANGELOG.md`` (above the first prior version heading, not blindly at
the top — which would corrupt the standard ``# Changelog`` title), and
deletes only the drop files that were actually included in the snapshot.

Concurrency model:

* The aggregator holds a lock on ``CHANGELOG.md.lock`` for the entire
  read-render-write-cleanup transaction. This matches the existing
  ``append_changelog_entry.py`` locking so a legacy writer and the
  aggregator can never interleave on the same repo.
* A new iterate that writes a drop file between the aggregator's
  snapshot phase and its cleanup phase IS preserved (selective delete
  only touches the snapshot set). That bullet simply lands in the next
  release.

Hand-written ``## [Unreleased]`` bullets: with ``--move-unreleased`` (the
release passes it, operator decision Q5) every bullet under a category heading
moves into the new version (``changelog_unreleased.take``); the rest stays and
is named back in a stderr WARNING, which is all a run without the flag does.

CLI:

    uv run shared/scripts/tools/aggregate_changelog.py \\
        --project-root . \\
        --version 0.3.0 \\
        [--dry-run] [--move-unreleased]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from changelog_sections import section_end, section_starts, unreleased_start  # noqa: E402
import changelog_unreleased  # noqa: E402 — Q5: hand-written entries move into the release
from changelog_splice import (  # noqa: E402 — ONE section SSoT (ADR-045)
    SectionConflict,
    apply_section,
)
from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.changelog_drop_marker import BREAKING_HEADING, split_breaking  # noqa: E402 — Q9: a marked drop leads, under its own heading
from lib.file_lock import LockTimeout, file_lock  # noqa: E402
from tools.write_changelog_drop import (  # noqa: E402
    drop_dir,
)


CHANGELOG_NAME = "CHANGELOG.md"
CHANGELOG_LOCK_NAME = "CHANGELOG.md.lock"

# Max size we'll read from any single drop file — matches the iterate
# entry-file bound so pathological content can't wedge the aggregator.
MAX_DROP_FILE_BYTES = 64 * 1024

# Category render order per Keep-a-Changelog spec.
_CATEGORY_ORDER: tuple[str, ...] = (
    "Added",
    "Changed",
    "Deprecated",
    "Removed",
    "Fixed",
    "Security",
)


class AggregatorError(RuntimeError):
    """Raised when aggregation cannot proceed (missing file, I/O, lock)."""


# Git-Bash on Windows auto-converts a leading-slash argv argument into
# the Bash install root prefix (e.g. ``--bullet /shipwright-adopt`` becomes
# ``C:/Program Files/Git/shipwright-adopt`` before the receiving Python
# script ever sees it). Drop files written via that mangled argv carry
# the prefix verbatim and would publish into CHANGELOG.md unless caught
# at release time. The pattern matches the directory-component path that
# Git-for-Windows installs to by default; portable Git installs that
# write a different prefix are not covered (would require detecting the
# active MSYS root, which we don't try here).
_MSYS_MANGLE_RE = re.compile(
    r"^C:/Program Files/Git/[A-Za-z0-9._-]+(?=[\s/]|$)"
)


def _detect_msys_mangled_bullets(
    by_category: dict[str, list[tuple[str, str]]],
    project_root: Path,
) -> list[tuple[str, str, str]]:
    """Return ``(category, source_relpath, bullet_text)`` for every drop
    file whose bullet text starts with the Git-Bash mangle prefix.

    Reports only the prefix-on-line-one case — that is the documented
    production failure mode (one-bullet-per-drop file, content =
    bullet text). Mid-text occurrences of ``C:/Program Files/Git/`` are
    left alone since they could legitimately reference a real path
    under the Git install dir.
    """
    findings: list[tuple[str, str, str]] = []
    drops_root = drop_dir(project_root)
    for category, bullets in by_category.items():
        for stem, content in bullets:
            first_line = content.lstrip().splitlines()[0] if content.strip() else ""
            if _MSYS_MANGLE_RE.match(first_line):
                drop_relpath = "CHANGELOG.md [Unreleased]" if stem == "unreleased" else (  # Q5: a hand-written entry
                    drops_root / category / f"{stem}.md"
                ).relative_to(project_root)
                findings.append(
                    (category, str(drop_relpath), first_line)
                )
    return findings


def _snapshot_drop_files(project_root: Path) -> tuple[dict[str, list[tuple[str, str]]], list[Path]]:
    """Read all drop files under ``CHANGELOG-unreleased.d/<category>/``.

    Returns ``(by_category, processed_files)``. ``processed_files`` is the
    exact list of paths that ended up in ``by_category`` — only these
    get deleted in the cleanup phase, so a drop file written between the
    snapshot and the cleanup survives into the next release.

    Filenames sort as ``<run_id>_<counter>.md`` lexicographically, which
    preserves insertion order within a single run_id.
    """
    base = drop_dir(project_root)
    by_category: dict[str, list[tuple[str, str]]] = {}
    processed: list[Path] = []
    if not base.is_dir():
        return by_category, processed

    for category in _CATEGORY_ORDER:
        cat_dir = base / category
        if not cat_dir.is_dir():
            continue
        for path in sorted(cat_dir.iterdir()):
            if not path.is_file() or path.is_symlink():
                continue
            if not path.name.endswith(".md"):
                continue
            if path.name.startswith("_") or path.name == ".gitkeep":
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size > MAX_DROP_FILE_BYTES:
                print(
                    f"[aggregate_changelog] skip oversized drop file {path}: {size} bytes",
                    file=sys.stderr,
                )
                continue
            try:
                content = path.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeDecodeError) as exc:
                print(
                    f"[aggregate_changelog] skip unreadable drop {path}: {exc}",
                    file=sys.stderr,
                )
                continue
            if not content:
                continue
            by_category.setdefault(category, []).append((path.stem, content))
            processed.append(path)

    return by_category, processed


def _render_versioned_section(
    version: str,
    release_date: str,
    by_category: dict[str, list[tuple[str, str]]],
) -> str:
    """Render a Keep-a-Changelog versioned section from a category map."""
    lines: list[str] = [f"## [{version}] - {release_date}", ""]
    any_content = False
    breaking, by_category = split_breaking(by_category, _CATEGORY_ORDER)
    for heading, bullets in [(BREAKING_HEADING, breaking), *((c, by_category.get(c) or []) for c in _CATEGORY_ORDER)]:
        if not bullets:
            continue
        any_content = True
        lines.append(f"### {heading}")
        lines.append("")
        for _stem, content in bullets:
            # Each drop file holds raw bullet text without the leading "- ".
            # If a drop accidentally starts with "- " already, don't double it.
            stripped = content.lstrip()
            prefix = "" if stripped.startswith("- ") else "- "
            lines.append(f"{prefix}{stripped}")
        lines.append("")
    if not any_content:
        return ""
    return "\n".join(lines).rstrip() + "\n"


def _atomic_write(path: Path, content: str) -> None:
    """Durable atomic write (tmp + fsync + os.replace) via the shared
    :func:`durable_atomic_write`."""
    durable_atomic_write(path, content)


_BULLET_RE = re.compile(r"^\s*-\s+")


def _legacy_unreleased_bullets(changelog_text: str) -> list[str]:
    """Return the text of every bullet under legacy ``## [Unreleased]``,
    stripped of its leading ``- ``, in document order.

    Uses the shared section predicates rather than a local regex. The local
    one was case-SENSITIVE and bounded the block at the next ``## [`` heading,
    where the shared predicates lowercase the name and stop at the first
    non-body line — so a history using ``## [unreleased]`` got the correct
    insertion point from the shared side and NO warning from this one, and the
    operator was never told about the split-brain.
    """
    lines = changelog_text.splitlines(keepends=True)
    start = unreleased_start(lines)
    if start is None:
        return []
    body = lines[start + 1:section_end(lines, start)]
    return [
        _BULLET_RE.sub("", line).strip()
        for line in body
        if _BULLET_RE.match(line)
    ]


def aggregate(
    project_root: Path,
    version: str,
    *,
    release_date: str | None = None,
    dry_run: bool = False,
    strict: bool = False,
    fail_if_empty: bool = False,
    lock_timeout_seconds: float = 10.0,
    move_unreleased: bool = False,
) -> dict[str, object]:
    """Run one aggregation pass.

    Returns a result dict with ``version``, ``release_date``,
    ``section_written`` (the rendered Markdown — empty when no drops
    found), ``processed_files`` (relative paths),
    ``legacy_unreleased_bullets`` (count) and
    ``legacy_unreleased_bullet_texts`` (each bullet's own text, so the
    operator sees exactly what was left behind, not just how many).

    ``strict``: when True, any MSYS path-mangling finding (Git-Bash on
    Windows converted a leading-slash bullet into ``C:/Program Files/
    Git/...``) raises ``AggregatorError`` instead of just warning. Use
    in release CI to fail-fast.

    ``fail_if_empty``: FR-01.09 criterion 3 — when True, raises
    ``AggregatorError`` instead of quietly reporting an empty section IF
    this version has never been released before (nothing pending AND
    ``version`` does not already head a section in ``CHANGELOG.md``). A
    CONVERGING re-run of an already-released version is unaffected.

    ``move_unreleased`` (Q5): hand-written ``[Unreleased]`` bullets under a
    category heading join the section (``hand_written_entries``; the dry
    run's ``section_preview`` marks them); the rest stays and is named.
    """
    project_root = project_root.resolve()
    release_date = release_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    changelog_path = project_root / CHANGELOG_NAME

    lock_path = project_root / CHANGELOG_LOCK_NAME
    with file_lock(lock_path, timeout_seconds=lock_timeout_seconds):
        by_category, processed = _snapshot_drop_files(project_root)
        original = changelog_path.read_text(encoding="utf-8") if changelog_path.exists() else "# Changelog\n\n"
        remaining, moved, left = changelog_unreleased.take(original, _CATEGORY_ORDER) if move_unreleased else (original, {}, None)
        drops_only = {c: list(b) for c, b in by_category.items()}
        for category, texts in moved.items():  # after the drops of the same category, in document order
            by_category.setdefault(category, []).extend(("unreleased", t) for t in texts)

        # MSYS path-mangling linter — runs BEFORE rendering so strict
        # mode aborts without a half-written CHANGELOG.md.
        msys_findings = _detect_msys_mangled_bullets(by_category, project_root)
        for category, relpath, first_line in msys_findings:
            print(
                f"[aggregate_changelog] WARNING: MSYS/Git-Bash path "
                f"mangling detected in {relpath} ({category}): "
                f"bullet starts with {first_line!r}. The leading "
                f"'C:/Program Files/Git/' prefix is almost certainly "
                f"a Git-Bash auto-conversion of a leading slash in the "
                f"original --bullet argv. Edit the drop file and strip "
                f"the prefix before publishing.",
                file=sys.stderr,
            )
        if msys_findings and strict:
            raise AggregatorError(
                f"refusing to aggregate: {len(msys_findings)} drop file(s) "
                f"contain MSYS/Git-Bash path-mangling; strict mode is on"
            )

        section = _render_versioned_section(version, release_date, by_category)

        if not section:
            # Nothing pending. This is also how a COMPLETED release re-runs:
            # the section is already recorded and its drops are gone, so the
            # changelog is never read and no refusal arm can fire — UNLESS
            # fail_if_empty is asking us to tell the two apart.
            if fail_if_empty:
                already_released = False
                if changelog_path.exists():
                    existing_lines = changelog_path.read_text(
                        encoding="utf-8"
                    ).splitlines(keepends=True)
                    already_released = bool(section_starts(existing_lines, version))
                if not already_released:
                    raise AggregatorError(
                        f"nothing to release for version {version}: no changelog "
                        "drops pending in CHANGELOG-unreleased.d/, and "
                        f"{version} does not already exist in {CHANGELOG_NAME} "
                        "— refusing to tag an empty release"
                    )
            return {
                "version": version,
                "release_date": release_date,
                "section_written": "",
                "processed_files": [],
                "legacy_unreleased_bullets": 0,
                "legacy_unreleased_bullet_texts": [],
                "msys_mangled_findings": [],
                "changelog_updated": False,
                "section_action": "none",
            }

        changelog_text = remaining
        legacy_bullet_texts = _legacy_unreleased_bullets(changelog_text) if left is None else left  # Q5: take() names what stayed, past a column-0 line too
        if moved:
            named = "\n".join(f"  - {t.splitlines()[0]}" for texts in moved.values() for t in texts)
            print(f"[aggregate_changelog] {sum(map(len, moved.values()))} hand-written bullet(s) under [Unreleased] "
                  f"move into version {version}:\n{named}", file=sys.stderr)
        if legacy_bullet_texts:
            named = "\n".join(f"  - {b}" for b in legacy_bullet_texts)
            print(
                f"[aggregate_changelog] WARNING: CHANGELOG.md still contains "
                f"{len(legacy_bullet_texts)} bullet(s) under the legacy "
                f"[Unreleased] section, NOT included in version {version}:\n"
                f"{named}\n"
                f"Merge them manually or accept the split-brain.",
                file=sys.stderr,
            )

        # Decide BEFORE anything is written or consumed: a refusal must leave
        # the release exactly as it found it, under --dry-run too.
        try:
            new_text, action = apply_section(
                changelog_text, version, section, str(changelog_path)
            )
        except SectionConflict as exc:
            # Re-typed so this module's CLI contract (AggregatorError → exit 1)
            # is unchanged; the shared splice stays independent of it.
            raise AggregatorError(str(exc)) from exc
        wrote = False

        if not dry_run:
            if action != "unchanged" or new_text != original:  # Q5: the moved bullets leave [Unreleased] too
                _atomic_write(changelog_path, new_text)
                wrote = True
            for p in processed:
                try:
                    p.unlink()
                except FileNotFoundError:
                    continue
                except OSError as exc:
                    print(
                        f"[aggregate_changelog] warn: could not unlink {p}: {exc}",
                        file=sys.stderr,
                    )

        return {
            "version": version,
            "release_date": release_date,
            "section_written": section,
            "processed_files": [
                str(p.relative_to(project_root)) for p in processed
            ],
            "legacy_unreleased_bullets": len(legacy_bullet_texts),
            "legacy_unreleased_bullet_texts": legacy_bullet_texts,
            "msys_mangled_findings": [
                {"category": cat, "drop_file": rp, "first_line": fl}
                for cat, rp, fl in msys_findings
            ],
            # "bytes were written", NOT "the run succeeded": a converging
            # re-run finds the file already saying exactly this, writes
            # nothing, and still consumes the drops.
            "changelog_updated": wrote,
            "section_action": action,
            "hand_written_entries": [{"category": c, "text": t} for c, ts in moved.items() for t in ts],
            **({"section_preview": _render_versioned_section(version, release_date, {
                **drops_only, **{c: drops_only.get(c, []) + [("unreleased", t) for t in ts]
                                 for c, ts in changelog_unreleased.marked(moved).items()}})} if dry_run else {}),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0] if __doc__ else None
    )
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--version", required=True, help="e.g. 0.3.0")
    parser.add_argument("--release-date", help="YYYY-MM-DD (default: today UTC)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Render section and report would-be-deletions without modifying disk",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help=(
            "Treat MSYS/Git-Bash path-mangling findings as errors: refuse "
            "to aggregate (exit 1) instead of just warning. Recommended "
            "for release CI."
        ),
    )
    parser.add_argument(
        "--fail-if-empty",
        action="store_true",
        help=(
            "Refuse (exit 1) instead of silently reporting an empty section "
            "when this version has never been released before — a "
            "converging re-run of an ALREADY-released version still "
            "succeeds. Recommended for release CI (FR-01.09 #3: nothing "
            "recorded means saying so and stopping, not tagging an empty "
            "release)."
        ),
    )
    parser.add_argument("--move-unreleased", action="store_true",
                        help="move hand-written [Unreleased] bullets under a category heading into the release (Q5)")
    parser.add_argument("--lock-timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    try:
        result = aggregate(
            Path(args.project_root),
            args.version,
            release_date=args.release_date,
            dry_run=args.dry_run,
            strict=args.strict,
            fail_if_empty=args.fail_if_empty,
            lock_timeout_seconds=args.lock_timeout,
            move_unreleased=args.move_unreleased,
        )
    except LockTimeout as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except AggregatorError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
