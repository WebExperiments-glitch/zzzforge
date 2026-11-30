"""The conformance fixtures are a published contract — they must not go stale.

If the engine changes and `tests/fixtures/golden_cases.json` is not regenerated,
an external port would still be validating against old numbers. This test fails
in that case and tells you to rerun the generator.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from zzzforge.dataset import Dataset, DatasetError, resolve_data_dir

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "golden_cases.json"
GENERATOR = ROOT / "tools" / "gen_golden.py"


def _load_generator():
    spec = importlib.util.spec_from_file_location("gen_golden", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def dataset() -> Dataset:
    try:
        return Dataset(resolve_data_dir())
    except DatasetError as exc:  # pragma: no cover - environment dependent
        pytest.skip(str(exc))


def test_fixture_file_is_present_and_shaped():
    doc = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert doc["_schema"]["version"] == 1
    assert len(doc["cases"]) >= 20
    ids = [c["id"] for c in doc["cases"]]
    assert len(ids) == len(set(ids)), "case ids must be unique"


def test_engine_reproduces_published_fixtures(dataset):
    doc = json.loads(FIXTURE.read_text(encoding="utf-8"))
    generator = _load_generator()
    actual = {
        spec["id"]: generator._build(dataset, spec)
        for spec in generator.CASES
    }

    for expected_case in doc["cases"]:
        case_id = expected_case["id"]
        assert case_id in actual, (
            f"{case_id} exists in the fixture but not in tools/gen_golden.py; "
            "delete it from the fixture or restore the case"
        )
        got = actual[case_id]["expect"]
        want = expected_case["expect"]

        for field, want_value in want["panel"].items():
            assert got["panel"][field] == pytest.approx(want_value, rel=1e-9), (
                f"{case_id}.panel.{field}"
            )

        if "damage" in want:
            assert got["damage"] == pytest.approx(want["damage"], rel=1e-9), case_id
            assert [z["name"] for z in got["zones"]] == [z["name"] for z in want["zones"]]
            for got_zone, want_zone in zip(got["zones"], want["zones"]):
                assert got_zone["value"] == pytest.approx(want_zone["value"], rel=1e-9), (
                    f"{case_id}.{want_zone['name']}"
                )
