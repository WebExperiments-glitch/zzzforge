"""Dataset-dependent tests skip cleanly when no dataset is present.

The repository deliberately ships no game data (see the root README). Locally
``data/nanoka`` is fetched once; CI has no such directory. Tests that build a
``Dataset`` or an app therefore need to be skipped instead of erroring at
collection time — but the pure unit tests (login protocol, QR state machine)
must still run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# server/tests/ -> server/ -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET = REPO_ROOT / "data" / "nanoka"


def pytest_collection_modifyitems(items):
    if (DATASET / "character.json").is_file():
        return
    skip = pytest.mark.skip(reason="no local dataset; run tools/fetch_dataset.py")
    for item in items:
        # These two modules are pure logic and need no dataset.
        if item.nodeid.endswith("test_login.py::" + item.name) or "test_login.py" in item.nodeid:
            continue
        item.add_marker(skip)
