"""Damage zones.

The observable damage model has four multiplicative buckets plus flat adders
that the community splits into eight "zones". All of them are reproduced here
so a result can be printed term by term, which is the whole point: a number
without its derivation is not auditable.

    damage = base_damage
           x damage_bonus        (1 + elemental + skill-type + generic)
           x crit                (1 + CR * CD, or the requested crit mode)
           x defence             (level_factor / (eff_def + level_factor))
           x resistance          (1 - res + res_ign)
           x stun_vulnerability  (stun multiplier when the target is stunned)
           x sheer               (1 + sheer_dmg, only for sheer damage)

Defence and resistance follow frzyc/genshin-optimizer `data/common/dmg.ts`
(MIT), which agrees term-by-term with the community reference document:

    eff_def = max(0, enemy_def * (1 - def_ign - ignore_def) * (1 - pen_rate) - pen)
"""

from __future__ import annotations

import math

from dataclasses import dataclass

from .errors import ValidationError
from .constants import DEF_LEVEL_FACTOR
from .panel import Panel

CRIT_MODES = ("avg", "crit", "nonCrit", "doubleCrit")


@dataclass(frozen=True)
class Zone:
    name: str
    value: float
    detail: str


def level_factor(level: int) -> int:
    idx = max(1, min(len(DEF_LEVEL_FACTOR) - 1, level))
    return DEF_LEVEL_FACTOR[idx]


def defence_zone(
    enemy_level: int,
    enemy_defence: float,
    def_ign: float = 0.0,
    pen_rate: float = 0.0,
    pen: float = 0.0,
) -> tuple[float, float, int]:
    """Return ``(zone_value, effective_defence, level_factor)``."""
    factor = level_factor(enemy_level)
    eff = max(enemy_defence * (1 - def_ign) * (1 - pen_rate) - pen, 0.0)
    return factor / (eff + factor), eff, factor


def crit_zone(crit: float, crit_dmg: float, mode: str = "avg") -> tuple[float, str]:
    cr = min(max(crit, 0.0), 1.0)
    cd = min(max(crit_dmg, 0.0), 5.0)
    if mode == "crit":
        return 1 + cd, f"1 + {cd * 100:.1f}% (forced crit)"
    if mode == "nonCrit":
        return 1.0, "1 (no crit)"
    if mode == "doubleCrit":
        return 1 + cd, f"1 + {cd * 100:.1f}% (double crit)"
    return 1 + cr * cd, f"1 + {cr * 100:.1f}% x {cd * 100:.1f}%"


def laceration_multiplier(crit: float, laceration: float) -> float:
    """Expected laceration (锐伤) multiplier — a *dual* factor in crit rate.

    Verified against frzyc `dmg.ts`:

        (1 + min(CR,1) * L) * (1 + max(CR-1,0) * L)

    The second term consumes crit rate above 100%, which is why stacking crit
    past the cap keeps paying off for laceration damage. No special-casing is
    needed anywhere else in the engine.
    """
    cr = max(crit, 0.0)
    return (1 + min(cr, 1.0) * laceration) * (1 + max(cr - 1.0, 0.0) * laceration)


ENEMY_REQUIRED = ("level", "defence")

# Per-element anomaly damage coefficients (frzyc data/char/util.ts). These are the
# multipliers the "attribute anomaly" damage instance is built from — the number
# that used to be missing, not the formula.
ANOMALY_MULTIPLIERS = {
    "fire": 0.5, "electric": 1.25, "ether": 0.625,
    "ice": 5.0, "physical": 7.13, "wind": 12.5,
}
# Disorder adds a time-decayed term: (10 - seconds since the anomaly landed).
DISORDER_TIME_MULTIPLIERS = {
    "fire": 1.0, "electric": 1.25, "ether": 1.25,
    "ice": 0.075, "physical": 0.075, "frost": 0.75, "wind": 0.0,
}
DISORDER_BASE = 4.5

