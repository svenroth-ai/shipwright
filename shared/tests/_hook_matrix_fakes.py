"""Fake plugins trees for the hook-matrix rule tests (R1e-1): each fake hook does one thing to the project
it runs in, so every violation rule is shown to fire, and every allowed side effect to pass."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PY = Path(sys.executable).as_posix()
#: True when the hook runs in the migrated fixture (the root run config is the stub).
IS_MIGRATED = "open('shipwright_run_config.json','rb').read().startswith(b'SHIPWRIGHT-POINTER')"

BODIES = {
    "clean": "print('')",
    "always_exit2": "raise SystemExit(2)",
    "migrated_exit2": f"raise SystemExit(2 if {IS_MIGRATED} else 0)",
    "migrated_deny": ("import json\nif " + IS_MIGRATED + ": print(json.dumps({'hookSpecificOutput': "
                      "{'hookEventName': 'PreToolUse', 'permissionDecision': 'deny'}}))"),
    "migrated_block": "import json\nif " + IS_MIGRATED + ": print(json.dumps({'decision': 'block'}))",
    "rewrite_stub": "open('shipwright_run_config.json','w').write('{}')",
    "delete_stub": "import os\nos.remove('shipwright_run_config.json')",
    "root_copy": "open('shipwright_sync_config.json','w').write('{}')",
    "root_lock": "open('shipwright_run_config.json.lock','w').write('')",
    "tmp_residue": "open('shipwright_sync_config.json.tmp','w').write('{}')",
    "corrupt_new": "open('.shipwright/config/shipwright_test_config.json','w').write('{nope')",
    "stub_at_new": ("data = open('shipwright_run_config.json','rb').read()\n"
                    "open('.shipwright/config/shipwright_test_config.json','wb').write(data)"),
    "delete_new": "import os\nos.remove('.shipwright/config/shipwright_iterate_config.json')",
    "layout_code": "import sys\nsys.stderr.write(\"Shipwright file 'run_config' (both_copies): ...\\n\")",
    "layout_file": "open('.shipwright/agent_docs/note.md','w').write('LayoutError: boom')",
    "traceback": "raise RuntimeError('boom')",
    "sleep": "import time\ntime.sleep(60)",
    "unknown_root": "open('shipwright_surprise.json','w').write('{}')",
    "corrupt_yaml": "open('.shipwright/config/shipwright_accepted_risks.yaml','w').write('a: [unclosed')",
    "migrated_pretty_deny": ("import json\nif " + IS_MIGRATED + ": print(json.dumps({'hookSpecificOutput': "
                             "{'hookEventName': 'PreToolUse', 'permissionDecision': 'deny'}}, indent=2))"),
    "switch_mechanism": ("import json\nif " + IS_MIGRATED + ": print(json.dumps({'decision': 'block'}))\n"
                         "else: raise SystemExit(2)"),
    "legacy_hangs": "import time\nif " + IS_MIGRATED + ": raise SystemExit(2)\ntime.sleep(60)",
    "migrated_continue_false": ("import json\nif " + IS_MIGRATED + ": print(json.dumps({'continue': False, "
                                "'stopReason': 'x'}))"),
    "migrated_crash": "import json\njson.load(open('shipwright_run_config.json'))",
    "migrated_exit1": f"raise SystemExit(1 if {IS_MIGRATED} else 0)",
    "crash_differs": ("import json\nif not " + IS_MIGRATED + ": raise SystemExit(1)\n"
                      "json.load(open('shipwright_run_config.json'))"),
    "git_commit": ("import subprocess\nopen('src/app.py','a').write('y = 1\\n')\n"
                   "subprocess.run(['git', '-c', 'user.name=m', '-c', 'user.email=m@x.invalid', 'commit', '-qam', 'x', '--no-gpg-sign'], check=True)"),
}


def make_plugins(root: Path, bodies: dict[str, str], *, event: str = "PreToolUse",
                 matcher: str | None = "Bash") -> Path:
    """One fake plugin per *bodies* entry (``plugins/fake-<name>/hooks/hooks.json`` + ``h.py``)."""
    plugins = root / "plugins"
    for name, body in bodies.items():
        pdir = plugins / f"fake-{name}"
        (pdir / "hooks").mkdir(parents=True)
        (pdir / "h.py").write_text(body + "\n", encoding="utf-8")
        group = {"hooks": [{"type": "command", "command": f'"{PY}" "${{CLAUDE_PLUGIN_ROOT}}/h.py"'}]}
        if matcher:
            group["matcher"] = matcher
        (pdir / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {event: [group]}}), encoding="utf-8")
    return plugins
