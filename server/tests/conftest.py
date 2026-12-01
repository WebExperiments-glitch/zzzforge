"""Dataset-dependent tests skip cleanly when no dataset is present.

The repository deliberately ships no game data (see the root README). Locally
``data/nanoka`` is fetched once; CI has no such directory. Tests that build a
``Dataset`` or an app therefore need to be skipped instead of erroring at
collection time — but the pure unit tests (login protocol, QR state machine)
must still run.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Account routes are opt-in (they proxy 米游社 credentials). The tests are here to
# exercise them, so turn them on for the test session.
os.environ.setdefault("ZZZFORGE_ALLOW_ACCOUNT", "1")

# server/tests/ -> server/ -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]


def _dataset_path() -> Path:
    env = os.environ.get("ZZZFORGE_DATA")
    if env:
        return Path(env)
    # After the monorepo merge the repository is nested one level deeper than
    # before; the working dataset lives beside it, not inside it.
    for base in (REPO_ROOT, REPO_ROOT.parent):
        candidate = base / "data" / "nanoka"
        if (candidate / "character.json").is_file():
            return candidate
    return REPO_ROOT / "data" / "nanoka"


DATASET = _dataset_path()


def pytest_collection_modifyitems(items):
    if (DATASET / "character.json").is_file():
        return
    skip = pytest.mark.skip(reason="no local dataset; run tools/fetch_dataset.py")
    for item in items:
        # These two modules are pure logic and need no dataset.
        if item.nodeid.endswith("test_login.py::" + item.name) or "test_login.py" in item.nodeid:
            continue
        item.add_marker(skip)
