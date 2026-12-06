"""SCN-01 harness, canned part: what a model or a person would write (the test, the implementation, the self-review answers)."""

TEST_SOURCE = '''import pytest

from src.theme import toggle


@pytest.mark.covers("{fr}/{ac}")
def test_toggle_switches_between_light_and_dark():
    assert toggle("light") == "dark"
    assert toggle("dark") == "light"
'''
IMPL_SOURCE = "def toggle(mode):\n    return \"dark\" if mode == \"light\" else \"light\"\n"
SELF_REVIEW_PAYLOAD = {"items": [{"name": n, "verdict": "pass", "note": "checked on the canned diff"} for n in (
    "scope", "tests", "naming", "errors", "security", "docs", "leftovers", "spec")]}
