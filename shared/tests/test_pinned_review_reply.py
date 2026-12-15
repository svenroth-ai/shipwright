"""Pinned native evidence must identify one final verdict without ambiguity."""

import json

import pytest

from _review_cli_harness import RUN_ID
from lib.review_record import record_dir
from test_review_round_history import _git, _record
from test_review_round_history import project as project  # noqa: F401


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
@pytest.mark.parametrize("trailing", ["none", "truncated fence", "second fence", "raw reject"])
def test_record_does_not_select_a_quoted_pass_from_multiple_answers(project, trailing):
    pin = _git(project, "rev-parse", "HEAD")
    reply = record_dir(project, RUN_ID) / "code_review_reply.json"
    reply.parent.mkdir(parents=True, exist_ok=True)
    payload = {"reviewed_commit": pin, "review": []}
    tail = {"none": "", "truncated fence": '\n```json\n{"verdict":"reject"', "second fence": "\n```json\n{}\n```",
            "raw reject": "\n" + json.dumps({**payload, "verdict": "reject"})}[trailing]
    reply.write_text(f"```JSON\n{json.dumps(payload)}\n```{tail}", encoding="utf-8")
    rc, out = _record(project, "code", pin, verdict="pass", extra=(
        "--from", "code-reviewer", "--payload-file", str(reply),
    ))
    if tail:
        assert rc != 0 and "one complete JSON answer" in out
    else:
        assert rc == 0, out