SCALINGS = ("atk", "def")
# Daze (失衡值) is a separate accumulation model from damage: the skill's
# stun ratio multiplies IMPACT, not ATK/DEF, and enemy stagger resistances sit
# on their own axis. Formula matches frzyc data/common/daze.ts.
# Skill types that have their own damage-bonus bucket, e.g. 拂晓生花 gives
# basic_dmg_ +15%. Without selecting one, those bonuses would never apply.
SKILL_TYPES = ("basic", "dodge", "dash", "assist", "special", "ex",
               "chain", "ult", "followup")
DAMAGE_TYPES = ("standard", "sharp")


def scaling_for_specialty(specialty: str | None) -> str:
    """Which stat a skill multiplier multiplies.

    Armorer (锋御) agents scale off DEF instead of ATK — 挽昼's whole kit, and
    克拉蕾's, is built that way. Treating them as ATK agents understates their
    damage by a factor of roughly 1.5-2x, so this is not a cosmetic switch.
    """
    return "def" if specialty == "armorer" else "atk"


def calc_damage(
    panel: Panel,
    skill_mv: float,
    enemy: dict,
    crit_mode: str = "avg",
    extra_dmg_bonus: float = 0.0,
    element_key: str | None = None,
    scaling: str = "atk",
    damage_type: str = "standard",
    skill_type: str | None = None,
) -> tuple[float, list[Zone]]:
    """Compute expected damage and the zone breakdown behind it.

    ``skill_mv`` is the skill multiplier in percent (2500 == 2500%).
    ``scaling`` picks the stat it multiplies: ``"atk"`` for every normal agent,
    ``"def"`` for 锋御 (Armorer).
    """
    if not isinstance(skill_mv, (int, float)) or not math.isfinite(skill_mv):
        raise ValidationError("skill_mv", f"{skill_mv!r} 不是有限数值",
                              "倍率应为非负的百分数，例如 328.6")
    if skill_mv < 0:
        raise ValidationError("skill_mv", f"{skill_mv} 为负数", "倍率不能为负")
    missing = [key for key in ENEMY_REQUIRED if key not in enemy]
    if missing:
        raise ValidationError("enemy", f"缺少字段 {missing}",
                              "用 ENEMY_PRESETS 里的预设，或至少提供 level 与 defence")
    for key in ("level", "defence"):
        value = enemy.get(key)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValidationError(f"enemy.{key}", f"{value!r} 不是有限数值")
    if enemy.get("defence", 0) < 0:
        raise ValidationError("enemy.defence", f"{enemy['defence']} 为负数", "防御力不能为负")

    if scaling not in SCALINGS:
        raise ValueError(f"scaling must be one of {SCALINGS}")
    if damage_type not in DAMAGE_TYPES:
        raise ValueError(f"damage_type must be one of {DAMAGE_TYPES}")
    if crit_mode not in CRIT_MODES:
        raise ValueError(f"crit_mode must be one of {CRIT_MODES}")

    dmg_bonus = panel.dmg_bonus + extra_dmg_bonus
    if element_key:
        dmg_bonus += panel.extra.get(element_key, 0.0)
    # Skill-scoped bonus (普攻/冲刺/追加攻击…), e.g. 拂晓生花 2-piece.
    if skill_type:
        dmg_bonus += panel.extra.get(f"{skill_type}_dmg_", 0.0)

    scaled_stat = panel.defence if scaling == "def" else panel.atk
    base = scaled_stat * (skill_mv / 100.0)
    zones = [Zone("base", base, f"{scaled_stat:.1f} x {skill_mv:.0f}%"
                                 + (" (DEF)" if scaling == "def" else ""))]
    zone_note = f"1 + {dmg_bonus * 100:.1f}%"
    if skill_type:
        zone_note += f"（含{skill_type} +{panel.extra.get(f'{skill_type}_dmg_', 0.0) * 100:.1f}%）"
    zones.append(Zone("damage_bonus", 1 + dmg_bonus, zone_note))

    # 锐化伤害 (Sharp DMG) rolls against its own crit stat, and crit rate above
    # 100% gets a second roll. Formula matches frzyc's laceration_mult_.
    if damage_type == "sharp":
        lac = panel.sharp_crit_dmg
        if crit_mode == "nonCrit":
            cm, crit_detail = 1.0, "锐暴 1（不暴击）"
        elif crit_mode == "crit":
            cm, crit_detail = 1 + lac, f"锐暴 1 + {lac * 100:.1f}%（必暴）"
        elif crit_mode == "doubleCrit":
            cm, crit_detail = (1 + lac) ** 2, f"锐暴 (1 + {lac * 100:.1f}%)^2（双锐暴）"
        else:
            cm = laceration_multiplier(panel.crit, lac)
            crit_detail = (
                f"锐暴 1 + {min(panel.crit, 1) * 100:.1f}% x {lac * 100:.1f}%"
                + (f" (超暴击 {max(panel.crit - 1, 0) * 100:.1f}%)" if panel.crit > 1 else "")
            )
    else:
        cm, crit_detail = crit_zone(panel.crit, panel.crit_dmg, crit_mode)
    zones.append(Zone("crit", cm, crit_detail))

    dzone, eff_def, factor = defence_zone(
        enemy["level"], enemy["defence"], panel.def_ign, panel.pen_rate, panel.pen
    )
    zones.append(Zone("defence", dzone, f"{factor} / ({eff_def:.2f} + {factor})"))

    res = enemy["res"] - panel.res_ign
    zones.append(Zone("resistance", 1 - res, f"1 - ({res * 100:.0f}%)"))

    stun_mult = enemy["stun"] if enemy["stunned"] else 1.0
    zones.append(
        Zone(
            "stun_vulnerability",
            stun_mult,
            f"{'stunned' if enemy['stunned'] else 'not stunned'} x{stun_mult:.2f}",
        )
    )

    if panel.sheer_dmg > 0:
        zones.append(Zone("sheer", 1 + panel.sheer_dmg, f"1 + {panel.sheer_dmg * 100:.1f}%"))

    multiplier = 1.0
    for zone in zones[1:]:
        multiplier *= zone.value
    return base * multiplier, zones


