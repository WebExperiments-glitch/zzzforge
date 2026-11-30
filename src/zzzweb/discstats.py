"""Drive-disc main / sub-stat tables.

Values follow the in-game tables (S/A/B rank) as transcribed by
frzyc/genshin-optimizer ``libs/zzz/consts/src/disc.ts`` (MIT) and confirmed by
community references: ZZZ sub-stats roll a *fixed* amount per upgrade —
there are no random tiers — so ``value = base[rarity] * rolls``.

Main stats scale linearly from 25% of the max value at +0 to 100% at max level.
"""

from __future__ import annotations

from zzzforge.panel import Panel

RARITY: dict[str, dict] = {
    "S": {"max_level": 15, "subs_low": 3, "subs_high": 4, "upgrades": 5, "color": "#FFB524"},
    "A": {"max_level": 12, "subs_low": 2, "subs_high": 3, "upgrades": 4, "color": "#C77DFF"},
    "B": {"max_level": 9, "subs_low": 1, "subs_high": 2, "upgrades": 3, "color": "#4CC9F0"},
}

ELEMENTS = ("physical", "fire", "ice", "electric", "ether", "wind")

_m123 = {"B": 0.10, "A": 0.20, "S": 0.30}
MAIN_MAX: dict[str, dict] = {
    "hp": {"B": 734, "A": 1468, "S": 2200},
    "atk": {"B": 104, "A": 212, "S": 316},
    "def": {"B": 60, "A": 124, "S": 184},
    "hp_": dict(_m123),
    "atk_": dict(_m123),
    "def_": {"B": 0.16, "A": 0.32, "S": 0.48},
    "anomProf": {"B": 32, "A": 60, "S": 92},
    "crit_": {"B": 0.08, "A": 0.16, "S": 0.24},
    "crit_dmg_": {"B": 0.16, "A": 0.32, "S": 0.48},
    "pen_": {"B": 0.08, "A": 0.16, "S": 0.24},
    "anomMas_": dict(_m123),
    "enerRegen_": {"B": 0.20, "A": 0.40, "S": 0.60},
    "impact_": {"B": 0.06, "A": 0.12, "S": 0.18},
}
for _el in ELEMENTS:
    MAIN_MAX[f"{_el}_dmg_"] = dict(_m123)

SUB_BASE: dict[str, dict] = {
    "hp": {"B": 39, "A": 79, "S": 112},
    "atk": {"B": 7, "A": 15, "S": 19},
    "def": {"B": 5, "A": 10, "S": 15},
    "hp_": {"B": 0.01, "A": 0.02, "S": 0.03},
    "atk_": {"B": 0.01, "A": 0.02, "S": 0.03},
    "def_": {"B": 0.016, "A": 0.032, "S": 0.048},
    "pen": {"B": 3, "A": 6, "S": 9},
    "crit_": {"B": 0.008, "A": 0.016, "S": 0.024},
    "crit_dmg_": {"B": 0.016, "A": 0.032, "S": 0.048},
    "anomProf": {"B": 3, "A": 6, "S": 9},
}

SUB_KEYS: tuple[str, ...] = (
    "hp", "atk", "def", "hp_", "atk_", "def_", "pen", "crit_", "crit_dmg_", "anomProf",
)

SLOT_MAINS: dict[str, tuple[str, ...]] = {
    "1": ("hp",),
    "2": ("atk",),
    "3": ("def",),
    "4": ("hp_", "atk_", "def_", "crit_", "crit_dmg_", "anomProf"),
    "5": ("hp_", "atk_", "def_", "pen_", *(f"{e}_dmg_" for e in ELEMENTS)),
    "6": ("hp_", "atk_", "def_", "anomMas_", "impact_", "enerRegen_"),
}

ALL_MAIN_KEYS: tuple[str, ...] = tuple(
    dict.fromkeys(k for keys in SLOT_MAINS.values() for k in keys)
)

