"""Character / W-engine panel construction.

The panel is kept as *additive components* (base, percent, flat) rather than a
single number, because the optimizer has to re-evaluate thousands of
substat combinations. Mutating a float in place would compound percentage
bonuses incorrectly the moment two sources of the same stat appear.

Panel formula (verified against 62/62 agents at Lv60, deviation 0):

    stat(L) = base + growth * (L - 1) + promotion[L]

where ``growth`` and the promotion rows are stored as fixed-point integers in
the dataset and divided by 1e4 on read.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .constants import WENGINE_ASC_ATK, WENGINE_ASC_SECOND
from .errors import ValidationError


@dataclass
class Panel:
    """Mutable accumulator for every stat the damage formula can consume."""

    # --- flat bases -------------------------------------------------
    char_base_atk: float = 0.0
    wengine_base_atk: float = 0.0
    hp_base: float = 0.0
    def_base: float = 0.0
    impact_base: float = 0.0
    anom_mas_base: float = 0.0
    anom_prof_base: float = 0.0
    ener_regen_base: float = 0.0

    # --- percentage modifiers --------------------------------------
    atk_pct: float = 0.0
    hp_pct: float = 0.0
    def_pct: float = 0.0
    impact_pct: float = 0.0
    anom_mas_pct: float = 0.0
    ener_regen_pct: float = 0.0

    # --- flat modifiers --------------------------------------------
    atk_flat: float = 0.0
    hp_flat: float = 0.0
    def_flat: float = 0.0
    impact_flat: float = 0.0
    anom_mas_flat: float = 0.0
    anom_prof_flat: float = 0.0

    # --- additive combat stats -------------------------------------
    crit: float = 0.05
    crit_dmg: float = 0.5
    # Sharp (锐化) damage crits off a separate stat; only 锋御 agents have it.
    # 0.0 means the agent deals standard damage.
    sharp_crit_dmg: float = 0.00
    pen_rate: float = 0.0
    pen: float = 0.0
    dmg_bonus: float = 0.0
    daze_inc: float = 0.0
    sheer_dmg: float = 0.0
    def_ign: float = 0.0
    res_ign: float = 0.0

    # --- elemental / skill-type damage bonuses and bookkeeping ------
    extra: dict = field(default_factory=dict)

    # -- derived -----------------------------------------------------
    @property
    def base_atk(self) -> float:
        return self.char_base_atk + self.wengine_base_atk

    @property
    def atk(self) -> float:
        return self.base_atk * (1.0 + self.atk_pct) + self.atk_flat

    @property
    def hp(self) -> float:
        return self.hp_base * (1.0 + self.hp_pct) + self.hp_flat

    @property
    def defence(self) -> float:
        return self.def_base * (1.0 + self.def_pct) + self.def_flat

    @property
    def impact(self) -> float:
        return self.impact_base * (1.0 + self.impact_pct) + self.impact_flat

    @property
    def anom_mas(self) -> float:
        return self.anom_mas_base * (1.0 + self.anom_mas_pct) + self.anom_mas_flat

    @property
    def anom_prof(self) -> float:
        return self.anom_prof_base + self.anom_prof_flat

    @property
    def ener_regen(self) -> float:
        return self.ener_regen_base * (1.0 + self.ener_regen_pct)

    # -- generic stat sink -------------------------------------------
    def add(self, stat: str, value: float, unit: str = "pct") -> None:
        """Apply one stat modifier.

        ``unit="pct"`` means a fraction (0.09 == +9%). ``unit="points"`` means
        an absolute number of points, used by anomaly mastery/damage stats.
        Unknown keys are kept in ``extra`` so nothing is silently dropped.
        """
        points = unit == "points"
        if stat == "atk_":
            self.atk_pct += value
        elif stat == "hp_":
            self.hp_pct += value
        elif stat == "def_":
            self.def_pct += value
        elif stat == "impact_":
            self.impact_pct += value
        elif stat == "impact":
            self.impact_pct += value
        elif stat == "anomMas_":
            self.anom_mas_pct += value
        elif stat == "anomMas":
            if points:
                self.anom_mas_flat += value
            else:
                self.anom_mas_pct += value
        elif stat == "anomProf":
            self.anom_prof_flat += value if points else 0.0
        elif stat == "crit_":
            self.crit += value
        elif stat == "crit_dmg_":
            self.crit_dmg += value
        elif stat == "pen_":
            self.pen_rate += value
        elif stat == "pen":
            self.pen += value
        elif stat == "enerRegen":
            self.ener_regen_pct += value
        elif stat == "dmg_":
            self.dmg_bonus += value
        elif stat == "dazeInc_":
            self.daze_inc += value
        elif stat == "sheer_dmg_":
            self.sheer_dmg += value
        elif stat == "def_ign_":
            self.def_ign += value
        elif stat == "res_ign_":
            self.res_ign += value
        else:
            self.extra[stat] = self.extra.get(stat, 0.0) + value


def _promotion_row(char: dict, level: int) -> dict:
    rows = char.get("level") or {}
    if not rows:
        return {}
    for key in sorted(rows, key=int):
        row = rows[key]
        lo, hi = row["level_min"], row["level_max"]
        if lo < level <= hi or (level == 1 and lo == 0):
            return row
    return rows[max(rows, key=int)]


CHARACTER_LEVEL_RANGE = (1, 60)
WENGINE_LEVEL_RANGE = (1, 60)
REFINEMENT_RANGE = (1, 5)


def _check_range(field: str, value, low: int, high: int, hint: str) -> int:
    """Reject out-of-range integers instead of silently computing nonsense."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(field, f"{value!r} 不是整数", hint)
    if value != int(value):
        raise ValidationError(field, f"{value!r} 不是整数", hint)
    value = int(value)
    if not low <= value <= high:
        raise ValidationError(field, f"{value} 超出范围 {low}-{high}", hint)
    return value