def calc_daze(
    panel: Panel,
    stun_ratio: float,
    enemy: dict,
) -> tuple[float, list[Zone]]:
    """Daze accumulated by one hit.

    ``stun_ratio`` is the skill's 失衡倍率 in percent (dataset ``stun_ratio / 100``,
    e.g. 1560 -> 15.6). Unlike damage this multiplies **Impact**, and enemy
    stagger resistances are separate from damage resistance.

        daze = ratio x impact x (1 + dazeInc) x (1 - dazeRes) x (1 + dazeTaken)

    Enemy stagger *thresholds* are not in the dataset we ship, so this returns the
    per-hit accumulation only — divide it into a threshold yourself to get a count.
    """
    if not isinstance(stun_ratio, (int, float)) or not math.isfinite(stun_ratio):
        raise ValidationError("stun_ratio", f"{stun_ratio!r} 不是有限数值",
                              "失衡倍率应为非负的百分数，例如 15.6")
    if stun_ratio < 0:
        raise ValidationError("stun_ratio", f"{stun_ratio} 为负数", "失衡倍率不能为负")
    ratio = stun_ratio / 100.0
    base = ratio * panel.impact
    zones = [Zone("base", base, f"{panel.impact:.1f} x {ratio * 100:.1f}% (Impact)")]

    bonus = 1 + panel.daze_inc
    zones.append(Zone("daze_bonus", bonus, f"1 + {panel.daze_inc * 100:.1f}%"))

    res = 1 - float(enemy.get("daze_res", 0.0))
    zones.append(Zone("daze_resistance", res, f"1 - {enemy.get('daze_res', 0.0) * 100:.0f}%"))

    taken = 1 + float(enemy.get("daze_inc", 0.0)) - float(enemy.get("daze_red", 0.0))
    zones.append(Zone("daze_taken", taken, f"1 + {enemy.get('daze_inc', 0.0) * 100:.0f}%"))

    total = base
    for zone in zones[1:]:
        total *= zone.value
    return total, zones