# Display metadata -------------------------------------------------------------
STAT_ZH: dict[str, str] = {
    "hp": "生命值", "atk": "攻击力", "def": "防御力",
    "hp_": "生命值%", "atk_": "攻击力%", "def_": "防御力%",
    "pen": "穿透值", "pen_": "穿透率",
    "crit_": "暴击率", "crit_dmg_": "暴击伤害",
    "anomProf": "异常精通", "anomMas_": "异常掌控%",
    "enerRegen_": "能量回复", "impact_": "冲击力%",
    "physical_dmg_": "物理伤害", "fire_dmg_": "火属性伤害", "ice_dmg_": "冰属性伤害",
    "electric_dmg_": "电属性伤害", "ether_dmg_": "以太伤害", "wind_dmg_": "风属性伤害",
    "frost_dmg_": "烈霜伤害", "lumiflux_dmg_": "流明伤害",
}
STAT_EN: dict[str, str] = {
    "hp": "HP", "atk": "ATK", "def": "DEF",
    "hp_": "HP%", "atk_": "ATK%", "def_": "DEF%",
    "pen": "PEN", "pen_": "PEN Ratio",
    "crit_": "CRIT Rate", "crit_dmg_": "CRIT DMG",
    "anomProf": "Anomaly Proficiency", "anomMas_": "Anomaly Mastery%",
    "enerRegen_": "Energy Regen", "impact_": "Impact%",
    "physical_dmg_": "Physical DMG", "fire_dmg_": "Fire DMG", "ice_dmg_": "Ice DMG",
    "electric_dmg_": "Electric DMG", "ether_dmg_": "Ether DMG", "wind_dmg_": "Wind DMG",
    "frost_dmg_": "Frost DMG", "lumiflux_dmg_": "Lumiflux DMG",
}
PERCENT_STATS = frozenset(k for k in STAT_ZH if k.endswith("_") or k == "crit_") | {"crit_dmg_"}


def is_percent(stat: str) -> bool:
    return stat.endswith("_") or stat in ("crit_", "crit_dmg_")


def main_stat_value(stat: str, rarity: str, level: int) -> float:
    max_val = MAIN_MAX[stat][rarity]
    max_level = RARITY[rarity]["max_level"]
    level = max(0, min(int(level), max_level))
    return max_val * (0.25 + 0.75 * level / max_level)


def sub_stat_value(stat: str, rarity: str, rolls: int) -> float:
    return SUB_BASE[stat][rarity] * max(1, int(rolls))


def format_stat(stat: str, value: float, digits: int = 1) -> str:
    if is_percent(stat):
        return f"{value * 100:.{digits}f}%"
    if value >= 100:
        return f"{value:.0f}"
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


# Panel mapping ------------------------------------------------------------------
# Each disc stat is expressed as an additive contribution to a ``Panel`` field so
# the optimiser can sum six discs as plain dicts before materialising a Panel.
_PANEL_FIELD: dict[str, str] = {
    "hp": "hp_flat", "atk": "atk_flat", "def": "def_flat",
    "hp_": "hp_pct", "atk_": "atk_pct", "def_": "def_pct",
    "pen": "pen", "pen_": "pen_rate",
    "crit_": "crit", "crit_dmg_": "crit_dmg",
    "anomProf": "anom_prof_flat", "anomMas_": "anom_mas_pct",
    "enerRegen_": "ener_regen_pct", "impact_": "impact_pct",
}


def stat_target(stat: str) -> str:
    """``Panel`` attribute name, or ``extra:<key>`` for elemental damage."""
    field = _PANEL_FIELD.get(stat)
    if field:
        return field
    if stat.endswith("_dmg_"):
        return f"extra:{stat}"
    raise KeyError(f"unknown disc stat: {stat}")


def disc_additions(disc: dict) -> dict[str, float]:
    """Flat dict of ``target -> value`` contributed by one disc (main + subs).

    When an explicit ``main_value`` or per-sub ``value`` is present it wins: a
    real profile already carries the exact rolled numbers, and recomputing them
    from the base tables would quietly hide any divergence between our tables
    and the game. The table path stays for discs the user builds by hand.
    """
    out: dict[str, float] = {}
    rarity = disc.get("rarity", "S")
    level = disc.get("level", RARITY[rarity]["max_level"])
    main = disc.get("main")
    if main:
        t = stat_target(main)
        explicit = disc.get("main_value")
        value = float(explicit) if explicit is not None else main_stat_value(main, rarity, level)
        out[t] = out.get(t, 0.0) + value
    for sub in disc.get("subs") or []:
        stat = sub.get("stat")
        if not stat:
            continue
        t = stat_target(stat)
        explicit = sub.get("value")
        value = float(explicit) if explicit is not None else sub_stat_value(stat, rarity, sub.get("rolls", 1))
        out[t] = out.get(t, 0.0) + value
    return out


def apply_additions(panel: Panel, additions: dict[str, float]) -> None:
    for target, value in additions.items():
        if target.startswith("extra:"):
            key = target[6:]
            panel.extra[key] = panel.extra.get(key, 0.0) + value
        else:
            setattr(panel, target, getattr(panel, target) + value)


def merge_additions(*parts: dict[str, float]) -> dict[str, float]:
    out: dict[str, float] = {}
    for part in parts:
        for k, v in part.items():
            out[k] = out.get(k, 0.0) + v
    return out


def tables() -> dict:
    """Serialisable tables for the frontend."""
    return {
        "rarity": RARITY,
        "slot_mains": SLOT_MAINS,
        "main_max": MAIN_MAX,
        "sub_base": SUB_BASE,
        "sub_keys": SUB_KEYS,
        "stat_zh": STAT_ZH,
        "stat_en": STAT_EN,
    }
