"""Round-trip the calculators against a dataset.

Skipped when no dataset is present. To run:

    ZZZFORGE_DATA=/path/to/dataset pytest -q
"""

from __future__ import annotations

import pytest

from zzzforge.dataset import Dataset, DatasetError, resolve_data_dir
from zzzforge.damage import calc_damage, defence_zone
from zzzforge.panel import apply_wengine, character_panel


@pytest.fixture(scope="module")
def dataset() -> Dataset:
    try:
        return Dataset(resolve_data_dir())
    except DatasetError as exc:  # pragma: no cover - environment dependent
        pytest.skip(str(exc))


def test_anby_level_60_panel(dataset):
    """Hand-computed reference: 95 + 5.423*59 + 169 = 583.957."""
    panel = character_panel(dataset.character("Anby"), 60, core=False)
    assert panel.char_base_atk == pytest.approx(583.957, abs=1e-6)
    assert panel.hp_base == pytest.approx(7500.7134, abs=1e-6)
    assert panel.def_base == pytest.approx(612.6038, abs=1e-6)
    assert panel.crit == pytest.approx(0.05)
    assert panel.crit_dmg == pytest.approx(0.50)
    assert panel.impact_base == 118
    assert panel.anom_mas_base == 94
    assert panel.anom_prof_base == 93
    assert panel.ener_regen_base == pytest.approx(1.20)


def test_core_skill_is_folded_into_the_default_panel(dataset):
    """The in-game panel includes the core skill: Anby reads 659, not 584."""
    plain = character_panel(dataset.character("Anby"), 60, core=False)
    full = character_panel(dataset.character("Anby"), 60, core=True)
    assert full.char_base_atk - plain.char_base_atk == pytest.approx(75.0)
    assert full.impact - plain.impact == pytest.approx(18.0)
    assert round(full.char_base_atk) == 659


@pytest.mark.parametrize(
    "agent, expected",
    [
        # Each of these once exercised a different unit convention and each was
        # wrong before the format string drove the conversion.
        ("妮可", {"ener_regen_base": 0.36}),       # 基础能量自动回复, ÷100
        ("照", {"hp_pct": 0.18}),                  # 生命值 with a "%" format, ÷10000
    ],
)
def test_core_skill_unit_conventions(dataset, agent, expected):
    from zzzforge.panel import core_bonus_additions

    bonus = core_bonus_additions(dataset.character(agent), 60)
    for key, value in expected.items():
        assert bonus.get(key) == pytest.approx(value), f"{agent}.{key}"


def test_every_agent_lands_on_an_integer(dataset):
    """The growth model is linear with no hidden terms: all agents must round cleanly.

    This is the strongest structural check available without the encrypted
    config tables. It fails loudly if the growth divisor is ever wrong.
    """
    checked = 0
    for entity_id in dataset.index("character"):
        char = dataset.detail("character", entity_id)
        if not char.get("stats"):
            continue
        panel = character_panel(char, 60, core=False)
        for label, value in (
            ("ATK", panel.char_base_atk),
            ("HP", panel.hp_base),
            ("DEF", panel.def_base),
        ):
            drift = abs(value - round(value))
            assert drift <= 0.5, f"{entity_id} {label}={value:.4f} deviates {drift:.4f}"
        checked += 1
    assert checked >= 60, f"only {checked} agents had stats"


def test_wengine_growth_matches_reference(dataset):
    """base * (1 + multiplier + 0.8922 * ascension); Deep Sea Visitor is 50 * (1+9.409+4.461)."""
    wengine = dataset.weapon("霰落星殿")
    panel = character_panel(dataset.character("Anby"), 60)
    apply_wengine(panel, wengine, 60, 1)
    assert panel.wengine_base_atk == pytest.approx(743.5, abs=0.05)


def test_defence_zone_against_reference_enemy():
    zone, _, factor = defence_zone(60, 952.8)
    assert factor == 794
    assert zone == pytest.approx(0.454545, abs=1e-6)


def test_full_chain_is_monotonic_in_attack(dataset):
    """Sanity: more ATK must never lower damage."""
    char = dataset.character("Anby")
    enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.5, "stunned": True}
    low = character_panel(char, 60)
    high = character_panel(char, 60)
    high.atk_flat += 100
    low_damage, _ = calc_damage(low, 2500, enemy)
    high_damage, _ = calc_damage(high, 2500, enemy)
    assert high_damage > low_damage
