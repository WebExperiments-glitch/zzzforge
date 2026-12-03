"""Build evaluation shared by ``/api/calc`` and ``/api/optimize``.

A *build* is one agent + one W-engine + six drive discs (+ rule flags) folded
into a ``Panel``. Damage is then computed for one skill multiplier against one
enemy, returning the zone breakdown so the UI can show every term.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from zzzforge.constants import (
    ELEMENT_KEY, ELEMENT_ZH, ELEMENTAL_DMG_KEYS, SPECIALTY_KEY, SPECIALTY_ZH,
)
from zzzforge.damage import calc_anomaly, calc_damage, calc_daze, scaling_for_specialty
from zzzforge.dataset import Dataset
from zzzforge.discs import FIXED_POINT_SETS, DiscContext, evaluate_set
from zzzforge.panel import Panel, apply_wengine, character_panel
from .discstats import apply_additions, disc_additions, RARITY
from .enemies import resolve_element_res
from .text import plain, strip_markup

GROUP_ZH = {
    "basic": "普通攻击", "dodge": "闪避", "special": "特殊技",
    "chain": "连携技", "assist": "支援突击",
}


@dataclass
class DiscSpec:
    id: str | None = None
    slot: int = 1
    set: str | None = None
    rarity: str = "S"
    level: int = 15
    main: str | None = None
    main_value: float | None = None   # exact rolled value from a real profile
    subs: list[dict] = field(default_factory=list)

    def normalise(self) -> "DiscSpec":
        self.slot = int(self.slot)
        if self.rarity not in RARITY:
            self.rarity = "S"
        self.level = int(self.level) if self.level else RAR[self.rarity]["max_level"]
        self.level = max(0, min(self.level, RARITY[self.rarity]["max_level"]))
        self.subs = [s for s in (self.subs or []) if s.get("stat")]
        return self


@dataclass
class BuildSpec:
    character: str
    level: int = 60
    wengine: str | None = None
    wengine_level: int = 60
    wengine_phase: int = 1
    discs: list[DiscSpec] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    stacks: int = 1
    set_stacks: dict[str, int] = field(default_factory=dict)
    enemy: dict = field(default_factory=lambda: {"preset": "boss60weak"})
    skill_mv: float = 100.0
    crit_mode: str = "avg"
    extra_dmg_bonus: float = 0.0
    skill_level: int | None = None
    skill_ref: str | None = None
    core_bonus: bool = True
    skill_type: str | None = None
    stun_ratio: float | None = None
    anomaly_element: str | None = None
    disorder_element: str | None = None
    anom_seconds: float = 0.0


def resolve_enums(char: dict) -> tuple[str | None, str | None]:
    raw_element = next(iter((char.get("element_type") or {}).values()), "")
    raw_specialty = next(iter((char.get("weapon_type") or {}).values()), "")
    return ELEMENT_KEY.get(raw_element), SPECIALTY_KEY.get(raw_specialty)


def character_summary(ds: Dataset, char: dict, index_meta: dict | None = None) -> dict:
    element, specialty = resolve_enums(char)
    meta = index_meta or {}
    cid = str(char.get("id"))
    return {
        "id": cid,
        "name": char.get("name") or meta.get("zh") or cid,
        "en": meta.get("en") or char.get("code_name") or cid,
        "zh": meta.get("zh") or char.get("name") or cid,
        "codename": char.get("code_name"),
        "rarity": char.get("rarity"),
        "element": element,
        "element_zh": ELEMENT_ZH.get(element, element) if element else None,
        "specialty": specialty,
        "specialty_zh": SPECIALTY_ZH.get(specialty) if specialty else None,
        "camp": char.get("camp"),
        "icon": char.get("icon") or meta.get("icon"),
        "weapon_type": char.get("weapon_type"),
        "hit_type": char.get("hit_type"),
    }


def weapon_summary(weapon: dict, index_meta: dict | None = None) -> dict:
    meta = index_meta or {}
    base = weapon.get("base_property") or {}
    sub = weapon.get("rand_property") or {}
    wid = str(weapon.get("id"))
    levels = weapon.get("level") or {}
    top = levels[max(levels, key=lambda k: int(k))] if levels else {}
    rate, rate2 = float(top.get("rate") or 10000) / 10000, float(top.get("rate2") or 10000) / 10000
    return {
        "id": wid,
        "name": weapon.get("name") or meta.get("zh") or wid,
        "en": meta.get("en") or wid,
        "zh": meta.get("zh") or weapon.get("name") or wid,
        "rarity": weapon.get("rarity"),
        "icon": weapon.get("icon") or meta.get("icon"),
        "specialty": next(iter((weapon.get("weapon_type") or {}).values()), None),
        "base_atk": base.get("value"),
        "base_atk_max": round((base.get("value") or 0) * rate, 1),
        "max_level": max((int(k) for k in levels), default=60),
        "sub_stat": sub.get("name"),
        "sub_value": sub.get("value"),
        "sub_value_max": round((sub.get("value") or 0) * rate2, 1),
        "sub_format": sub.get("format"),
        "desc": plain(weapon.get("desc")),
    }


# ---------------------------------------------------------------- skills -----
def skill_table(char: dict) -> list[dict]:
    """Flatten ``char['skill']`` into a pickable list of damage parameters.

    ``damage_percentage`` is stored in hundredths of a percent (3120 == 31.2%),
    matching the in-game wiki. ``mv`` is returned in the engine's percent units
    (31.2 == 31.2%).
    """
    names: dict[str, str] = {}
    for container in (char.get("skill_list") or []):
        if isinstance(container, dict):
            for sid, meta in container.items():
                if isinstance(meta, dict) and meta.get("name"):
                    names[str(sid)] = meta["name"]

    out: list[dict] = []
    for group, items in (char.get("skill") or {}).items():
        lists = list(items.values()) if isinstance(items, dict) else [items]
        for lst in lists:
            if not isinstance(lst, list):
                continue
            for item in lst:
                plist = item.get("param") if isinstance(item, dict) else None
                if not isinstance(plist, list):
                    continue
                for p in plist:
                    params = p.get("param") if isinstance(p, dict) else None
                    if not isinstance(params, dict):
                        continue
                    for sid, values in params.items():
                        if not isinstance(values, dict) or "damage_percentage" not in values:
                            continue
                        mv = values.get("damage_percentage", 0) / 100.0
                        growth = values.get("damage_percentage_growth", 0) / 100.0
                        out.append({
                            "group": group,
                            "group_zh": GROUP_ZH.get(group, group),
                            "label": plain(p.get("name")) or plain(item.get("name")) or "伤害倍率",
                            "skill_id": str(sid),
                            "skill_name": names.get(str(sid)),
                            "mv": mv,
                            "growth": growth,
                            "daze_mv": values.get("stun_ratio", 0) / 100.0,
                            "daze_growth": values.get("stun_ratio_growth", 0) / 100.0,
                        })
    return out


def mv_at_level(entry: dict, level: int) -> float:
    return entry["mv"] + entry["growth"] * (max(1, int(level)) - 1)


# ---------------------------------------------------------------- build ------
@dataclass
class BuildResult:
    panel: Panel
    set_counts: dict[str, int]
    set_blocks: list[dict]
    char: dict
    summary: dict
    wengine: dict | None
    wengine_summary: dict | None
    element: str | None
    specialty: str | None
    flags: list[str]


def _set_block(ds: Dataset, key: str, count: int, touched: list[str]) -> dict:
    rules = ds.disc_sets()
    src = rules.get(key, {})
    return {
        "key": key,
        "name": src.get("name"),
        "count": count,
        "set2": {"active": count >= 2, "text": strip_markup((src.get("set2") or {}).get("raw"))},
        "set4": {"active": count >= 4, "text": strip_markup((src.get("set4") or {}).get("raw"))},
        "requires_fixed_point": key in FIXED_POINT_SETS,
        "max_stacks": (src.get("set4") or {}).get("maxStacks", 1),
        "touched": touched,
    }


def build_panel(ds: Dataset, spec: BuildSpec) -> BuildResult:
    char = ds.character(spec.character)
    element, specialty = resolve_enums(char)
    # The core-skill bonus lives in the engine now, so both this service and the
    # CLI produce the same panel. Re-deriving it here is what caused the two
    # implementations to disagree on units (600 read as +600 HP, not +6%).
    panel = character_panel(char, int(spec.level), core=spec.core_bonus)

    wengine = None
    wengine_summary = None
    if spec.wengine:
        wengine = ds.weapon(spec.wengine)
        apply_wengine(panel, wengine, int(spec.wengine_level), int(spec.wengine_phase))
        wengine_summary = weapon_summary(wengine, ds.index("weapon").get(str(wengine.get("id"))))

    discs = [d.normalise() for d in (spec.discs or [])]
    for disc in discs:
        apply_additions(panel, disc_additions({"rarity": disc.rarity, "level": disc.level,
                                               "main": disc.main, "main_value": disc.main_value,
                                               "subs": disc.subs}))

    counts = Counter(d.set for d in discs if d.set)
    rules = ds.disc_sets()
    flags = {f: True for f in (spec.flags or [])}
    blocks: list[dict] = []
    # Non-fixed-point sets first so their 2pc stats are visible to threshold sets.
    ordered = sorted(counts.items(), key=lambda kv: kv[0] in FIXED_POINT_SETS)
    for key, count in ordered:
        if key not in rules:
            continue
        ctx = DiscContext(specialty=specialty, flags=flags,
                          stacks=int(spec.set_stacks.get(key, spec.stacks or 1)))
        touched = evaluate_set(panel, key, count, rules, ctx)
        blocks.append(_set_block(ds, key, count, touched))

    return BuildResult(
        panel=panel, set_counts=dict(counts), set_blocks=blocks, char=char,
        summary=character_summary(ds, char, ds.index("character").get(str(char.get("id")))),
        wengine=wengine, wengine_summary=wengine_summary,
        element=element, specialty=specialty, flags=sorted(flags),
    )


def panel_json(panel: Panel) -> dict:
    def r(v: float, d: int = 4) -> float:
        return round(float(v), d)

    elemental = {k: v for k, v in panel.extra.items() if k.endswith("_dmg_") and isinstance(v, (int, float))}
    return {
        "base_atk": r(panel.base_atk), "char_base_atk": r(panel.char_base_atk),
        "wengine_base_atk": r(panel.wengine_base_atk), "atk_pct": r(panel.atk_pct, 6),
        "atk_flat": r(panel.atk_flat), "atk": r(panel.atk),
        "hp_base": r(panel.hp_base), "hp_pct": r(panel.hp_pct, 6), "hp_flat": r(panel.hp_flat),
        "hp": r(panel.hp),
        "def_base": r(panel.def_base), "def_pct": r(panel.def_pct, 6), "def_flat": r(panel.def_flat),
        "defence": r(panel.defence),
        "impact": r(panel.impact), "impact_pct": r(panel.impact_pct, 6), "impact_flat": r(panel.impact_flat),
        "crit": r(panel.crit, 6), "crit_dmg": r(panel.crit_dmg, 6),
        "pen_rate": r(panel.pen_rate, 6), "pen": r(panel.pen),
        "anom_mas": r(panel.anom_mas), "anom_prof": r(panel.anom_prof),
        "ener_regen": r(panel.ener_regen),
        "dmg_bonus": r(panel.dmg_bonus, 6), "elemental_dmg": {k: r(v, 6) for k, v in elemental.items()},
        "def_ign": r(panel.def_ign, 6), "res_ign": r(panel.res_ign, 6),
        "daze_inc": r(panel.daze_inc, 6), "sheer_dmg": r(panel.sheer_dmg, 6),
    }


def damage_json(result: BuildResult, spec: BuildSpec, enemy: dict) -> dict:
    element = result.element
    element_key = f"{element}_dmg_" if element and (element in ELEMENTAL_DMG_KEYS or element in ("frost", "lumiflux")) else None
    target = dict(enemy)
    target["res"] = resolve_element_res(enemy, element)
    # 锋御 (Armorer) multiplies DEF, everyone else multiplies ATK.
    scaling = scaling_for_specialty(result.specialty)
    # 锋御 deals 锐化伤害 exclusively; its crit rolls against sharp_crit_dmg.
    damage_type = "sharp" if result.panel.sharp_crit_dmg > 0 else "standard"
    final, zones = calc_damage(
        result.panel, float(spec.skill_mv), target, spec.crit_mode or "avg",
        float(spec.extra_dmg_bonus or 0.0), element_key, scaling, damage_type,
        spec.skill_type,
    )
    daze_block = None
    if spec.stun_ratio:
        daze_value, daze_zones = calc_daze(result.panel, float(spec.stun_ratio), target)
        daze_block = {
            "stun_ratio": spec.stun_ratio,
            "value": round(daze_value, 2),
            "zones": [{"name": z.name, "value": round(z.value, 6), "detail": z.detail}
                      for z in daze_zones],
        }

    anomaly_block = None
    for kind, element_key_name in (("anomaly", "anomaly_element"),
                                   ("disorder", "disorder_element")):
        element_value = getattr(spec, element_key_name, None)
        if not element_value:
            continue
        try:
            value, anom_zones = calc_anomaly(
                result.panel, element_value, target, int(spec.level), kind,
                float(spec.anom_seconds or 0.0), float(spec.extra_dmg_bonus or 0.0),
            )
        except Exception:  # noqa: BLE001 - surfaced as null rather than a 500
            continue
        anomaly_block = anomaly_block or {}
        anomaly_block[kind] = {
            "element": element_value,
            "value": round(value, 2),
            "zones": [{"name": z.name, "value": round(z.value, 6), "detail": z.detail}
                      for z in anom_zones],
        }

    return {
        "daze": daze_block,
        "anomaly": anomaly_block,
        "enemy": {**target, "res_table": enemy.get("res") if isinstance(enemy.get("res"), dict) else None},
        "skill_mv": spec.skill_mv,
        "crit_mode": spec.crit_mode,
        "scaling": scaling,
        "damage_type": damage_type,
        "skill_type": spec.skill_type,
        "sharp_crit_dmg": round(result.panel.sharp_crit_dmg, 4),
        "scaled_stat": round(result.panel.defence if scaling == "def" else result.panel.atk, 1),
        "damage": round(final, 2),
        "zones": [{"name": z.name, "value": round(z.value, 6), "detail": z.detail} for z in zones],
    }


def compute(ds: Dataset, spec: BuildSpec, enemy: dict) -> dict:
    result = build_panel(ds, spec)
    out = {
        "character": result.summary,
        "level": int(spec.level),
        "wengine": result.wengine_summary,
        "wengine_level": spec.wengine_level if spec.wengine else None,
        "wengine_phase": spec.wengine_phase if spec.wengine else None,
        "discs": [{"id": d.id, "slot": d.slot, "set": d.set, "rarity": d.rarity, "level": d.level,
                   "main": d.main, "subs": d.subs} for d in spec.discs],
        "set_counts": result.set_counts,
        "sets": result.set_blocks,
        "flags": result.flags,
        "panel": panel_json(result.panel),
    }
    out.update(damage_json(result, spec, enemy))
    return out