def character_panel(char: dict, level: int = 60, core: bool = True) -> Panel:
    """Build the bare panel for one agent at a given level.

    ``core=True`` folds in the core-skill (核心技) stat bonus, which is what the
    in-game agent screen reports. Pass ``core=False`` to get the unadorned
    growth numbers (584 rather than 659 for Anby at Lv60).
    """
    level = _check_range("level", level, *CHARACTER_LEVEL_RANGE, "角色等级 1-60")
    stats = char["stats"]
    row = _promotion_row(char, level)

    def growth(key: str) -> float:
        return stats.get(key, 0) / 10000.0

    p = Panel()
    steps = level - 1
    p.char_base_atk = stats.get("attack", 0) + growth("attack_growth") * steps + row.get("attack", 0)
    p.hp_base = stats.get("hp_max", 0) + growth("hp_growth") * steps + row.get("hp_max", 0)
    p.def_base = stats.get("defence", 0) + growth("defence_growth") * steps + row.get("defence", 0)
    p.impact_base = stats.get("break_stun", 0)
    p.anom_mas_base = stats.get("element_abnormal_power", 0)
    p.anom_prof_base = stats.get("element_mystery", 0)
    p.ener_regen_base = stats.get("sp_recover", 0) / 100.0

    p.crit = stats.get("crit", 500) / 10000.0
    p.crit_dmg = stats.get("crit_damage", 5000) / 10000.0
    p.sharp_crit_dmg = stats.get("sharp_critical_damage", 0) / 10000.0
    p.pen_rate = stats.get("pen_rate", 0) / 10000.0
    p.pen = stats.get("pen_delta", 0) / 10000.0

    if core:
        for attr, value in core_bonus_additions(char, level).items():
            setattr(p, attr, getattr(p, attr) + value)
    return p


