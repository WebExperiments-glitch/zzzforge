"""Constants and lookup tables.

Sources
-------
DEF_LEVEL_FACTOR      frzyc/genshin-optimizer  libs/zzz/formula/src/data/common/dmg.ts  (MIT)
WENGINE_ASC_*         frzyc/genshin-optimizer  libs/zzz/stats/src/wengine.ts            (MIT)
ELEMENT_* / SPECIALTY_*   derived from in-game enum values (see NOTICE.md)
ENEMY_PRESETS         hand-built reference enemies; replace with real monster rows
                      from the dataset for production use.
"""

from __future__ import annotations

# Level factor used by the defence zone:  def_zone = factor / (effDef + factor)
# Index equals the level; index 0 is unused (-1 sentinel, matching the upstream table).
DEF_LEVEL_FACTOR: tuple[int, ...] = (
    -1, 50, 54, 58, 62, 66, 71, 76, 82, 88, 94,
    100, 107, 114, 121, 129, 137, 145, 153, 162, 172,
    181, 191, 201, 211, 222, 233, 245, 256, 268, 281,
    293, 306, 319, 333, 347, 361, 375, 390, 405, 421,
    436, 452, 469, 485, 502, 519, 537, 555, 573, 592,
    610, 629, 649, 669, 689, 709, 730, 751, 772, 794,
)

# W-engine growth model (frzyc wengine.ts):
#   base_atk = base * (1 + atk_multiplier[level]/10000 + 0.8922 * ascension)
#   sub_stat = second * (1 + 0.3 * ascension)
#   ascension = clamp(level // 10, 0, 5)
WENGINE_ASC_ATK = 0.8922
WENGINE_ASC_SECOND = 0.3

# The dataset is published in several languages; enum labels come back localised.
# Normalise both directions here so callers never compare Chinese to English.
ELEMENT_KEY: dict[str, str] = {
    "物理": "physical", "物理属性": "physical", "Physical": "physical",
    "火": "fire", "火属性": "fire", "Fire": "fire",
    "冰": "ice", "冰属性": "ice", "Ice": "ice",
    "电": "electric", "电属性": "electric", "Electric": "electric",
    "以太": "ether", "以太属性": "ether", "Ether": "ether",
    "风": "wind", "风属性": "wind", "Wind": "wind",
    "烈霜": "frost", "Frost": "frost",
    "流明": "lumiflux", "Lumiflux": "lumiflux",
}

ELEMENT_ZH: dict[str, str] = {
    "physical": "物理", "fire": "火", "ice": "冰", "electric": "电",
    "ether": "以太", "wind": "风", "frost": "烈霜", "lumiflux": "流明",
}

SPECIALTY_KEY: dict[str, str] = {
    "强攻": "attack", "击破": "stun", "异常": "anomaly",
    "支援": "support", "防护": "defense",
    # Both appear in 3.3: 命破 (Rupture) on 5 agents, 锋御 (Armorer) on 克拉蕾 only.
    # Missing either one silently strips the agent's specialty, which disables every
    # specialty-gated set bonus (KingOfTheSummit, MoonlightLullaby, BunnyInWonderland).
    "命破": "rupture", "锋御": "armorer",
    "Attack": "attack", "Stun": "stun", "Anomaly": "anomaly",
    "Support": "support", "Defense": "defense",
    "Rupture": "rupture", "Armorer": "armorer",
}

SPECIALTY_ZH: dict[str, str] = {
    v: k for k, v in SPECIALTY_KEY.items() if not k.isascii()
}

# Elements that participate in the standard elemental damage-bonus bucket.
ELEMENTAL_DMG_KEYS: frozenset[str] = frozenset(
    {"physical", "fire", "ice", "electric", "ether", "wind"}
)

# Reference enemies. These are round numbers for smoke-testing, not game data.
# For real numbers pull `monster/*.json` from the dataset (see tools/fetch_dataset.py).
ENEMY_PRESETS: dict[str, dict] = {
    "boss60": dict(
        level=60, defence=952.8, res=0.0, stun=1.5, stunned=True,
        daze_res=0.0, daze_inc=0.0,
        note="Lv60 boss, no weakness, stunned",
    ),
    "boss60weak": dict(
        level=60, defence=952.8, res=-0.2, stun=1.5, stunned=True,
        daze_res=0.0, daze_inc=0.0,
        note="Lv60 boss, -20% weakness, stunned",
    ),
    "boss60raw": dict(
        level=60, defence=952.8, res=0.0, stun=1.0, stunned=False,
        daze_res=0.0, daze_inc=0.0,
        note="Lv60 boss, no weakness, not stunned",
    ),
    "mob60": dict(
        level=60, defence=600.0, res=0.0, stun=1.5, stunned=True,
        daze_res=0.0, daze_inc=0.0,
        note="Lv60 mob, stunned",
    ),
}
