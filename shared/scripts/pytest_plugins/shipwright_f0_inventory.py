"""Write F0's selected pytest item counts without parsing terminal output."""

import json
from collections import Counter
from pathlib import Path


def pytest_addoption(parser):
    parser.addoption("--f0-inventory", required=True)


def pytest_collection_finish(session):
    counts = Counter(item.path.relative_to(session.config.rootpath).as_posix()
                     for item in session.items)
    target = Path(session.config.getoption("--f0-inventory"))
    with target.open("x", encoding="utf-8") as stream:
        json.dump(counts, stream)
