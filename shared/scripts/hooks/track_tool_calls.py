#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Retired no-op. The tool-call counter and the build pause it fed were removed
(harness audit 2026-12-08, F5); no ``hooks.json`` registers this file any more.

It stays only because the cache sync deletes removed files, and a session (or an
older installed plugin version) that already loaded the old build ``hooks.json``
would otherwise report a hook error after every tool call. Delete it once no
installed build plugin registers it (two releases after this change).
"""

import sys

if __name__ == "__main__":
    sys.stdin.read()  # drain the payload, or a large one breaks the writer's pipe
    sys.exit(0)
