"""The fixed label registry of the intent confirmation dialogs (campaign intent-pyramid, U2a1; German labels U2b).

The only words that mean accept / reject / edit; any other answer is free text, which the recorder reads as an edit. The German
labels are the same registry in the operator's language: a dialog may use either set, never a word outside it.
"""

from __future__ import annotations

LABELS: dict[str, str] = {
    "Accept": "accept",
    "Take the new version": "accept",
    "Yes, intended": "accept",
    "Reject": "reject",
    "Keep the old one": "reject",
    "Don't know, stays an assumption": "reject",
    "Edit": "edit",
    "Is so, should be different": "edit",
    "Annehmen": "accept",
    "Neue Fassung übernehmen": "accept",
    "Ja, so gewollt": "accept",
    "Ablehnen": "reject",
    "Alte Fassung behalten": "reject",
    "Weiß nicht, bleibt eine Annahme": "reject",
    "Bearbeiten": "edit",
    "Ist so, sollte anders sein": "edit",
}

__all__ = ["LABELS"]
