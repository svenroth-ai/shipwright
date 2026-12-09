"""The closing checklist of a generated plugin conversion (generator retire-and-learnings iterate; learnings 5 and 9 of campaign dfp-grade).

No unit of the campaign writes ``golden.lock.json`` or brings the documents back in line with what the fix wave changed. That is the campaign's
**closing iterate**, a single operator-gated change after the final report. This module holds the list, so the final report always carries it and the
conversion docs name the same items (a test pins both). ``section`` is pure; the golden-lock fact is read by the caller. Words are plain.
"""

from __future__ import annotations

__all__ = ["ITEMS", "section"]

#: (item, how). The first item is the golden lock; it is the one the report checks against the tree.
ITEMS = (
    ("The golden lock is written", "the operator runs `uv run shared/testkit/golden_lock.py --plugin <plugin>` in the closing iterate; no campaign unit writes it, and it is operator-gated"),
    ("Notes and pins that went stale in the fix wave are corrected", "the definition and inventory notes, and every `pinned_prose` pin whose text a fix changed"),
    ("The promise lock covers the criteria the fix wave added", "run the promise-lock check; each new criterion has a locked promise test or a named reason"),
    ("Leftover comments in the golden folder are corrected", "comments that describe the state before the fix wave (the golden files themselves stay frozen)"),
    ("The findings file's proposed promise list is current", "the `Proposed promise list` section of the findings file reflects the final criteria"),
    ("Guide and README sentences are current", "every sentence that named a behaviour a fix or a retirement changed"),
    ("The after-wave and Tz measurements share a host", "check `host` of `after_wave` and `tz` in `savings.json` (`conversion_wave.py host` prints this machine's)"),
    ("The plugin cache is synchronised", "`bash scripts/update-marketplace.sh`, then `uv run scripts/check_plugin_cache_sync.py --strict`"),
    ("The canary has run", "one real trial in a private throwaway repository with a private remote, deleted afterwards"),
)


def section(plugin: str, golden_lock_written: bool | None) -> list[str]:
    """The report lines. ``golden_lock_written`` is ``None`` when the tree could not be asked (said, never read as written)."""
    state = {True: "found", False: "NOT found", None: "could not be checked"}[golden_lock_written]
    out = ["", "## Still to do after this report (the closing iterate; none of it blocks the report)", "",
           "No unit of the campaign does these. One operator-gated change at the end does:", ""]
    out += [f"- {item}: {how.replace('<plugin>', plugin)}." for item, how in ITEMS]
    return out + ["", f"The golden lock file (`golden.lock.json`) was {state} in the plugin's golden folder at this commit."]
