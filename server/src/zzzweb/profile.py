"""Player profiles by UID.

Data comes from Enka.Network's public ZZZ endpoint. It returns raw ids and
numbers only — no names, no icons, no set identity for individual discs — so
everything user-facing is resolved against our own dataset instead of a second
third-party store.

Two encoding details were established by inspecting a live profile, and both
differ from what the field names suggest:

* **Main stats**: ``PropertyValue`` is the value at +0, not at the disc's current
  level. The real value is ``pv * (1 + 3 * level / max_level)`` (550 HP at +0
  becomes 2200 at +15).
* **Sub stats**: ``PropertyValue`` is the value of *one* roll and
  ``PropertyLevel`` is how many rolls landed there, so the total is
  ``pv * rolls``. Crit DMG reads 480 whether it rolled twice or four times.

Getting either backwards produces numbers that look plausible but are wrong by
up to 4x, which is why they are asserted in the tests.
"""

from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass
from math import floor
from pathlib import Path

from zzzforge.constants import ELEMENT_KEY, ELEMENT_ZH, ENEMY_PRESETS, SPECIALTY_KEY, SPECIALTY_ZH
from zzzforge.damage import calc_damage
from zzzforge.dataset import Dataset

from .build import BuildSpec, DiscSpec, build_panel
from .official import evaluate
from .assets import basename

ENKA_URL = "https://enka.network/api/zzz/uid/{uid}"
USER_AGENT = "zzzforge/0.2 (+https://github.com/WebExperiments-glitch/zzzforge)"
CACHE_SECONDS = 300

# Property-id family (first three digits) -> canonical stat key.
# Keys use the same naming as ``discstats.stat_target`` so the values can be fed
# straight into the disc pipeline without a second translation table.
_FAMILY: dict[str, tuple[str, str]] = {
    "111": ("hp", "flat"), "121": ("atk", "flat"), "131": ("def", "flat"),
    "122": ("impact_", "ratio"),
    "201": ("crit_", "ratio"), "211": ("crit_dmg_", "ratio"),
    "231": ("pen_", "ratio"), "232": ("pen", "flat"),
    "312": ("anomProf", "point"), "314": ("anomMas_", "ratio"),
    "305": ("enerRegen_", "ratio"),
    "315": ("physical_dmg_", "ratio"), "316": ("fire_dmg_", "ratio"),
    "317": ("ice_dmg_", "ratio"), "318": ("electric_dmg_", "ratio"),
    "319": ("ether_dmg_", "ratio"), "323": ("wind_dmg_", "ratio"),
}

_PERCENT_VARIANTS = {"02", "04"}

RARITY_BY_INT = {4: "S", 3: "A", 2: "B"}


def decode_property(prop_id: int, value: int) -> tuple[str, float] | None:
    """Turn one (property id, raw value) pair into ``(disc stat key, value)``.

    Returns ``None`` for anything the disc pipeline does not model, rather than
    guessing — a silently mis-scaled stat is worse than a missing one.
    """
    family = _FAMILY.get(str(prop_id)[:3])
    if not family:
        return None
    name, kind = family
    suffix = str(prop_id)[3:]

    if kind == "ratio":
        return name, value / 10000.0
    if kind == "point":
        return name, float(value)

    # hp / atk / def: numeric suffix decides flat vs percentage
    if suffix in _PERCENT_VARIANTS:
        return f"{name}_", value / 10000.0
    return name, float(value)


@dataclass
class FetchResult:
    payload: dict
    fetched_at: float


_CACHE: dict[str, FetchResult] = {}


