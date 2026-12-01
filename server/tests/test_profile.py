"""UID profile parsing — deterministic, no network.

The two encoding quirks below are the whole reason this module needs tests:
getting either one wrong yields numbers that look reasonable but are off by up
to 4x, and nothing downstream raises.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from zzzforge.dataset import Dataset
from zzzweb.profile import decode_property, load_disc_store, normalise, normalise_disc


def _ds() -> Dataset:
    return Dataset(Path(__file__).resolve().parents[3] / "data" / "nanoka")


def test_main_stat_is_value_at_zero_not_at_current_level():
    """The game sends 550 for a +0 HP main; +15 is exactly 4x that."""
    stat, at_zero = decode_property(11103, 550)
    assert stat == "hp"
    assert at_zero == 550

    entry = {
        "Slot": 1,
        "Equipment": {
            "Id": 33041,
            "Level": 15,
            "MainPropertyList": [{"PropertyId": 11103, "PropertyValue": 550, "PropertyLevel": 1}],
            "RandomPropertyList": [],
        },
    }
    store = load_disc_store(_ds().root)
    disc = normalise_disc(_ds(), store, entry)
    assert disc is not None
    assert disc["main"]["stat"] == "hp"
    # 550 * (1 + 3*15/15) = 2200, matching frzyc's MAIN_MAX and Enka's +30000%
    assert disc["main"]["value"] == pytest.approx(2200.0)


def test_sub_stat_is_per_roll_times_roll_count():
    """480 crit DMG means 4.8% per roll, regardless of how many rolls landed."""
    stat, value = decode_property(21103, 480)
    assert stat == "crit_dmg_"
    assert value == pytest.approx(0.048)

    entry = {
        "Slot": 2,
        "Equipment": {
            "Id": 31342,
            "Level": 15,
            "MainPropertyList": [{"PropertyId": 12103, "PropertyValue": 79}],
            "RandomPropertyList": [
                {"PropertyId": 21103, "PropertyValue": 480, "PropertyLevel": 4},
                {"PropertyId": 20103, "PropertyValue": 240, "PropertyLevel": 3},
                {"PropertyId": 31203, "PropertyValue": 9, "PropertyLevel": 1},
            ],
        },
    }
    disc = normalise_disc(_ds(), load_disc_store(_ds().root), entry)
    assert disc is not None
    by_stat = {s["stat"]: s for s in disc["subs"]}
    assert by_stat["crit_dmg_"]["value"] == pytest.approx(0.192)
    assert by_stat["crit_"]["value"] == pytest.approx(0.072)
    assert by_stat["anomProf"]["value"] == pytest.approx(9.0)


def test_piece_id_resolves_to_set_and_rarity():
    store = load_disc_store(_ds().root)
    assert store[33041]["SuitId"] == 32000 or store[33041]["SuitId"] == 33000
    disc = normalise_disc(_ds(), store, {
        "Slot": 1,
        "Equipment": {"Id": 33041, "Level": 15, "MainPropertyList": [], "RandomPropertyList": []},
    })
    assert disc is not None
    assert disc["rarity"] == "S"
    assert disc["set_id"].isdigit() and len(disc["set_id"]) == 5


def test_normalise_resolves_names_from_our_own_dataset():
    payload = {
        "uid": "1300000000",
        "region": "prod_gf_cn",
        "PlayerInfo": {
            "SocialDetail": {"ProfileDetail": {"Nickname": "Tester", "Level": 60, "AvatarId": 1011}},
            "ShowcaseDetail": {"AvatarList": [{
                "Id": 1011, "Level": 60, "TalentLevel": 0, "CoreSkillEnhancement": 6,
                "Weapon": {"Id": 14109, "Level": 60, "UpgradeLevel": 1},
                "SkillLevelList": [{"Index": 0, "Level": 12}],
                "EquippedList": [],
            }]},
        },
    }
    out = normalise(_ds(), payload, load_disc_store(_ds().root))
    assert out["nickname"] == "Tester"
    assert len(out["agents"]) == 1
    agent = out["agents"][0]
    assert agent["name"] == "安比"
    assert agent["element"] == "electric"
    assert agent["specialty"] == "stun"
    assert agent["weapon"]["name"] == "霰落星殿"
    assert agent["panel"] is not None
    assert agent["panel"]["atk"] == pytest.approx(659 + 743)  # core + W-engine, floored

    # The public lookup grades only the build dimensions: Enka exposes no
    # mindscape or signature-weapon id, and scoring those as zero would read as
    # "you have nothing" rather than "we cannot see it".
    build = agent["build"]
    assert build is not None
    assert build["max"] == 80
    assert set(build["parts"]) == {"set", "main", "subs"}
    assert 0 <= build["score"] <= 80
