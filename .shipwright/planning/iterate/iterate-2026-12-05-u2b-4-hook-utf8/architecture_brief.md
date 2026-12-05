# Architecture Brief: the confirmation hook reads its payload as UTF-8

## The problem
On Windows the confirmation hook decodes the hook payload with the console code page (cp1252) although Claude Code sends UTF-8, so German question text arrives garbled and every confirmation record of a German dialog is marked unverified.

## What would newly, permanently exist
Nothing. This changes machinery that already exists: how `intent_confirmation_hook.py` turns its stdin bytes into a payload (a strict UTF-8 decode of the byte stream, with a stderr note and no record on invalid bytes).
