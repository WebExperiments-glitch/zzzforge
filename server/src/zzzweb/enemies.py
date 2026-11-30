"""Enemy targets: hand-built reference presets plus real monster rows.

Monster records carry per-instance base stats and per-level curves
(``stats`` / ``curves``). Resistance lives in ``<element>_damage_res`` as a
fixed-point fraction (−2000 == −20%), stun vulnerability in
``stun_damage_taken_ratio`` (5000 == +50%).
"""

from __future__ import annotations

import json
from pathlib import Path

from zzzforge.constants import ENEMY_PRESETS

ELEMENTS = ("physical", "fire", "ice", "electric", "ether", "wind", "frost", "lumiflux")


def _curve_multiplier(curves: dict, key: str, level: int) -> float:
    node = curves.get(key)
    if isinstance(node, dict) and isinstance(node.get("curve"), list):
        arr = node["curve"]
        idx = max(0, min(level - 1, len(arr) - 1))
        return float(arr[idx]) / 100.0
    return 1.0


def monster_to_enemy(detail: dict, instance_id: str | None, level: int = 60) -> dict | None:
    info = detail.get("monster_info") or {}
    if instance_id and instance_id in info:
        inst = info[instance_id]
    else:
        inst = next(iter(info.values()), None)
    if not inst or not inst.get("stats"):
        return None
    stats = inst["stats"]
    curves = inst.get("curves") or {}
    defence = stats.get("defence", 0) * _curve_multiplier(curves, "defence", level)
    res = {el: stats.get(f"{el}_damage_res", 0) / 10000.0 for el in ELEMENTS}
    stun_ratio = stats.get("stun_damage_taken_ratio", 0) / 10000.0
    stun_mult = 1.0 + stun_ratio if stats.get("is_stun", True) else 1.0
    return {
        "level": level,
        "defence": round(defence, 2),
        "hp": round(stats.get("hp", 0) * _curve_multiplier(curves, "hp", level), 1),
        "attack": round(stats.get("attack", 0) * _curve_multiplier(curves, "attack", level), 1),
        "res": res,
        "res_default": 0.0,
        "stun": round(stun_mult, 4),
        "stunned": bool(stats.get("is_stun", True)),
        "instance": instance_id or inst.get("id"),
        "code_name": inst.get("code_name"),
        "tags": inst.get("tag") or [],
    }


class EnemyCatalog:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._index: list[dict] | None = None

    def _load(self) -> list[dict]:
        if self._index is not None:
            return self._index
        idx_path = self.root / "monster.json"
        try:
            raw = json.loads(idx_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            raw = {}
        rows: list[dict] = []
        detail_dir = self.root / "detail" / "monster"
        for key, meta in raw.items():
            path = detail_dir / f"{key}.json"
            if not path.is_file():
                continue
            try:
                detail = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            info = detail.get("monster_info") or {}
            instances = [k for k, v in info.items() if v.get("stats")]
            if not instances:
                continue
            rows.append({
                "id": key,
                "zh": meta.get("zh") or detail.get("name") or key,
                "en": meta.get("en") or detail.get("name") or key,
                "icon": basename(meta.get("icon")),
                "rarity": meta.get("rarity") or detail.get("rarity") or 1,
                "instances": instances,
                "tags": next((info[i].get("tag") for i in instances), []),
            })
        rows.sort(key=lambda r: (-int(r["rarity"] or 0), r["zh"]))
        self._index = rows
        return rows

    def list(self, limit: int | None = None) -> list[dict]:
        rows = self._load()
        return rows[:limit] if limit else rows

    def detail(self, key: str, instance: str | None = None, level: int = 60) -> dict | None:
        path = self.root / "detail" / "monster" / f"{key}.json"
        if not path.is_file():
            return None
        detail = json.loads(path.read_text(encoding="utf-8"))
        enemy = monster_to_enemy(detail, instance, level)
        return {"id": key, "name": detail.get("name"), "enemy": enemy, "detail": detail}


def basename(icon: str | None) -> str:
    if not icon:
        return ""
    name = icon.replace("\\", "/").rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if "." in name else name


def presets() -> dict[str, dict]:
    return {k: dict(v, res_default=v["res"]) for k, v in ENEMY_PRESETS.items()}


def resolve_element_res(enemy: dict, element: str | None) -> float:
    """Pick the resistance to use for an attack of ``element``."""
    if element and isinstance(enemy.get("res"), dict):
        table = enemy["res"]
        if element in table:
            return float(table[element])
    if isinstance(enemy.get("res"), dict):
        return float(enemy.get("res_default", 0.0))
    return float(enemy.get("res", 0.0))
