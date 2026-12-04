"""Unit tests that need no dataset."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from zzzforge.damage import (
    calc_damage, crit_zone, defence_zone, laceration_multiplier, level_factor,
)
from zzzforge.discs import DiscContext, evaluate_set
from zzzforge.panel import Panel

RULES_PATH = Path(__file__).resolve().parents[1] / "src" / "zzzforge" / "data" / "disc-sets.json"


@pytest.fixture(scope="module")
def rules() -> dict[str, dict]:
    doc = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    return {s["key"]: s for s in doc["sets"]}


# -- defence -----------------------------------------------------------

def test_level_factor_table():
    assert level_factor(1) == 50
    assert level_factor(60) == 794
    assert level_factor(0) == 50, "level is clamped into the table"


def test_defence_zone_reference_value():
    zone, eff, factor = defence_zone(60, 952.8)
    assert factor == 794
    assert eff == pytest.approx(952.8)
    assert zone == pytest.approx(794 / (952.8 + 794))
    assert zone == pytest.approx(0.454545, abs=1e-6)


def test_defence_penetration_ordering():
    """Resistance shred and PEN ratio multiply; flat PEN subtracts last, clamped at 0."""
    _, eff, _ = defence_zone(60, 1000, def_ign=0.2, pen_rate=0.1, pen=50)
    assert eff == pytest.approx(1000 * 0.8 * 0.9 - 50)
    _, floored, _ = defence_zone(60, 100, pen=10_000)
    assert floored == 0.0


# -- crit --------------------------------------------------------------

def test_crit_mode_average():
    value, _ = crit_zone(0.5, 1.0, "avg")
    assert value == pytest.approx(1.5)


def test_crit_rate_is_capped_for_regular_damage():
    value, _ = crit_zone(1.5, 1.0, "avg")
    assert value == pytest.approx(2.0), "crit above 100% cannot pay twice for regular hits"


def test_laceration_has_no_crit_cap():
    lac = 0.5
    assert laceration_multiplier(1.0, lac) == pytest.approx(1.5)
    # 150% crit rate: the 50% overflow feeds the second factor as well
    assert laceration_multiplier(1.5, lac) == pytest.approx(1.5 * 1.25)
    assert laceration_multiplier(2.0, lac) == pytest.approx(1.5 * 1.5)


# -- set rules ---------------------------------------------------------

EXPECTED_SET2 = {
    "WoodpeckerElectro": {"crit_": 0.08},
    "PufferElectro": {"pen_": 0.08},
    "ShockstarDisco": {"impact": 0.06},
    "FreedomBlues": {"anomProf": 30},
    "HormonePunk": {"atk_": 0.1},
    "SoulRock": {"def_": 0.16},
    "SwingJazz": {"enerRegen": 0.2},
    "ChaosJazz": {"anomProf": 30},
    "ProtoPunk": {"shield_": 0.15},
    "InfernoMetal": {"fire_dmg_": 0.1},
    "ChaoticMetal": {"ether_dmg_": 0.1},
    "ThunderMetal": {"electric_dmg_": 0.1},
    "PolarMetal": {"ice_dmg_": 0.1},
    "FangedMetal": {"physical_dmg_": 0.1},
    "BranchBladeSong": {"crit_dmg_": 0.16},
    "AstralVoice": {"atk_": 0.1},
    # the only set whose 2-piece splits into two skill-type buckets
    "ShadowHarmony": {"followup_dmg_": 0.15, "dash_dmg_": 0.15},
    "PhaethonsMelody": {"anomMas": 0.08},
    "YunkuiTales": {"hp_": 0.1},
    "KingOfTheSummit": {"dazeInc_": 0.06},
    "DawnsBloom": {"basic_dmg_": 0.15},
    "MoonlightLullaby": {"enerRegen": 0.2},
    "WhiteWaterBallad": {"physical_dmg_": 0.1},
    "ShiningAria": {"ether_dmg_": 0.1},
    "BunnyInWonderland": {"hp_": 0.1},
    "NotesFromTheChained": {"ice_dmg_": 0.1},
    "WutheringSalon": {"wind_dmg_": 0.1},
    "TheSkyAblaze": {"ether_dmg_": 0.1},
    "FeatheredFate": {"anomProf": 30},
    "ThornedRose": {"def_": 0.16},
    # added with the 3.4 dataset
    "MonumentOfTheStar": {"def_": 0.16},
    "BloodwingNocturne": {"enerRegen": 0.2},
}


def test_set2_table_is_complete_and_unchanged(rules):
    assert len(rules) == 32
    assert set(rules) == set(EXPECTED_SET2)
    for key, expected in EXPECTED_SET2.items():
        actual = {e["stat"]: e["value"] for e in rules[key]["set2"]["effects"]}
        assert actual == pytest.approx(expected), key


def test_four_pieces_also_grants_two_piece(rules):
    panel = Panel()
    evaluate_set(panel, "WoodpeckerElectro", 4, rules, DiscContext(flags={"skillCrit": True}))
    assert panel.crit == pytest.approx(0.05 + 0.08)
    assert panel.atk_pct == pytest.approx(0.09)


def test_condition_gates_the_four_piece(rules):
    panel = Panel()
    evaluate_set(panel, "WoodpeckerElectro", 4, rules, DiscContext(flags={}))
    assert panel.crit == pytest.approx(0.05 + 0.08), "2-piece still applies"
    assert panel.atk_pct == 0.0, "4-piece requires a crit-triggering skill"


def test_specialty_gate(rules):
    """KingOfTheSummit only pays out for stun agents."""
    allowed = Panel()
    evaluate_set(allowed, "KingOfTheSummit", 4, rules,
                 DiscContext(specialty="stun", flags={"skillUse": True}))
    assert allowed.crit_dmg == pytest.approx(0.5 + 0.15)

    blocked = Panel()
    evaluate_set(blocked, "KingOfTheSummit", 4, rules,
                 DiscContext(specialty="attack", flags={"skillUse": True}))
    assert blocked.crit_dmg == pytest.approx(0.5)


def test_panel_threshold_set_reaches_fixed_point(rules):
    """BranchBladeSong pays +30% crit DMG only at 115+ anomaly mastery."""
    below = Panel(anom_mas_base=100.0)
    evaluate_set(below, "BranchBladeSong", 4, rules, DiscContext())
    assert below.crit_dmg == pytest.approx(0.5 + 0.16), "threshold not met"

    above = Panel(anom_mas_base=120.0)
    evaluate_set(above, "BranchBladeSong", 4, rules, DiscContext())
    assert above.crit_dmg == pytest.approx(0.5 + 0.16 + 0.30)


def test_stacking_multiplier(rules):
    one = Panel()
    evaluate_set(one, "BunnyInWonderland", 4, rules,
                 DiscContext(specialty="defense", flags={"skillUse": True}, stacks=1))
    three = Panel()
    evaluate_set(three, "BunnyInWonderland", 4, rules,
                 DiscContext(specialty="defense", flags={"skillUse": True}, stacks=3))
    assert one.dmg_bonus == pytest.approx(0.06)
    assert three.dmg_bonus == pytest.approx(0.18)


# -- damage assembly ---------------------------------------------------

def test_zones_multiply_to_total():
    panel = Panel(char_base_atk=1000.0, crit=0.5, crit_dmg=1.0, dmg_bonus=0.5)
    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.5, "stunned": True}
    total, zones = calc_damage(panel, 1000, enemy)
    expected = 10000.0 * 1.5 * 1.5 * (794 / (952.8 + 794)) * 1.0 * 1.5
    assert total == pytest.approx(expected)
    for zone in zones[1:]:
        assert zone.value > 0


# -- W-engine passives -------------------------------------------------

def test_wengine_passive_applies_only_the_unconditional_part():
    from zzzforge.panel import Panel, apply_wengine_talents, load_wengine_talents

    talents = load_wengine_talents()
    assert "14109" in talents, "霰落星殿 must be transcribed"

    panel = Panel()          # Panel starts at the 50% base crit DMG
    touched = apply_wengine_talents(panel, "14109", 1)   # 暴击伤害提升50%
    assert touched == ["crit_dmg"]
    assert panel.crit_dmg == pytest.approx(0.5 + 0.5)

    # Refinement scales it: R5 is 80%
    r5 = Panel()
    apply_wengine_talents(r5, "14109", 5)
    assert r5.crit_dmg == pytest.approx(0.5 + 0.8)


def test_wengine_without_transcription_changes_nothing():
    from zzzforge.panel import Panel, apply_wengine_talents

    panel = Panel()
    before = panel.crit_dmg
    assert apply_wengine_talents(panel, "99999", 1) == []
    assert panel.crit_dmg == before


def test_points_and_flat_stats_do_not_land_in_percent_buckets():
    """冲击力点数 and 充能/秒 must not be treated as percentages."""
    from zzzforge.panel import Panel, apply_wengine_talents

    impact = Panel()
    apply_wengine_talents(impact, "14157", 1)     # 冲击力提升30点
    assert impact.impact_flat == pytest.approx(30)
    assert impact.impact_pct == 0.0

    regen = Panel()
    apply_wengine_talents(regen, "14145", 1)      # 能量自动回复提升0.4点/秒
    assert regen.ener_regen_base == pytest.approx(0.4)
    assert regen.ener_regen_pct == 0.0


def test_every_transcribed_entry_has_five_refinement_values():
    from zzzforge.panel import load_wengine_talents

    for weapon_id, entry in load_wengine_talents().items():
        effects = list(entry.get("effects") or [])
        for block in entry.get("conditional") or []:
            effects.extend(block.get("effects") or [])
        assert effects, weapon_id
        for effect in effects:
            assert len(effect["values"]) == 5, f"{weapon_id} {effect['stat']}"
            assert effect["unit"] in ("pct", "points", "flat"), weapon_id


# -- damage scaling ----------------------------------------------------

def test_armorer_scales_off_defence():
    from zzzforge.damage import calc_damage, scaling_for_specialty
    from zzzforge.panel import Panel

    assert scaling_for_specialty("armorer") == "def"
    assert scaling_for_specialty("attack") == "atk"
    assert scaling_for_specialty(None) == "atk"

    panel = Panel(char_base_atk=1000.0, def_base=400.0, crit=0.0, crit_dmg=0.0)
    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}

    on_atk, _ = calc_damage(panel, 100, enemy, "avg", 0.0, None, "atk")
    on_def, zones = calc_damage(panel, 100, enemy, "avg", 0.0, None, "def")
    assert on_atk == pytest.approx(on_def * 1000 / 400)
    assert "DEF" in zones[0].detail


def test_unknown_scaling_is_rejected():
    from zzzforge.damage import calc_damage
    from zzzforge.panel import Panel

    with pytest.raises(ValueError):
        calc_damage(Panel(), 100, {"level": 60, "defence": 1000, "res": 0, "stun": 1, "stunned": False},
                    scaling="hp")


# -- sharp (锐化) damage -----------------------------------------------

def test_sharp_damage_uses_its_own_crit_stat():
    from zzzforge.damage import calc_damage
    from zzzforge.panel import Panel

    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    panel = Panel(def_base=400.0, crit=0.5, crit_dmg=0.5, sharp_crit_dmg=1.5)

    standard, _ = calc_damage(panel, 100, enemy, "avg", 0.0, None, "def", "standard")
    sharp, zones = calc_damage(panel, 100, enemy, "avg", 0.0, None, "def", "sharp")

    # standard: 1 + 0.5*0.5 = 1.25 ; sharp: 1 + 0.5*1.5 = 1.75
    assert standard == pytest.approx(sharp * 1.25 / 1.75)
    assert "锐暴" in zones[2].detail


def test_sharp_crit_above_100_percent_rolls_twice():
    from zzzforge.damage import calc_damage
    from zzzforge.panel import Panel

    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    panel = Panel(def_base=400.0, crit=1.5, sharp_crit_dmg=1.5)
    _, zones = calc_damage(panel, 100, enemy, "avg", 0.0, None, "def", "sharp")
    # (1 + 1*1.5) * (1 + 0.5*1.5) = 2.5 * 1.75
    assert zones[2].value == pytest.approx(2.5 * 1.75)


def test_sharp_forced_crit_and_double_crit():
    from zzzforge.damage import calc_damage
    from zzzforge.panel import Panel

    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    panel = Panel(def_base=400.0, crit=0.0, sharp_crit_dmg=1.5)
    _, forced = calc_damage(panel, 100, enemy, "crit", 0.0, None, "def", "sharp")
    _, double = calc_damage(panel, 100, enemy, "doubleCrit", 0.0, None, "def", "sharp")
    assert forced[2].value == pytest.approx(2.5)
    assert double[2].value == pytest.approx(2.5 ** 2)


def test_standard_agents_are_unaffected_by_sharp_support():
    """Agents with sharp_crit_dmg == 0 must keep the plain crit formula."""
    from zzzforge.damage import calc_damage
    from zzzforge.panel import Panel

    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    panel = Panel(char_base_atk=1000.0, crit=0.5, crit_dmg=1.0)
    _, zones = calc_damage(panel, 100, enemy, "avg")
    assert zones[2].value == pytest.approx(1.5)
    assert "锐暴" not in zones[2].detail


# -- conditional W-engine passives -------------------------------------

def test_stack_passive_scales_and_defaults_to_cap():
    from zzzforge.panel import Panel, apply_wengine_talents

    zero = Panel(); apply_wengine_talents(zero, "14104", 1, stacks=0)
    full = Panel(); apply_wengine_talents(full, "14104", 1)          # default = cap
    half = Panel(); apply_wengine_talents(half, "14104", 1, stacks=4)

    assert zero.atk_pct == pytest.approx(0)
    assert half.atk_pct == pytest.approx(0.035 * 4)
    assert full.atk_pct == pytest.approx(0.035 * 8)


def test_flag_gated_effect_needs_the_flag():
    from zzzforge.panel import Panel, apply_wengine_talents

    off = Panel(); apply_wengine_talents(off, "14110", 1)                 # 后场充能
    assert off.ener_regen_base == pytest.approx(0)

    on = Panel(); apply_wengine_talents(on, "14110", 1, flags=("offField",))
    assert on.ener_regen_base == pytest.approx(0.6)


def test_threshold_block_only_fires_at_its_stack_count():
    from zzzforge.panel import Panel, apply_wengine_talents

    low = Panel(); apply_wengine_talents(low, "14125", 1, stacks=14)   # 玉壶青冰 15 层才给全队增伤
    high = Panel(); apply_wengine_talents(high, "14125", 1, stacks=15)
    assert low.dmg_bonus == pytest.approx(0)
    assert high.dmg_bonus == pytest.approx(0.20)


def test_every_s_rank_engine_is_covered():
    from zzzforge.panel import load_wengine_talents
    import json, os

    path = Path(__file__).resolve().parents[1] / "src" / "zzzforge" / "data" / "wengine-talents.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["_schema"]["version"] == "2.0"
    entries = doc["items"]
    assert len(entries) >= 50, f"only {len(entries)} engines transcribed"
    for weapon_id, entry in entries.items():
        assert entry.get("effects") or entry.get("conditional"), weapon_id
        for block in entry.get("conditional") or []:
            for effect in block["effects"]:
                assert len(effect["values"]) == 5, f"{weapon_id} {effect['stat']}"


# -- skill-scoped damage bonus -----------------------------------------

def test_skill_type_unlocks_its_bonus_bucket():
    """拂晓生花 2pc grants basic_dmg_ +15%; it must not apply to other skills."""
    from zzzforge.damage import calc_damage
    from zzzforge.dataset import load_disc_sets
    from zzzforge.discs import DiscContext, evaluate_set
    from zzzforge.panel import Panel

    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    panel = Panel(char_base_atk=1000.0, crit=0.0, crit_dmg=0.0)
    evaluate_set(panel, "DawnsBloom", 2, load_disc_sets(), DiscContext())
    assert panel.extra["basic_dmg_"] == pytest.approx(0.15)

    no_skill, _ = calc_damage(panel, 100, enemy)
    basic, zones = calc_damage(panel, 100, enemy, skill_type="basic")
    ult, _ = calc_damage(panel, 100, enemy, skill_type="ult")

    assert basic == pytest.approx(no_skill * 1.15)
    assert ult == pytest.approx(no_skill)
    assert "basic" in [z.detail for z in zones if z.name == "damage_bonus"][0]


# -- daze (失衡值) ------------------------------------------------------

def test_daze_multiplies_impact_not_attack():
    from zzzforge.damage import calc_daze
    from zzzforge.panel import Panel

    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    panel = Panel(char_base_atk=1000.0, def_base=400.0)
    panel.impact_base = 100.0

    value, zones = calc_daze(panel, 15.6, enemy)
    assert value == pytest.approx(15.6)          # 100 impact x 15.6%
    assert "Impact" in zones[0].detail


def test_daze_inc_from_set_and_enemy_resistance():
    from zzzforge.damage import calc_daze
    from zzzforge.dataset import load_disc_sets
    from zzzforge.discs import DiscContext, evaluate_set
    from zzzforge.panel import Panel

    panel = Panel()
    panel.impact_base = 100.0
    evaluate_set(panel, "KingOfTheSummit", 2, load_disc_sets(), DiscContext())
    assert panel.daze_inc == pytest.approx(0.06)

    neutral = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
    resistant = {**neutral, "daze_res": 0.3}

    plain, _ = calc_daze(panel, 100.0, neutral)
    blocked, _ = calc_daze(panel, 100.0, resistant)
    assert plain == pytest.approx(100 * 1.06)
    assert blocked == pytest.approx(100 * 1.06 * 0.7)


# -- input validation ---------------------------------------------------

def test_error_hierarchy_separates_bad_input_from_bad_data():
    from zzzforge.dataset import DatasetError
    from zzzforge.errors import ValidationError, ZzzForgeError

    assert issubclass(ValidationError, ValueError)
    assert issubclass(ValidationError, ZzzForgeError)
    assert issubclass(DatasetError, RuntimeError)
    assert issubclass(DatasetError, ZzzForgeError)
    # A caller must be able to tell "you asked for nonsense" from "we lack data".
    assert not issubclass(ValidationError, DatasetError)


@pytest.mark.parametrize("level", [-1, 0, 61, 1000, 1.5, True, "60"])
def test_character_level_out_of_range_is_rejected(level):
    from zzzforge.errors import ValidationError
    from zzzforge.panel import character_panel

    char = {"stats": {"hp": 10000, "atk": 10000, "def": 10000}, "level": {}}
    with pytest.raises(ValidationError) as exc:
        character_panel(char, level)
    assert exc.value.field == "level"


@pytest.mark.parametrize("refine", [0, 6, 99, -1])
def test_refinement_out_of_range_is_rejected(refine):
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel, apply_wengine

    with pytest.raises(ValidationError) as exc:
        apply_wengine(Panel(), {"id": "14109", "level": {}}, 60, refine)
    assert exc.value.field == "refinement"


@pytest.mark.parametrize("mv", [-1, -0.5, float("nan"), float("inf")])
def test_non_finite_or_negative_multiplier_is_rejected(mv):
    from zzzforge.damage import calc_damage
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel

    with pytest.raises(ValidationError) as exc:
        calc_damage(Panel(), mv, {"level": 60, "defence": 952.8})
    assert exc.value.field == "skill_mv"


def test_enemy_missing_fields_names_what_is_missing():
    from zzzforge.damage import calc_damage
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel

    with pytest.raises(ValidationError) as exc:
        calc_damage(Panel(), 100, {})
    assert exc.value.field == "enemy"
    assert "level" in str(exc.value) and "defence" in str(exc.value)
    assert exc.value.hint

    with pytest.raises(ValidationError):
        calc_damage(Panel(), 100, {"level": 60})


def test_negative_stun_ratio_is_rejected():
    from zzzforge.damage import calc_daze
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel

    with pytest.raises(ValidationError) as exc:
        calc_daze(Panel(), -1, {"level": 60, "defence": 100})
    assert exc.value.field == "stun_ratio"


def test_unknown_disc_set_is_a_validation_error_not_a_keyerror():
    from zzzforge.dataset import load_disc_sets
    from zzzforge.discs import DiscContext, evaluate_set
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel

    with pytest.raises(ValidationError) as exc:
        evaluate_set(Panel(), "NoSuchSet", 2, load_disc_sets(), DiscContext())
    assert exc.value.field == "disc_set"
    assert "sets" in (exc.value.hint or "")


# -- shipped data validation -------------------------------------------

def test_disc_set_validation_names_the_offending_entry():
    from zzzforge.dataset import DatasetError
    from zzzforge.validate import validate_disc_sets

    with pytest.raises(DatasetError) as exc:
        validate_disc_sets({"sets": [{"id": 1, "set2": {}}]})
    assert "missing key" in str(exc.value)

    with pytest.raises(DatasetError) as exc:
        validate_disc_sets({"sets": [{"key": "X", "id": 1, "set2": {
            "conditions": [], "effects": [{"stat": "atk_", "value": 1, "unit": "wat"}]}}]})
    assert "X" in str(exc.value) and "unit" in str(exc.value)


def test_wengine_validation_requires_five_refinement_values():
    from zzzforge.dataset import DatasetError
    from zzzforge.validate import validate_wengine_talents

    bad = {"items": {"1": {"name": "x", "conditional": [
        {"when": "stacks", "effects": [{"stat": "atk_pct", "values": [1, 2], "unit": "pct"}]}]}}}
    with pytest.raises(DatasetError) as exc:
        validate_wengine_talents(bad)
    assert "5 refinement values" in str(exc.value)


def test_wengine_validation_rejects_unknown_condition_form():
    from zzzforge.dataset import DatasetError
    from zzzforge.validate import validate_wengine_talents

    bad = {"items": {"1": {"name": "x", "conditional": [{"when": "whenever", "effects": []}]}}}
    with pytest.raises(DatasetError) as exc:
        validate_wengine_talents(bad)
    assert "not a known form" in str(exc.value)


def test_shipped_data_passes_its_own_validation():
    from zzzforge.dataset import load_disc_sets
    from zzzforge.panel import load_wengine_talents

    assert len(load_disc_sets()) == 32
    assert len(load_wengine_talents()) == 52


# -- anomaly / disorder damage -----------------------------------------

ANOM_ENEMY = {"level": 60, "defence": 0.0, "res": 0.0, "stun": 1.0, "stunned": False}


def test_anomaly_uses_the_per_element_coefficient():
    from zzzforge.damage import ANOMALY_MULTIPLIERS, calc_anomaly
    from zzzforge.panel import Panel

    panel = Panel(char_base_atk=1000.0)
    # def=0 makes the defence zone 1.0, so only the coefficients differ.
    for element, coef in ANOMALY_MULTIPLIERS.items():
        value, zones = calc_anomaly(panel, element, ANOM_ENEMY, 60, "anomaly")
        expected = coef * 1000 * (1 + (60 - 1) / 59)
        assert value == pytest.approx(expected), element
        assert zones[0].name == "base"


def test_anomaly_proficiency_adds_one_percent_each():
    from zzzforge.damage import calc_anomaly
    from zzzforge.panel import Panel

    bare = Panel(char_base_atk=1000.0)
    buffed = Panel(char_base_atk=1000.0)
    buffed.anom_prof_flat = 100.0          # +100 proficiency = +100%

    base, _ = calc_anomaly(bare, "fire", ANOM_ENEMY, 60, "anomaly")
    more, _ = calc_anomaly(buffed, "fire", ANOM_ENEMY, 60, "anomaly")
    assert more == pytest.approx(base * 2.0)


def test_disorder_decays_with_time():
    from zzzforge.damage import calc_anomaly
    from zzzforge.panel import Panel

    panel = Panel(char_base_atk=1000.0)
    fresh, zones = calc_anomaly(panel, "electric", ANOM_ENEMY, 60, "disorder", 0)
    stale, _ = calc_anomaly(panel, "electric", ANOM_ENEMY, 60, "disorder", 10)

    # electric disorder: (4.5 + 10 x 1.25) -> (4.5 + 0 x 1.25)
    lvl = 1 + (60 - 1) / 59
    assert fresh == pytest.approx((4.5 + 10 * 1.25) * 1000 * lvl)
    assert stale == pytest.approx(4.5 * 1000 * lvl)
    assert "4.5" in zones[0].detail


def test_unknown_anomaly_element_is_rejected():
    from zzzforge.damage import calc_anomaly
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel

    with pytest.raises(ValidationError) as exc:
        calc_anomaly(Panel(), "lumiflux", ANOM_ENEMY, 60, "anomaly")
    assert exc.value.field == "element"

    with pytest.raises(ValidationError):
        calc_anomaly(Panel(), "fire", ANOM_ENEMY, 60, "nonsense")


# -- 锋御 (Armorer) resource economy ------------------------------------

def test_wishfire_economy_matches_the_in_game_text():
    from zzzforge.armorer import (GATHERING_BLADES_ENTRY_WISHFIRE, WISHFIRE_COST,
                                  WISHFIRE_MAX, gathering_blades_available, maims_for_one_window,
                                  wishfire)

    # 「每消除一层残痕，获得 40 点愿火，最多 160」
    assert wishfire(1) == 40
    assert wishfire(3) == 120
    assert wishfire(4) == WISHFIRE_MAX
    assert wishfire(99) == WISHFIRE_MAX
    # 「消耗 120 点愿火发动执旌·聚锋」
    assert maims_for_one_window() == WISHFIRE_COST // 40
    assert gathering_blades_available(119) == 0
    assert gathering_blades_available(WISHFIRE_COST) == 1
    assert GATHERING_BLADES_ENTRY_WISHFIRE == 120


def test_embermark_rates_are_per_skill_class():
    from zzzforge.armorer import EMBERMARK_RATES, EmberLedger

    ledger = EmberLedger()
    ledger.add("key", 1000)
    ledger.add("maim", 1000)
    ledger.add("other", 1000)
    assert ledger.stored == pytest.approx(
        1000 * (EMBERMARK_RATES["key"] + EMBERMARK_RATES["maim"] + EMBERMARK_RATES["other"]))


def test_team_bonus_multiplies_accumulation_by_1_35():
    from zzzforge.armorer import EMBERMARK_TEAM_BONUS, EmberLedger

    solo = EmberLedger(); solo.add("key", 10000, team_bonus=False)
    team = EmberLedger(); team.add("key", 10000, team_bonus=True)
    assert team.stored == pytest.approx(solo.stored * (1 + EMBERMARK_TEAM_BONUS))


def test_emberburst_is_true_damage_with_the_80_percent_followup():
    from zzzforge.armorer import EMBERMARK_FOLLOWUP_RATE, EmberLedger

    ledger = EmberLedger()
    ledger.add("key", 100000)
    burst = ledger.burst(followup_of=60000)
    assert burst["followup"] == pytest.approx(60000 * EMBERMARK_FOLLOWUP_RATE)
    assert burst["burst"] == pytest.approx(ledger.stored + 60000 * EMBERMARK_FOLLOWUP_RATE)
    assert "真实伤害" in burst["note"]


def test_armorer_rejects_negative_inputs():
    from zzzforge.armorer import EmberLedger, emberburst_damage, rotation_summary, wishfire
    from zzzforge.errors import ValidationError

    with pytest.raises(ValidationError):
        wishfire(-1)
    with pytest.raises(ValidationError):
        emberburst_damage(-1)
    with pytest.raises(ValidationError):
        rotation_summary(-1)
    with pytest.raises(ValidationError):
        EmberLedger().add("nonsense", 1)


def test_rotation_summary_is_consistent_between_pool_and_ledger():
    from zzzforge.armorer import rotation_summary

    r = rotation_summary(maim_count=4, key_damage=120000, maim_damage=18000,
                         other_damage=60000, team_bonus=True, entry_wishfire=True)
    assert r["wishfire"] == 160
    assert r["gathering_blades"] == 1
    # 0.6/0.4/0.3 rates, all scaled by the team bonus
    expected = (120000 * 0.6 + 18000 * 0.4 + 60000 * 0.3) * 1.35
    assert r["stored"] == pytest.approx(round(expected, 2))


# -- MCP surface -------------------------------------------------------
# The tools are the agent-facing API, so their contracts get the same scrutiny
# as the engine: right numbers, and errors returned as data rather than raised.

mcp = pytest.importorskip("mcp", reason="mcp extra not installed")


def test_mcp_lists_and_resolves_agents():
    from zzzforge import mcp_server as mcp_srv

    out = mcp_srv.list_agents("安比")
    assert out["ok"] and out["count"] >= 1
    assert any(a["zh"] == "安比" for a in out["agents"])

    detail = mcp_srv.get_agent("安比")
    assert detail["ok"]
    assert detail["element"] == "electric" and detail["specialty"] == "stun"
    assert detail["skills"], "skill multipliers must be extracted"
    assert all("mv" in hit for hit in detail["skills"])


def test_mcp_damage_routes_armorer_to_def_and_sharp():
    from zzzforge import mcp_server as mcp_srv

    armorer = mcp_srv.calc_damage("挽昼", 100)
    assert armorer["ok"]
    assert armorer["scaling"] == "def" and armorer["damage_type"] == "sharp"

    normal = mcp_srv.calc_damage("安比", 100)
    assert normal["scaling"] == "atk" and normal["damage_type"] == "standard"
    # 挽昼 100% MV on 441 DEF differs from 安比 on 659 ATK — guards against the
    # two paths collapsing into one.
    assert armorer["damage"] != normal["damage"]


def test_mcp_returns_errors_as_data_not_exceptions():
    from zzzforge import mcp_server as mcp_srv

    bad_agent = mcp_srv.calc_damage("不存在的角色", 100)
    assert bad_agent["ok"] is False and "error" in bad_agent

    bad_set = mcp_srv.calc_damage("安比", 100, disc_sets="NoSuchSet:4")
    assert bad_set["ok"] is False and bad_set.get("field")

    bad_mv = mcp_srv.calc_damage("安比", -5)
    assert bad_mv["ok"] is False and "hint" in bad_mv


def test_mcp_armorer_and_set_check():
    from zzzforge import mcp_server as mcp_srv

    ledger = mcp_srv.armorer_ledger(maims=4, key_damage=120000)
    assert ledger["ok"] and ledger["wishfire"] == 160

    recommend = mcp_srv.check_sets("安比", "")
    four, two = recommend["recommended_4"], recommend["recommended_2"]
    checked = mcp_srv.check_sets("安比", f"{four}:4,{two}:2")
    assert checked["ok"]
    assert checked["matches_recommendation"] is True

    # A different 2-piece must read as a miss, not silently pass.
    wrong = mcp_srv.check_sets("安比", f"{four}:4,ThornedRose:2")
    assert wrong["matches_recommendation"] is False


def test_mcp_advises_when_an_engine_has_unmodelled_parts():
    """A lower number must never read as "worse" when a passive part is missing."""
    from zzzforge import mcp_server as mcp_srv

    out = mcp_srv.calc_damage("挽昼", 200, wengine="蜃炎梦火")
    assert out["ok"]
    assert out["wengine_unmodeled"], "signature engine has conditional parts we skip"
    assert any("锐化" in item or "火伤" in item for item in out["wengine_unmodeled"])

    plain = mcp_srv.calc_damage("挽昼", 200)
    assert plain["wengine_unmodeled"] == []


def test_mcp_skill_labels_carry_their_group():
    from zzzforge import mcp_server as mcp_srv

    detail = mcp_srv.get_agent("挽昼")
    groups = {hit["group"] for hit in detail["skills"]}
    assert groups <= {"basic", "dodge", "dash", "special", "ex", "chain", "ult",
                      "assist", "followup", "counter"}
    assert all(hit.get("group_zh") for hit in detail["skills"])
    # The dataset repeats each number under a "失衡倍率" row; dedupe must hold.
    keys = [(h["group"], h["mv"], h["stun"]) for h in detail["skills"]]
    assert len(keys) == len(set(keys))


def test_mcp_recommendation_returns_set_keys_not_ids():
    from zzzforge import mcp_server as mcp_srv
    from zzzforge.dataset import load_disc_sets

    rec = mcp_srv.get_agent("挽昼")["recommended"]
    assert rec["set4"] in load_disc_sets()
    assert rec["set2"] in load_disc_sets()


# -- ensemble simulation ------------------------------------------------

SIM_ENEMY = {"level": 60, "defence": 0.0, "res": 0.0, "stun": 1.0, "stunned": False}
SIM_HITS = [{"mv": 100.0, "count": 4}]


def test_same_seed_reproduces_the_same_ensemble():
    from zzzforge.panel import Panel
    from zzzforge.sim import simulate_rotation

    panel = Panel(char_base_atk=1000.0)
    panel.crit = 0.5
    a = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=42, target_error=0.005)
    b = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=42, target_error=0.005)
    assert a.runs == b.runs and a.mean == b.mean


def test_different_seeds_stay_within_the_reported_error():
    from zzzforge.panel import Panel
    from zzzforge.sim import simulate_rotation

    panel = Panel(char_base_atk=1000.0)
    panel.crit = 0.5
    a = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=1, target_error=0.002)
    b = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=2, target_error=0.002)

    # 两者的差应当落在合并误差量级内，而不是随意漂移
    tolerance = 4 * max(a.rel_error, b.rel_error) * a.mean
    assert abs(a.mean - b.mean) < tolerance


def test_percentiles_are_ordered_and_straddle_the_median():
    from zzzforge.panel import Panel
    from zzzforge.sim import simulate_rotation

    panel = Panel(char_base_atk=1000.0)
    panel.crit = 0.6
    e = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=42, target_error=0.002)
    assert e.p10 <= e.p50 <= e.p90
    assert e.p10 < e.p90, "暴击率 60% 时应能看到明显的离散度"


def test_loose_target_stops_early_and_flags_convergence():
    from zzzforge.panel import Panel
    from zzzforge.sim import simulate_rotation

    panel = Panel(char_base_atk=1000.0)
    panel.crit = 0.5
    e = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=42, target_error=0.02)
    assert e.converged is True
    assert e.runs < 5000


def test_simulation_declares_what_it_cannot_model():
    """缺的随机源必须出现在返回值里，不能只写在注释里。"""
    from zzzforge.panel import Panel
    from zzzforge.sim import MISSING_SOURCES, simulate_rotation

    panel = Panel(char_base_atk=1000.0)
    e = simulate_rotation(panel, SIM_HITS, SIM_ENEMY, seed=42, target_error=0.02)
    assert e.missing == MISSING_SOURCES
    assert "rotation_timing" in e.as_dict()["missing_sources"]


def test_simulation_rejects_bad_input():
    from zzzforge.errors import ValidationError
    from zzzforge.panel import Panel
    from zzzforge.sim import simulate_rotation

    with pytest.raises(ValidationError):
        simulate_rotation(Panel(), [], SIM_ENEMY)
    with pytest.raises(ValidationError):
        simulate_rotation(Panel(), [{"mv": 0}], SIM_ENEMY)
    with pytest.raises(ValidationError):
        simulate_rotation(Panel(), SIM_HITS, SIM_ENEMY, target_error=0)
