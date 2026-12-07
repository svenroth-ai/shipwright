"""A conversion campaign ready for its test-removal units (campaign dfp-binding, G13): a real git repository with a remote, a sealed panel record made by
the panel library with fake voices, ``T0``, ``Tq`` and ``Tz`` merged, and the recorded answers. The checker is run as the command a unit runs."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_binding_helpers import DEFINITION, ROOT, T, pytest_file  # noqa: E402,F401

sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_wave as cli  # noqa: E402
from conversion_panel_helpers import BASE, NOW, Fake, panel, repo, verdict, view  # noqa: E402
from lib import conversion_decisions, conversion_panel_auth as auth, conversion_removal_record as crr  # noqa: E402

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test",
       "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
DEF_FILE = "plugins/acme/conversion_definition.json"
RUN = "iterate-2026-12-07-run-"
A, B = f"{T}/test_cand_a.py::test_alone_a", f"{T}/test_cand_a.py::test_alone_b"
KEEP = f"{T}/test_cand_a.py::test_zz_marked"
ONE = pytest_file("def test_alone_a():\n    import lonely\n    assert lonely.lonely() == 2\n")
TWO = ONE + "\n\ndef test_alone_b():\n    import lonely\n    assert lonely.lonely() + 1 == 3\n"


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", env={**os.environ, **ENV}, check=True).stdout.strip()


def write(root: Path, rel: str, text: str | None) -> None:
    path = root / rel
    if text is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class Camp:
    def __init__(self, tmp: Path, candidates: dict[str, str] | None = None, extra: dict | None = None):
        self.root = repo(tmp / "w", candidates if candidates is not None else {"test_cand_a.py": ONE}, extra)
        root = self.root
        write(root, DEF_FILE, json.dumps(DEFINITION, indent=2))
        write(root, ".gitignore", ".shipwright/loop_state.json\n.shipwright/planning/iterate/campaigns/\n__pycache__/\n")
        write(root, DEFINITION["findings_file"], "# Findings\n")
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "core.autocrlf", "false")
        self._commit("base")
        bare = tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
        git(root, "remote", "add", "origin", str(bare))
        self.seen = git(root, "rev-parse", "HEAD")
        self.t0 = root / T0
        self.t0.mkdir(parents=True)
        self.record = self._panel()
        write(root, f"{T0}/weight.json", json.dumps({"entries": [], "counts": {"entries": 0}}))
        write(root, f"{T0}/pins.json", json.dumps({"pinned_files": {}}))
        write(root, f"{T0}/orphans.json", json.dumps({"orphans": []}))
        merged = self._commit("T0, Tq and Tz")
        self.push()
        self.rows = {test: self.record["candidates"][test]["id"] for test, row in self.record["resolved"].items() if row["outcome"] == "remove"}
        self.campaign = root / ".shipwright/planning/iterate/campaigns/dfp-acme"
        self.campaign.mkdir(parents=True)
        raw = (self.t0 / "panel.json").read_bytes()
        (self.campaign / crr.PANEL_COPY).write_bytes(raw)
        recorded = {"approvals": {}, "findings": {}, "weight": {}}
        (self.campaign / "decisions.recorded.json").write_text(json.dumps(recorded), encoding="utf-8")
        (self.campaign / "decisions.resolved.json").write_text(json.dumps({"resolved": conversion_decisions.resolve(recorded),
                                                                           "panel_sha256": hashlib.sha256(raw).hexdigest()}), encoding="utf-8")
        self.units = [{"id": u, "status": "merged", "merged_commit": merged} for u in ("T0", "Tq", "Tz")]
        self.units += [{"id": f"Wt-{row}", "status": "pending", "depends_on": ["Tz"]} for row in sorted(self.rows.values())]
        self.save_state()

    def _panel(self) -> dict:
        rec, _ = panel.prepare(DEFINITION, view(self.root), self.t0 / "panel.json", tree_commit=self.seen, now=lambda: NOW)
        by = panel.dossiers(DEFINITION, view(self.root), rec)
        panel.external(rec, by, ledger=auth.Ledger(self.t0 / auth.LEDGER_FILE, 20), transport=Fake(),
                       authorized={"confirmed_by": "op", "call_budget": 20}, why="", now=lambda: NOW)
        replies = self.t0.parent / "replies"
        replies.mkdir(exist_ok=True)
        for c in rec["candidates"].values():
            (replies / f"{c['id']}.{c['dossier'][:16]}.json").write_text(json.dumps(verdict("remove")), encoding="utf-8")
        panel.internal(rec, replies, None, lambda: NOW)
        panel.finish(rec, DEFINITION, view(self.root), self.t0 / "panel.json", self.root / DEFINITION["findings_file"], now=lambda: NOW)
        for f in replies.iterdir():
            f.unlink()
        replies.rmdir()
        return json.loads((self.t0 / "panel.json").read_text(encoding="utf-8"))

    def _commit(self, message: str) -> str:
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.root, "rev-parse", "HEAD")

    def push(self) -> None:
        git(self.root, "push", "-q", "origin", "main")

    def save_state(self) -> None:
        (self.root / ".shipwright/loop_state.json").write_text(json.dumps({"units": self.units}), encoding="utf-8")

    def unit_row(self, uid: str) -> dict:
        return next(u for u in self.units if u["id"] == uid)

    def on_main(self, files: dict[str, str | None], message: str = "main moves") -> str:
        git(self.root, "switch", "-q", "main")
        for rel, text in files.items():
            write(self.root, rel, text)
        sha = self._commit(message)
        self.push()
        return sha

    def branch(self, test: str, files: dict[str, str | None] | None = None, *, outcome: str = "removed", cause: str | None = None,
               ac: list | None = None, note: str = "the review proposed it") -> str:
        """The unit's branch off main with its change, its row and its AC record committed; returns the unit id."""
        row = self.rows[test]
        git(self.root, "switch", "-q", "main")
        git(self.root, "switch", "-q", "-C", f"wt-{row}")
        for rel, text in (files or {}).items():
            write(self.root, rel, text)
        data = {"row": row, "test": test, "outcome": outcome, "note": note, **({"cause": cause} if cause else {})}
        write(self.root, f"{T0}/removed/{row}.json", json.dumps(data))
        items = [{"ac": "FR-09.01/AC01", "kind": "unchanged"}] if ac is None else ac
        write(self.root, f".shipwright/planning/iterate/{RUN}{row}/ac-record.jsonl", json.dumps({"seq": 1, "items": items}) + "\n")
        self._commit(f"remove {row}\n\nRun-ID: {RUN}{row}")
        return f"Wt-{row}"

    def wave(self, *args: str) -> subprocess.CompletedProcess:
        common = ["--definition", str(self.root / DEF_FILE), "--repo-root", str(self.root), "--campaign-dir", str(self.campaign),
                  "--campaign-slug", "dfp-acme", "--t0-dir", T0, "--state", str(self.root / ".shipwright/loop_state.json")]
        argv = [args[0], *common, *args[1:]]   # a later option wins: a test may override a common one
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, ENV), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)   # in process, so the diff-coverage gate sees the checker run
        return subprocess.CompletedProcess(argv, code, out.getvalue(), err.getvalue())

    def check(self, uid: str, *extra: str) -> tuple[int, dict]:
        done = self.wave("check", "--unit", uid, "--run-id", f"{RUN}{uid[3:]}", *extra)
        return done.returncode, json.loads(done.stdout) if done.stdout.startswith("{") else {"error": done.stderr}

    def merge(self, uid: str) -> str:
        git(self.root, "switch", "-q", "main")
        git(self.root, "merge", "-q", "--squash", f"wt-{uid[3:]}")
        sha = self._commit(f"remove test (#{len(uid)})")
        self.push()
        self.unit_row(uid).update(status="merged", merged_commit=sha)
        self.save_state()
        return sha


def without_a(text: str = TWO) -> str:
    return text.replace("def test_alone_a():\n    import lonely\n    assert lonely.lonely() == 2\n", "")


def without_b(text: str = TWO) -> str:
    return text.replace("\n\ndef test_alone_b():\n    import lonely\n    assert lonely.lonely() + 1 == 3\n", "")


__all__ = ["A", "B", "BASE", "Camp", "DEF_FILE", "KEEP", "ONE", "T", "T0", "TWO", "git", "without_a", "without_b", "write"]
