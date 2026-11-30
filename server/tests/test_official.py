"""Official-profile parsing and graduation scoring — fully offline.

There is deliberately no live cookie test here: credentials must never end up
in CI logs. A synthetic response in the documented shape exercises everything
that matters, and the grading rules are asserted field by field.
"""

from __future__ import annotations

import sys
from pathlib import Path

from zzzforge.dataset import Dataset
from zzzweb.official import decode_official_prop, evaluate, normalise_agent

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

ROOT = Path(__file__).resolve().parents[3] / "data" / "nanoka"


def _ds() -> Dataset:
    return Dataset(ROOT)


def _disc(slot: int, suit_id: int, prop_id: int, subs: list[tuple[int, str, int]]) -> dict:
    return {
        "equipment_type": slot,
        "id": 90000 + slot,
        "level": 15,
        "rarity": "S",
        "equip_suit": {"suit_id": suit_id},
        "main_properties": [{"property_id": prop_id, "property_name": "x", "base": "1000"}],
        "properties": [
            {"property_id": pid, "property_name": "x", "base": val, "add": rolls}
            for pid, val, rolls in subs
        ],
    }


def _entry() -> dict:
    # 安比 expects 山大王 4 + 震星迪斯科 2, mains 20103/31803/12202,
    # subs crit_ / atk_ / crit_dmg_.
    subs = [(20103, "0.024", 2), (12102, "0.03", 1), (21103, "0.048", 1)]
    return {
        "avatar": {
            "id": 1011, "level": 60, "promotes": 6, "rank": 2,
            "signature_weapon_id": 14109,
            "skills": [{"skill_type": i, "level": 12} for i in (0, 1, 2, 3, 5, 6)],
        },
        "weapon": {"id": 14109, "name": x, "level": 60, "star": 1}
        if (x := "霰落星殿") else {},
        "equip": [
            _disc(1, 33200, 11103, subs), _disc(2, 33200, 12103, subs),
            _disc(3, 33200, 13103, subs), _disc(4, 33200, 20103, subs),
            _disc(5, 31200, 31803, subs), _disc(6, 31200, 12202, subs),
        ],
    }


def test_official_property_accepts_both_encodings():
    # fixed point (Enka-style) and decimal both land on 4.8%
    assert decode_official_prop(21103, "480") == ("crit_dmg_", 0.048)
    assert decode_official_prop(21103, "0.048") == ("crit_dmg_", 0.048)
    assert decode_official_prop(11103, "2200") == ("hp", 2200.0)


def test_normalise_and_grade_a_maxed_build():
    agent = normalise_agent(_ds(), _entry())
    assert agent["name"] == "安比"
    assert agent["element"] == "electric"
    assert agent["specialty"] == "stun"
    assert agent["cinema"] == 2
    assert len(agent["discs"]) == 6
    assert agent["set_counts"] == {"KingOfTheSummit": 4, "ShockstarDisco": 2}

    grade = agent["graduation"]
    assert grade["parts"]["set"]["score"] == 25
    assert grade["parts"]["main"]["score"] == 25
    assert grade["parts"]["weapon"]["score"] == 10
    assert grade["parts"]["subs"]["score"] == 30  # 8/8 rolls all on recommended stats
    assert grade["score"] >= 95
    assert grade["grade"] == "S"
    # 影画 2 + 专武 = 2+0 under community notation when refine=1
    assert grade["investment"]["notation"] == "2+1"


def test_a_missing_signature_weapon_shows_the_gap():
    entry = _entry()
    entry["weapon"] = {"id": 13101, "name": "德玛拉电池Ⅱ型", "level": 60, "star": 1}
    grade = normalise_agent(_ds(), entry)["graduation"]
    assert grade["parts"]["weapon"]["score"] == 3
    assert grade["investment"]["notation"] == "2+0"
    assert any("专武" in g for g in grade["gaps"])


def test_wrong_set_is_penalised_with_a_readable_reason():
    entry = _entry()
    for disc in entry["equip"]:
        disc["equip_suit"]["suit_id"] = 31000  # Woodpecker instead of the recommended set
    grade = normalise_agent(_ds(), entry)["graduation"]
    assert grade["parts"]["set"]["score"] == 10
    assert any("4 件套" in g for g in grade["gaps"])


def test_evaluate_is_pure_and_does_not_mutate_the_agent():
    agent = normalise_agent(_ds(), _entry())
    before = agent["graduation"]["score"]
    evaluate(_ds(), agent)
    assert agent["graduation"]["score"] == before