# ---------------------------------------------------------------- core skill --
# ``extra_level`` holds one entry per core-skill tier. Each tier repeats the
# *cumulative* value for its level band, so the tier whose ``max_level`` first
# reaches the requested level is the right one — not a sum over tiers.
#
# Unit handling is driven by the record's own ``format`` string:
#   contains "%"  -> fixed point, divide by 10000   (600 -> 6%)
#   能量自动回复     -> divide by 100                 (12 -> +0.12 regen)
#   otherwise     -> already display units          (18 -> +18 Impact)
_CORE_PCT = {
    "生命值": "hp_pct",
    "攻击力": "atk_pct",
    "防御力": "def_pct",
    "暴击率": "crit",
    "暴击伤害": "crit_dmg",
    "穿透率": "pen_rate",
    "异常掌控": "anom_mas_pct",
}
_CORE_FLAT = {
    "基础攻击力": "char_base_atk",
    "冲击力": "impact_flat",
    "异常掌控": "anom_mas_flat",
    "异常精通": "anom_prof_flat",
    "生命值": "hp_flat",
    "攻击力": "atk_flat",
    "防御力": "def_flat",
}
_CORE_PER_100 = {"基础能量自动回复": "ener_regen_base"}


def core_bonus_additions(char: dict, level: int) -> dict[str, float]:
    """Panel additions granted by the agent's core skill at ``level``."""
    tiers = char.get("extra_level") or {}
    if not tiers:
        return {}

    chosen = None
    for key in sorted(tiers, key=lambda k: int(k)):
        tier = tiers[key] or {}
        if int(tier.get("max_level") or 0) >= int(level):
            chosen = tier
            break
    if not chosen:
        return {}

    out: dict[str, float] = {}
    for item in (chosen.get("extra") or {}).values():
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        fmt = item.get("format") or ""
        raw = float(item.get("value") or 0)
        if not raw:
            continue

        if name in _CORE_PER_100:
            target, value = _CORE_PER_100[name], raw / 100.0
        elif "%" in fmt:
            target = _CORE_PCT.get(name)
            value = raw / 10000.0
        else:
            target = _CORE_FLAT.get(name)
            value = raw
        if target is None:
            continue
        out[target] = out.get(target, 0.0) + value
    return out


# Localised W-engine sub-stat name -> Panel attribute that accumulates it.
# Percentage-vs-flat is decided by the record's own `format` field, not here.
_WENGINE_STATS: dict[str, str] = {
    "基础攻击力": "wengine_base_atk",
    "攻击力": "atk_pct",
    "攻击力百分比": "atk_pct",
    "生命值": "hp_pct",
    "生命值百分比": "hp_pct",
    "防御力": "def_pct",
    "防御力百分比": "def_pct",
    "暴击率": "crit",
    "暴击伤害": "crit_dmg",
    "穿透率": "pen_rate",
    "穿透值": "pen",
    "冲击力": "impact_flat",
    "异常掌控": "anom_mas_flat",
    "异常精通": "anom_prof_flat",
    "能量自动回复": "ener_regen_base",
}


_TALENTS: dict[str, dict] | None = None


def load_wengine_talents() -> dict[str, dict]:
    """Unconditional W-engine passives, transcribed from the R1-R5 text.

    Conditional halves are deliberately absent; see ``unmodeled`` on each entry.
    """
    global _TALENTS
    if _TALENTS is None:
        path = Path(__file__).parent / "data" / "wengine-talents.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        from .validate import validate_wengine_talents
        _TALENTS = validate_wengine_talents(doc, "wengine-talents.json")
    return _TALENTS


def _add_stat(panel: Panel, stat: str, value: float) -> None:
    # Talent data already uses Panel field names, so a direct attribute write
    # keeps flat impact / energy-regen out of the percent buckets that
    # Panel.add() would put them in.
    if hasattr(panel, stat):
        setattr(panel, stat, getattr(panel, stat) + value)
    else:
        panel.extra[stat] = panel.extra.get(stat, 0.0) + value


