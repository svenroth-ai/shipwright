"""The words of the gate-1 document and its plain-language check (campaign dfp-generator, unit G7).

The operator who answers gate 1 may not know the programme's vocabulary. Two lists keep the document readable:

* ``GLOSSARY``: terms the document may use, each with one plain sentence. The document ends with the entries of the terms it actually
  used ("Words used in this document"), so a term is never left unexplained.
* ``FORBIDDEN``: internal shorthand that must not appear in the body at all (the document says it in words).

``plain_language_problems`` reads a rendered document and names every body use of a forbidden term and every glossary term that is used in the
body but missing from its glossary section. A test runs it on a fixture document.
"""

from __future__ import annotations

import re

__all__ = ["BEHAVIOUR_WORDS", "GLOSSARY", "FORBIDDEN", "GLOSSARY_HEADING", "glossary_section", "plain_language_problems", "terms_used"]

GLOSSARY_HEADING = "## Words used in this document"

#: key -> (regex of the body spellings, plain explanation)
GLOSSARY: dict[str, tuple[str, str]] = {
    "requirement id": (r"\bFR-\d+\.\d+(?:[/.]AC\d+)?\b", "a requirement number, such as FR-01.11, optionally with a criterion number after a slash"),
    "acceptance criterion": (r"\b(?:acceptance criteri(?:on|a)|ACs?)\b", "one sentence that says when a requirement counts as met (short: criterion)"),
    "gate": (r"\bgates?\b", "an automatic check that can stop a change from being finished or merged"),
    "verifier": (r"\bverifiers?\b", "a gate that runs when a change is finished and checks its records"),
    "hook": (r"\bhooks?\b", "a small program that Claude Code runs by itself at a fixed moment, for example before a command"),
    "promise": (r"\bpromises?\b", "something the plugin is expected to do, written as a criterion that a test can check"),
    "promise test": (r"\bpromise tests?\b", "a test that proves one promise by driving the plugin the way a user would"),
    "weight without a promise": (r"\bweight without a promise\b", "a gate or hook that does not name any requirement, rule or protected path it serves, so nobody can say what it protects"),
    "pin": (r"\bpins?\b", "a test that reads the plugin's instruction text and fails when that text changes"),
    "replay": (r"\breplay\b", "running the plugin again against a recorded stand-in for the model, to see that it still does the same"),
    "canary": (r"\bcanary\b", "one real trial run of the converted plugin in a private throwaway repository, to see that it works outside the tests"),
    "fix wave": (r"\bfix wave\b", "the follow-up units that carry out the findings and removals you mark \"take along\", after the one-to-one conversion has passed"),
    "model runs": (r"\bmodel runs?\b", "runs where the real AI model is used instead of a stand-in; they cost money and time and are never part of the automatic checks"),
    "truth table": (r"\btruth table\b", "the list of what the plugin does for each question under each combination of settings"),
    "orphan": (r"\borphans?\b", "a test whose code no longer exists"),
    "capability": (r"\bcapabilit(?:y|ies)\b", "one of the things the product promises to do, as written in its product intent"),
    "panel": (r"\bpanel\b", "three independent reviewers (one inside the system, GPT and GLM) that each judge whether one test may be removed; all three must agree, and anything else leaves the test in place for now"),
    "key scenario": (r"\bkey scenarios?\b", "one of the named user stories of the product intent that a change must not break"),
}

#: shorthand that stays out of the body. The document says the same in words.
FORBIDDEN: dict[str, str] = {
    "unit name": r"\b(?:T0|Tp|Tz|Tw|Ts)\b", "test level": r"\bL[123]\b", "rule id": r"\bP\d+[a-z]?\b", "STRICT-STOP": r"STRICT-STOP",
    "ADR": r"\bADR\b", "oracle": r"\boracle\b", "JUnit": r"JUnit", "pytest": r"\bpytest\b", "trace": r"\btraces?\b", "delta": r"\bdeltas?\b",
}

BEHAVIOUR_WORDS = {
    "asks": "asks you", "auto-accepts": "accepts its own default", "skips": "skips the question", "merges": "merges by itself",
    "stays-open": "stays open and waits", "no-question": "has no question here", "not-applicable": "does not apply",
    "contradicted": "does something other than what its own text says (see the findings)",
}


def terms_used(body: str) -> list[str]:
    """The glossary keys whose words occur in ``body``, in glossary order."""
    return [k for k, (rx, _) in GLOSSARY.items() if re.search(rx, body, re.I)]


def glossary_section(body: str) -> str:
    """The closing section: one line per glossary term the body uses."""
    return "\n".join([GLOSSARY_HEADING, "", *(f"- **{k}**: {GLOSSARY[k][1]}." for k in terms_used(body))]) + "\n"


def plain_language_problems(document: str) -> list[str]:
    """Forbidden shorthand in the body, and used terms the glossary section does not explain (empty = readable)."""
    body, _, gloss = document.partition(GLOSSARY_HEADING)
    if not gloss:
        return [f"the document has no '{GLOSSARY_HEADING[3:]}' section"]
    problems = [f"shorthand '{m.group(0)}' ({name}) in the body" for name, rx in FORBIDDEN.items() for m in re.finditer(rx, body)]
    explained = set(re.findall(r"^- \*\*(.+?)\*\*:", gloss, re.M))
    problems += [f"term '{k}' is used in the body but not explained" for k in terms_used(body) if k not in explained]
    return problems