def fetch(uid: str, force: bool = False) -> FetchResult:
    """GET a profile, cached briefly so refreshing a page does not re-hit Enka."""
    uid = str(uid).strip()
    if not uid.isdigit() or not (8 <= len(uid) <= 10):
        raise ValueError("UID 应为 8-10 位数字")

    hit = _CACHE.get(uid)
    if hit and not force and time.time() - hit.fetched_at < CACHE_SECONDS:
        return hit

    req = urllib.request.Request(ENKA_URL.format(uid=uid), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    result = FetchResult(payload=payload, fetched_at=time.time())
    _CACHE[uid] = result
    return result


def load_disc_store(data_dir: Path) -> dict[int, dict]:
    """piece id -> ``{SuitId, Rarity}``.

    Downloaded once into ``data/enka-store/equipments.json``. If it is missing we
    fall back to the arithmetic pattern (piece // 100 * 100), which holds for the
    whole 3.x range but is a guess rather than a fact.
    """
    path = Path(data_dir).parent / "enka-store" / "equipments.json"
    if path.is_file():
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            return {int(k): v for k, v in (doc.get("Items") or {}).items()}
        except Exception:  # noqa: BLE001 - fall through to the heuristic
            pass
    return {}


def _disc_meta(store: dict[int, dict], piece_id: int) -> tuple[str, str]:
    meta = store.get(piece_id)
    if meta:
        return str(meta.get("SuitId")), RARITY_BY_INT.get(meta.get("Rarity"), "S")
    return str(piece_id // 100 * 100), "S"


def _main_value(raw: dict, level: int, max_level: int) -> tuple[str, float] | None:
    decoded = decode_property(int(raw.get("PropertyId", 0)), int(raw.get("PropertyValue", 0)))
    if not decoded:
        return None
    name, value = decoded
    scaled = value * (1 + 3 * min(level, max_level) / max_level)
    return name, scaled


_MAX_LEVEL = {"S": 15, "A": 12, "B": 9}


def normalise_disc(ds: Dataset, store: dict[int, dict], entry: dict) -> dict | None:
    eq = entry.get("Equipment") or {}
    if not eq.get("Id"):
        return None
    slot = int(entry.get("Slot") or 0)
    set_id, rarity = _disc_meta(store, int(eq["Id"]))
    level = int(eq.get("Level") or 0)
    max_level = _MAX_LEVEL.get(rarity, 15)

    set_meta = ds.index("equipment").get(set_id) or {}
    rule = ds.disc_sets().get(_set_key_for(ds, set_id)) or {}

    main_raw = (eq.get("MainPropertyList") or [{}])[0]
    main = _main_value(main_raw, level, max_level)

    subs = []
    for sub in eq.get("RandomPropertyList") or []:
        decoded = decode_property(int(sub.get("PropertyId", 0)), int(sub.get("PropertyValue", 0)))
        if not decoded:
            continue
        name, per_roll = decoded
        rolls = max(1, int(sub.get("PropertyLevel") or 1))
        subs.append({
            "stat": name, "value": per_roll * rolls, "per_roll": per_roll, "rolls": rolls,
            "property_id": int(sub.get("PropertyId") or 0),
        })

    return {
        "slot": slot,
        "uid": eq.get("Uid"),
        "set_id": set_id,
        "set_key": rule.get("key"),
        "set_name": rule.get("name") or set_meta.get("zh"),
        "set_icon": basename(set_meta.get("icon")),
        "rarity": rarity,
        "level": level,
        "main": ({"stat": main[0], "value": main[1],
                  "property_id": int(main_raw.get("PropertyId") or 0)} if main else None),
        "subs": subs,
        "locked": bool(eq.get("IsLocked")),
        "trash": bool(eq.get("IsTrash")),
    }


def _set_key_for(ds: Dataset, set_id: str) -> str:
    for key, rule in ds.disc_sets().items():
        if str(rule.get("id")) == str(set_id):
            return key
    return ""


def normalise(ds: Dataset, payload: dict, store: dict[int, dict]) -> dict:
    info = (payload.get("PlayerInfo") or {})
    social = (info.get("SocialDetail") or {})
    profile = (social.get("ProfileDetail") or {})
    avatars = ((info.get("ShowcaseDetail") or {}).get("AvatarList") or [])

    agents = []
    for av in avatars:
        agent_id = str(av.get("Id"))
        try:
            char = ds.character(agent_id)
        except Exception:  # noqa: BLE001 - unknown agent, show what we have
            char = {}

        raw_element = next(iter((char.get("element_type") or {}).values()), "")
        raw_specialty = next(iter((char.get("weapon_type") or {}).values()), "")
        element = ELEMENT_KEY.get(raw_element)
        specialty = SPECIALTY_KEY.get(raw_specialty)
        index_meta = ds.index("character").get(agent_id) or {}

        discs = [d for d in (normalise_disc(ds, store, e) for e in (av.get("EquippedList") or [])) if d]
        counts: dict[str, int] = {}
        for d in discs:
            if d["set_key"]:
                counts[d["set_key"]] = counts.get(d["set_key"], 0) + 1

        weapon_raw = av.get("Weapon") or {}
        weapon = None
        if weapon_raw.get("Id"):
            w_id = str(weapon_raw["Id"])
            try:
                w = ds.weapon(w_id)
                w_meta = ds.index("weapon").get(w_id) or {}
                weapon = {
                    "id": w_id,
                    "name": w.get("name") or w_meta.get("zh"),
                    "level": int(weapon_raw.get("Level") or 60),
                    "refine": int(weapon_raw.get("UpgradeLevel") or 1),
                    "image": basename(w.get("icon") or w_meta.get("icon")),
                }
            except Exception:  # noqa: BLE001
                weapon = {"id": w_id, "name": None, "level": weapon_raw.get("Level"),
                          "refine": weapon_raw.get("UpgradeLevel"), "image": None}

        agent = {
            "id": agent_id,
            "name": char.get("name") or index_meta.get("zh"),
            "en": index_meta.get("en"),
            "rarity": char.get("rarity"),
            "element": element,
            "element_zh": ELEMENT_ZH.get(element) if element else None,
            "specialty": specialty,
            "specialty_zh": SPECIALTY_ZH.get(specialty) if specialty else None,
            "image": basename(char.get("icon") or index_meta.get("icon")),
            "level": int(av.get("Level") or 0),
            "talent": int(av.get("TalentLevel") or 0),
            "core": int(av.get("CoreSkillEnhancement") or 0),
            "weapon": weapon,
            "discs": discs,
            "set_counts": counts,
            "hidden": bool(av.get("IsHidden")),
            "fairy": char.get("fairy_recommend") or {},
        }
        agent["panel"] = _panel(ds, agent, av)
        # Enka exposes no mindscape or signature-weapon id, so only the three
        # build dimensions are graded. Reporting them is still useful; grading the
        # missing halves as zero would be a lie.
        try:
            agent["build"] = evaluate(ds, agent, parts=("set", "main", "subs"))
        except Exception:  # noqa: BLE001 - never fail a profile over scoring
            agent["build"] = None
        agents.append(agent)

    return {
        "uid": str(payload.get("uid") or ""),
        "region": payload.get("region"),
        "nickname": profile.get("Nickname"),
        "level": profile.get("Level"),
        "avatar_id": profile.get("AvatarId"),
        "agents": agents,
        "counts": {"agents": len(agents)},
    }


def _disc_specs(agent: dict) -> list[DiscSpec]:
    """Turn a normalised agent into DiscSpecs carrying the profile's real values."""
    out = []
    for d in agent["discs"]:
        out.append(DiscSpec(
            slot=d["slot"],
            set=d["set_key"],
            rarity=d["rarity"],
            level=d["level"],
            main=(d["main"] or {}).get("stat"),
            main_value=(d["main"] or {}).get("value"),
            subs=[{"stat": sub["stat"], "value": sub["value"], "rolls": sub["rolls"]}
                  for sub in d["subs"]],
        ).normalise())
    return out


def _build_spec(agent: dict, skill_level: int | None = None) -> BuildSpec:
    weapon = agent.get("weapon") or {}
    return BuildSpec(
        character=agent["id"],
        level=agent["level"],
        wengine=weapon.get("id"),
        wengine_level=weapon.get("level") or 60,
        wengine_phase=weapon.get("refine") or 1,
        discs=_disc_specs(agent),
        core_bonus=True,
        skill_level=skill_level,
    )


def _panel(ds: Dataset, agent: dict, av: dict) -> dict | None:
    """Recompute the in-game panel from the profile's own discs.

    Deliberately built through the same ``build_panel`` the calculator uses, so
    a number shown here and the same number shown on the calculator page cannot
    disagree.
    """
    skills = {s.get("Index"): s.get("Level") for s in (av.get("SkillLevelList") or [])}
    try:
        result = build_panel(ds, _build_spec(agent, skills.get(0)))
    except Exception:  # noqa: BLE001 - a broken profile must not 500 the page
        return None

    panel = result.panel
    # The game floors HP / ATK / DEF / Impact / mastery / PEN before showing them;
    # crit, crit DMG, PEN ratio and energy regen stay decimal. Matching that here
    # is the point of a UID lookup — the numbers must equal what the player sees.
    return {
        "atk": floor(panel.atk),
        "hp": floor(panel.hp),
        "defence": floor(panel.defence),
        "crit": round(panel.crit, 4),
        "crit_dmg": round(panel.crit_dmg, 4),
        "pen_rate": round(panel.pen_rate, 4),
        "pen": floor(panel.pen),
        "impact": floor(panel.impact),
        "anom_mas": floor(panel.anom_mas),
        "anom_prof": floor(panel.anom_prof),
        "ener_regen": round(panel.ener_regen, 2),
        "dmg_bonus": round(panel.dmg_bonus, 4),
        "extras": {k: round(v, 4) for k, v in panel.extra.items() if isinstance(v, (int, float))},
        "raw": {"atk": round(panel.atk, 2), "hp": round(panel.hp, 2), "defence": round(panel.defence, 2)},
    }


def quick_damage(ds: Dataset, agent: dict, enemy_key: str = "boss60weak") -> float | None:
    """One representative 100% hit, using the panel we just recomputed."""
    if not agent.get("panel"):
        return None
    try:
        built = build_panel(ds, _build_spec(agent))
    except Exception:  # noqa: BLE001
        return None
    enemy = dict(ENEMY_PRESETS[enemy_key])
    element_key = f"{built.element}_dmg_" if built.element else None
    total, _ = calc_damage(built.panel, 100.0, enemy, "avg", 0.0, element_key)
    return round(total, 1)