def apply_wengine_talents(panel: Panel, wengine_id, refinement: int = 1,
                          flags=(), stacks: int | None = None) -> list[str]:
    """Apply one W-engine's passive to the panel.

    Unconditional effects always apply. Conditional blocks follow the declarative
    ``when`` field:

    ``always``        unconditional
    ``stacks``        active while stacks > 0; ``perStack`` effects scale by it
    ``stack_at:N``    activates once the stack counter reaches N
    ``flag:<name>``   only when the caller declares that flag

    ``stacks`` defaults to the engine's declared cap (max stacks), which is the
    usual assumption when comparing builds; pass an explicit number to be
    conservative. Returns the stat keys touched, so "no passive" is
    distinguishable from "passive we do not model".
    """
    entry = load_wengine_talents().get(str(wengine_id))
    if not entry:
        return []
    index = max(0, min(4, int(refinement or 1) - 1))
    touched: list[str] = []

    def apply_effect(effect: dict, scale: float) -> None:
        values = effect.get("values") or []
        if index >= len(values) or values[index] is None:
            return
        raw = values[index]
        value = (raw / 100.0 if effect.get("unit") == "pct" else float(raw)) * scale
        _add_stat(panel, effect["stat"], value)
        touched.append(effect["stat"])

    for effect in entry.get("effects") or []:
        apply_effect(effect, 1.0)

    cap = int(entry.get("stacks") or 1)
    current = cap if stacks is None else max(0, min(int(stacks), cap))
    flag_set = set(flags or ())
    for block in entry.get("conditional") or []:
        kind = str(block.get("when") or "")
        scale = 1.0
        if kind == "always":
            pass
        elif kind == "stacks":
            if current <= 0:
                continue
        elif kind.startswith("stack_at:"):
            if current < int(kind.split(":", 1)[1]):
                continue
        elif kind.startswith("flag:"):
            if kind.split(":", 1)[1] not in flag_set:
                continue
        else:
            continue
        for effect in block.get("effects") or []:
            apply_effect(effect, current if effect.get("perStack") else scale)

    if touched:
        panel.extra["wengine_stacks"] = float(current)
    return touched


def apply_wengine(panel: Panel, wengine: dict, level: int = 60, refinement: int = 1,
                  talents: bool = True, flags=(), stacks: int | None = None) -> None:
    """Fold one W-engine into the panel.

    ``refinement`` (1-5) scales both the secondary stat and the passive. Set
    ``talents=False`` to get the pre-passive behaviour (useful for comparing).
    """
    level = _check_range("level", level, *WENGINE_LEVEL_RANGE, "音擎等级 1-60")
    refinement = _check_range("refinement", refinement, *REFINEMENT_RANGE, "精炼 1-5")
    if stacks is not None:
        if isinstance(stacks, bool) or not isinstance(stacks, (int, float)) or stacks != int(stacks):
            raise ValidationError("stacks", f"{stacks!r} 不是整数", "层数应为整数")
        if stacks < 0:
            raise ValidationError("stacks", f"{stacks} 为负数", "层数不能为负")

    levels = wengine.get("level") or {}
    rate = levels.get(str(level), {}).get("rate", levels.get("60", {}).get("rate", 94090))
    ascension = max(0, min(5, level // 10))

    base_prop = wengine.get("base_property") or {}
    if base_prop.get("name") == "基础攻击力":
        panel.wengine_base_atk += base_prop.get("value", 0) * (
            1 + rate / 10000.0 + WENGINE_ASC_ATK * ascension
        )

    sub = wengine.get("rand_property") or {}
    name = (sub.get("name2") or sub.get("name") or "").strip()
    raw = sub.get("value", 0)
    is_percent = "%" in (sub.get("format") or "")
    value = (raw / 10000.0 if is_percent else float(raw)) * (1 + WENGINE_ASC_SECOND * ascension)

    attr = _WENGINE_STATS.get(name)
    if attr is None:
        if name:
            panel.extra[name] = panel.extra.get(name, 0.0) + value
    else:
        setattr(panel, attr, getattr(panel, attr) + value)

    if talents:
        touched = apply_wengine_talents(panel, wengine.get("id"), refinement, flags, stacks)
        if touched:
            panel.extra["wengine_talent_applied"] = len(touched)

    panel.extra["wengine_refinement"] = refinement
