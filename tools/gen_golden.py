#!/usr/bin/env python3
"""Generate cross-implementation conformance fixtures.

The point of this file is to make "two implementations" impossible to get away
with. Any port of the engine — TypeScript, Go, Rust — must reproduce these
numbers to within 1e-6 relative error. If it cannot, one of the two is wrong
and the disagreement is visible instead of silent.

    python tools/gen_golden.py --out tests/fixtures/golden_cases.json

Requires a dataset (``--data-dir`` or ``$ZZZFORGE_DATA``). The fixtures embed
game numbers, so they are derived data, not redistributed tables — see NOTICE.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from zzzforge.constants import (
    ELEMENT_KEY, ELEMENTAL_DMG_KEYS, ENEMY_PRESETS, SPECIALTY_KEY,
)
from zzzforge.damage import calc_damage
from zzzforge.dataset import Dataset, load_disc_sets, resolve_data_dir
from zzzforge.discs import DiscContext, evaluate_set
from zzzforge.panel import apply_wengine, character_panel

# Fixed, explicit case list. Deliberately not randomised: a fixture that moves
# is not a fixture.
CASES: list[dict] = [
    # -- panels ------------------------------------------------------
    dict(id="panel-anby-60", char="安比", level=60),
    dict(id="panel-anby-50", char="安比", level=50),
    dict(id="panel-anby-1", char="安比", level=1),
    dict(id="panel-nicole-60", char="妮可", level=60),
    dict(id="panel-zhao-60", char="照", level=60),
    dict(id="panel-yeshunguang-60", char="叶瞬光", level=60),
    dict(id="panel-anby-wengine-r1", char="安比", level=60,
         wengine="霰落星殿", phase=1, wengine_level=60),
    dict(id="panel-anby-wengine-r5", char="安比", level=60,
         wengine="霰落星殿", phase=5, wengine_level=60),

    # -- sets --------------------------------------------------------
    dict(id="set-thunder-2pc", char="安比", discs=[("ThunderMetal", 2)]),
    dict(id="set-thunder-4pc-gated-off", char="安比", discs=[("ThunderMetal", 4)]),
    dict(id="set-thunder-4pc-gated-on", char="安比", discs=[("ThunderMetal", 4)],
         flags=["enemyState"]),
    dict(id="set-woodpecker-4pc-gated-off", char="安比", discs=[("WoodpeckerElectro", 4)]),
    dict(id="set-woodpecker-4pc-gated-on", char="安比", discs=[("WoodpeckerElectro", 4)],
         flags=["skillCrit"]),
    dict(id="set-king-summit-stun", char="安比", discs=[("KingOfTheSummit", 4)],
         flags=["skillUse"]),
    dict(id="set-king-summit-wrong-specialty", char="妮可",
         discs=[("KingOfTheSummit", 4)], flags=["skillUse"]),
    dict(id="set-bunny-3-stacks", char="照", discs=[("BunnyInWonderland", 4)],
         flags=["skillUse"], stacks=3),
    dict(id="set-branchblade-threshold", char="安比",
         discs=[("BranchBladeSong", 4)]),

    # -- damage ------------------------------------------------------
    dict(id="dmg-bare-avg", char="安比", level=60, skill=2500, enemy="boss60"),
    dict(id="dmg-bare-crit", char="安比", level=60, skill=2500, enemy="boss60",
         crit="crit"),
    dict(id="dmg-bare-noncrit", char="安比", level=60, skill=2500, enemy="boss60",
         crit="nonCrit"),
    dict(id="dmg-bare-doublecrit", char="安比", level=60, skill=2500, enemy="boss60",
         crit="doubleCrit"),
    dict(id="dmg-not-stunned", char="安比", level=60, skill=2500, enemy="boss60raw"),
    dict(id="dmg-mob", char="安比", level=60, skill=2500, enemy="mob60"),
    dict(id="dmg-weakness", char="安比", level=60, skill=2500, enemy="boss60weak"),
    dict(id="dmg-full-build", char="安比", level=60, wengine="霰落星殿", phase=1,
         discs=[("ThunderMetal", 4), ("WoodpeckerElectro", 2)],
         flags=["enemyState"], skill=2500, enemy="boss60weak"),
    dict(id="dmg-extra-bonus", char="安比", level=60, skill=2500, enemy="boss60",
         dmg_bonus=30.0),
    dict(id="dmg-fractional-mv", char="安比", level=60, skill=87.5, enemy="boss60"),
]

PANEL_FIELDS = (
    "base_atk", "atk_pct", "atk", "hp", "defence", "crit", "crit_dmg",
    "pen_rate", "pen", "impact", "anom_mas", "anom_prof", "ener_regen", "dmg_bonus",
)


def _round(value: float, digits: int = 10) -> float:
    return round(float(value), digits)


def _build(dataset: Dataset, spec: dict) -> dict:
    char = dataset.character(spec["char"])
    panel = character_panel(char, spec.get("level", 60), core=spec.get("core", True))

    if spec.get("wengine"):
        apply_wengine(
            panel,
            dataset.weapon(spec["wengine"]),
            spec.get("wengine_level", 60),
            spec.get("phase", 1),
        )

    element = ELEMENT_KEY.get(next(iter((char.get("element_type") or {}).values()), ""))
    specialty = SPECIALTY_KEY.get(next(iter((char.get("weapon_type") or {}).values()), ""))

    ctx = DiscContext(
        specialty=specialty,
        flags={f: True for f in spec.get("flags", [])},
        stacks=spec.get("stacks", 1),
    )
    for key, count in spec.get("discs", []):
        evaluate_set(panel, key, count, load_disc_sets(), ctx)

    record: dict = {
        "id": spec["id"],
        "input": {
            "char": spec["char"],
            "level": spec.get("level", 60),
            "wengine": spec.get("wengine"),
            "wengine_level": spec.get("wengine_level", 60),
            "phase": spec.get("phase", 1),
            "discs": [{"key": k, "count": c} for k, c in spec.get("discs", [])],
            "flags": spec.get("flags", []),
            "stacks": spec.get("stacks", 1),
            "core_bonus": spec.get("core", True),
        },
        "expect": {
            "element": element,
            "specialty": specialty,
            "panel": {field: _round(getattr(panel, field)) for field in PANEL_FIELDS},
        },
    }

    if "skill" in spec:
        enemy = ENEMY_PRESETS[spec.get("enemy", "boss60")]
        element_key = f"{element}_dmg_" if element in ELEMENTAL_DMG_KEYS else None
        total, zones = calc_damage(
            panel, spec["skill"], enemy, spec.get("crit", "avg"),
            spec.get("dmg_bonus", 0.0) / 100.0, element_key,
        )
        record["input"].update({
            "skill_mv": spec["skill"],
            "enemy": spec.get("enemy", "boss60"),
            "enemy_stats": enemy,
            "crit_mode": spec.get("crit", "avg"),
            "extra_dmg_bonus_pct": spec.get("dmg_bonus", 0.0),
        })
        record["expect"]["zones"] = [
            {"name": z.name, "value": _round(z.value)} for z in zones
        ]
        record["expect"]["damage"] = _round(total, 6)

    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="generate conformance fixtures")
    parser.add_argument("--out", type=Path,
                        default=Path("tests/fixtures/golden_cases.json"))
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args(argv)

    dataset = Dataset(resolve_data_dir(args.data_dir))
    records = [_build(dataset, spec) for spec in CASES]

    doc = {
        "_schema": {
            "version": 2,
            "changed_in_2": "W-engine passives (unconditional part) now apply to the "
                            "panel. Any case with a W-engine can differ from v1; "
                            "regenerate before trusting an old fixture.",
            "purpose": "cross-implementation conformance fixtures for zzzforge",
            "tolerance": "1e-6 relative on every numeric field",
            "regenerate": "python tools/gen_golden.py",
            "note": "values are derived game numbers; no stat tables are redistributed",
        },
        "cases": records,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(records)} cases -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