ANOMALY_KINDS = ("anomaly", "disorder")


def calc_anomaly(
    panel: Panel,
    element: str,
    enemy: dict,
    char_level: int = 60,
    kind: str = "anomaly",
    seconds_since_anomaly: float = 0.0,
    dmg_bonus_extra: float = 0.0,
) -> tuple[float, list[Zone]]:
    """Attribute-anomaly or disorder damage for one trigger.

    Composition (frzyc ``common/prep.ts``)::

        anomaly  = mult[element] x ATK
        disorder = (4.5 + max(0, 10 - t) x disorderMult[element]) x ATK
                   -> x shared damage zones -> x DEF zone
                   -> x (1 + anomaly proficiency x 0.01)
                   -> x (1 + (level - 1) / 59)

    Anomaly damage does **not** use the critical zone by default; agents that can
    crit it carry their own ``anom_crit_`` stats, which this engine does not model
    yet — hence no crit multiplier here rather than a silently wrong one.
    """
    if element not in ANOMALY_MULTIPLIERS:
        raise ValidationError("element", f"未知属性 {element!r}",
                              f"可选：{sorted(ANOMALY_MULTIPLIERS)}")
    if kind not in ANOMALY_KINDS:
        raise ValidationError("kind", f"{kind!r} 不是已知类型", f"可选：{ANOMALY_KINDS}")
    for key in ENEMY_REQUIRED:
        if key not in enemy:
            raise ValidationError("enemy", f"缺少字段 {key!r}", "用 ENEMY_PRESETS 或提供 level/defence")

    if kind == "anomaly":
        coefficient = ANOMALY_MULTIPLIERS[element]
        base_note = f"{coefficient:.3f} x {panel.atk:.1f} (ATK)"
    else:
        decay = max(0.0, 10.0 - max(0.0, float(seconds_since_anomaly)))
        coefficient = DISORDER_BASE + decay * DISORDER_TIME_MULTIPLIERS.get(element, 0.0)
        base_note = (f"(4.5 + {decay:.1f} x {DISORDER_TIME_MULTIPLIERS.get(element, 0.0):.3f})"
                     f" x {panel.atk:.1f} (ATK)")

    base = coefficient * panel.atk
    zones = [Zone("base", base, base_note)]

    shared = panel.dmg_bonus + dmg_bonus_extra
    zones.append(Zone("damage_bonus", 1 + shared, f"1 + {shared * 100:.1f}%"))

    defence = float(enemy["defence"])
    factor = DEF_LEVEL_FACTOR[min(int(char_level), len(DEF_LEVEL_FACTOR) - 1)]
    eff_def = max(0.0, defence * (1 - panel.def_ign) * (1 - panel.pen_rate) - panel.pen)
    zones.append(Zone("defence", factor / (eff_def + factor), f"{factor} / ({eff_def:.2f} + {factor})"))

    res = 1 - float(enemy.get("res", 0.0)) + panel.res_ign
    zones.append(Zone("resistance", res, f"1 - ({enemy.get('res', 0.0) * 100:.0f}%) + {panel.res_ign * 100:.0f}%"))

    stun_mult = float(enemy.get("stun", 1.0)) if enemy.get("stunned") else 1.0
    zones.append(Zone("stun_vulnerability", stun_mult,
                      "stunned" if enemy.get("stunned") else "not stunned"))

    prof = 1 + panel.anom_prof_flat * 0.01
    zones.append(Zone("anomaly_proficiency", prof, f"1 + 异常精通 {panel.anom_prof_flat:.0f} x 1%"))

    level_mult = 1 + (char_level - 1) / 59.0
    zones.append(Zone("anomaly_level", level_mult, f"1 + ({char_level} - 1) / 59"))

    total = base
    for zone in zones[1:]:
        total *= zone.value
    return total, zones
