"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .constants import (
    ELEMENT_KEY, ELEMENT_ZH, ENEMY_PRESETS, ELEMENTAL_DMG_KEYS,
    SPECIALTY_KEY, SPECIALTY_ZH,
)
from .damage import (CRIT_MODES, DAMAGE_TYPES, SCALINGS, SKILL_TYPES, calc_anomaly,
                    calc_damage, calc_daze, scaling_for_specialty)
from .dataset import Dataset, DatasetError, load_disc_sets, resolve_data_dir
from .errors import ValidationError
from .discs import DiscContext, evaluate_set
from .panel import Panel, apply_wengine, character_panel
from .render import render_damage, render_panel


def _resolve_enums(char: dict) -> tuple[str | None, str | None, str | None]:
    """Return ``(element_en, specialty_en, display)`` for one agent record."""
    raw_element = next(iter((char.get("element_type") or {}).values()), "")
    element_en = ELEMENT_KEY.get(raw_element)
    raw_specialty = next(iter((char.get("weapon_type") or {}).values()), "")
    specialty_en = SPECIALTY_KEY.get(raw_specialty)
    display = ELEMENT_ZH.get(element_en, raw_element) if element_en else None
    return element_en, specialty_en, display


def _parse_discs(spec: str) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for chunk in (spec or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" in chunk:
            key, count = chunk.split(":", 1)
            out.append((key.strip(), int(count)))
        else:
            out.append((chunk, 2))
    return out


def _panel_dict(panel: Panel) -> dict:
    return {
        "base_atk": round(panel.base_atk, 4),
        "atk_pct": round(panel.atk_pct, 6),
        "atk": round(panel.atk, 4),
        "hp": round(panel.hp, 4),
        "defence": round(panel.defence, 4),
        "crit": round(panel.crit, 6),
        "crit_dmg": round(panel.crit_dmg, 6),
        "pen_rate": round(panel.pen_rate, 6),
        "pen": round(panel.pen, 4),
        "impact": round(panel.impact, 4),
        "anom_mas": round(panel.anom_mas, 4),
        "anom_prof": round(panel.anom_prof, 4),
        "ener_regen": round(panel.ener_regen, 4),
        "dmg_bonus": round(panel.dmg_bonus, 6),
        "extras": {k: round(v, 6) for k, v in panel.extra.items() if isinstance(v, (int, float))},
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zzzforge",
        description="Exact damage calculator and (soon) drive-disc optimizer for Zenless Zone Zero.",
    )
    parser.add_argument("--version", action="version", version=f"zzzforge {__version__}")
    parser.add_argument("--data-dir", default=None,
                        help="dataset root (default: $ZZZFORGE_DATA, ./data/nanoka, ~/.zzzforge/dataset)")
    parser.add_argument("--lang", default="zh", choices=["zh", "en"], help="output language")

    sub = parser.add_subparsers(dest="cmd", required=True)

    for name, help_text in (("panel", "print the panel"), ("dmg", "print damage and zone breakdown")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--char", default="Anby", help="agent id / name")
        p.add_argument("--level", type=int, default=60)
        p.add_argument("--wengine", default="", help="W-engine id / name")
        p.add_argument("--wengine-level", type=int, default=60)
        p.add_argument("--phase", type=int, default=1, choices=range(1, 6),
                       help="W-engine refinement 1-5")
        p.add_argument("--disc", default="", help="e.g. 'WoodpeckerElectro:4,PolarMetal:2'")
        p.add_argument("--flag", action="append", default=[],
                       help="assert a rule condition (repeatable), e.g. --flag skillCrit")
        p.add_argument("--stacks", type=int, default=1, help="stack count for stacking sets")
        p.add_argument("--wengine-stacks", type=int, default=None,
                       help="stack count for the passive; defaults to the engine's cap")
        p.add_argument("--wengine-flag", action="append", default=[],
                       help="declare a passive condition flag (repeatable), e.g. --wengine-flag offField")
        p.add_argument("--no-talents", action="store_true",
                       help="ignore the W-engine passive (unconditional part) — for auditing")
        p.add_argument("--no-core", action="store_true",
                       help="exclude the core-skill stat bonus (the in-game panel includes it)")
        p.add_argument("--json", action="store_true", help="emit machine-readable JSON")
        if name == "dmg":
            p.add_argument("--skill", type=float, default=100.0,
                           help="skill multiplier in percent; dataset `damage_percentage / 100`")
            p.add_argument("--enemy", default="boss60", choices=sorted(ENEMY_PRESETS))
            p.add_argument("--crit", default="avg", choices=list(CRIT_MODES))
            p.add_argument("--scaling", default=None, choices=list(SCALINGS),
                           help="stat the multiplier applies to; defaults to DEF for 锋御")
            p.add_argument("--damage-type", default=None, choices=list(DAMAGE_TYPES),
                           help="sharp = 锐化伤害, auto-detected for 锋御")
            p.add_argument("--stun-ratio", type=float, default=None,
                           help="失衡倍率 in percent; prints the daze accumulation too")
            p.add_argument("--skill-type", default=None, choices=list(SKILL_TYPES),
                           help="which skill the multiplier belongs to; unlocks its bonus bucket")
            p.add_argument("--dmg-bonus", type=float, default=0.0,
                           help="extra damage bonus in percentage points")
            p.add_argument("--anomaly", default=None,
                           choices=["physical", "fire", "ice", "electric", "ether", "wind"],
                           help="also print attribute-anomaly damage for this element")
            p.add_argument("--disorder", default=None,
                           choices=["physical", "fire", "ice", "electric", "ether", "wind"],
                           help="also print disorder (紊乱) damage for this element")
            p.add_argument("--anom-seconds", type=float, default=0.0,
                           help="seconds since the anomaly landed; decays disorder damage")

    for name, help_text in (
        ("chars", "list agents"),
        ("weapons", "list W-engines"),
        ("monsters", "list monsters"),
        ("sets", "list drive-disc set keys"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--filter", default="", help="substring filter")
        p.add_argument("--json", action="store_true")

    return parser


def _emit_list(rows: list[dict], as_json: bool, kind: str) -> None:
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    key_field = "key" if kind == "sets" else "id"
    width = max((len(str(r[key_field])) for r in rows), default=8) + 2
    for row in rows:
        label = row.get("name") or row.get("zh") or ""
        extra = row.get("en") or ""
        print(f"  {str(row[key_field]):<{width}}{label}" + (f"  {extra}" if extra else ""))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    # The bundled set rules need no external dataset, so `sets` always works.
    if args.cmd == "sets":
        rows = [
            {"key": k, "id": v.get("id"), "name": v.get("name")}
            for k, v in load_disc_sets().items()
        ]
        needle = args.filter.lower()
        if needle:
            rows = [r for r in rows if needle in json.dumps(r, ensure_ascii=False).lower()]
        _emit_list(rows, args.json, "sets")
        return 0

    try:
        dataset = Dataset(resolve_data_dir(args.data_dir))
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.cmd in ("chars", "weapons", "monsters"):
        kind = {"chars": "character", "weapons": "weapon", "monsters": "monster"}[args.cmd]
        rows = [
            {"id": k, "zh": v.get("zh"), "en": v.get("en")}
            for k, v in dataset.index(kind).items()
        ]
        needle = args.filter.lower()
        if needle:
            rows = [r for r in rows if needle in json.dumps(r, ensure_ascii=False).lower()]
        _emit_list(rows, args.json, kind)
        return 0

    try:
        char = dataset.character(args.char)
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    element_en, specialty_en, element_display = _resolve_enums(char)
    name = char.get("name") or char.get("code_name") or args.char
    specialty_display = SPECIALTY_ZH.get(specialty_en) if specialty_en else None

    panel = character_panel(char, args.level, core=not args.no_core)
    if args.wengine:
        try:
            wengine = dataset.weapon(args.wengine)
        except DatasetError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        apply_wengine(panel, wengine, args.wengine_level, args.phase,
                      talents=not args.no_talents,
                      flags=args.wengine_flag, stacks=args.wengine_stacks)
        name = f"{name} + {wengine.get('name')} (R{args.phase})"

    rules = dataset.disc_sets()
    ctx = DiscContext(
        specialty=specialty_en,
        flags={flag: True for flag in args.flag},
        stacks=args.stacks,
    )
    applied_sets: list[dict] = []
    for set_key, count in _parse_discs(args.disc):
        try:
            touched = evaluate_set(panel, set_key, count, rules, ctx)
        except KeyError as exc:
            print(f"error: {exc}\n  see: zzzforge sets", file=sys.stderr)
            return 2
        applied_sets.append({"key": set_key, "count": count, "stats": touched})

    if args.cmd == "panel":
        if args.json:
            print(json.dumps({
                "agent": char.get("name"),
                "level": args.level,
                "element": element_en,
                "specialty": specialty_en,
                "panel": _panel_dict(panel),
                "sets": applied_sets,
            }, ensure_ascii=False, indent=2))
        else:
            print(render_panel(name, args.level, panel, element_display,
                               specialty_display, args.lang))
        return 0

    enemy = ENEMY_PRESETS[args.enemy]
    element_key = f"{element_en}_dmg_" if element_en in ELEMENTAL_DMG_KEYS else None
    scaling = args.scaling or scaling_for_specialty(specialty_en)
    damage_type = args.damage_type or ("sharp" if panel.sharp_crit_dmg > 0 else "standard")
    final, zones = calc_damage(
        panel, args.skill, enemy, args.crit, args.dmg_bonus / 100.0, element_key,
        scaling, damage_type, args.skill_type,
    )

    if args.json:
        print(json.dumps({
            "agent": char.get("name"),
            "level": args.level,
            "element": element_en,
            "specialty": specialty_en,
            "panel": _panel_dict(panel),
            "sets": applied_sets,
            "enemy": {"preset": args.enemy, **enemy},
            "skill_mv": args.skill,
            "crit_mode": args.crit,
            "scaling": scaling,
            "damage_type": damage_type,
            "skill_type": args.skill_type,
            "zones": [{"name": z.name, "value": round(z.value, 6), "detail": z.detail} for z in zones],
            "damage": round(final, 2),
        }, ensure_ascii=False, indent=2))
    else:
        print(render_panel(name, args.level, panel, element_display,
                           specialty_display, args.lang))
        print(render_damage(final, zones, f"{args.enemy}  {enemy['note']}", args.lang))
        if args.stun_ratio is not None:
            daze, daze_zones = calc_daze(panel, args.stun_ratio, enemy)
            print(render_damage(daze, daze_zones, "失衡值 / daze", args.lang, "final_daze"))
        for kind, element, label, final_key in (
            ("anomaly", args.anomaly, "异常伤害 / anomaly", "final_anomaly"),
            ("disorder", args.disorder, "紊乱伤害 / disorder", "final_disorder"),
        ):
            if not element:
                continue
            value, anom_zones = calc_anomaly(
                panel, element, enemy, args.level, kind,
                args.anom_seconds, args.dmg_bonus / 100.0,
            )
            print(render_damage(value, anom_zones, label, args.lang, final_key))
        print()
    return 0


if __name__ == "__main__":  # pragma: no cover
    try:
        raise SystemExit(main())
    except ValidationError as exc:
        # Bad input is a user mistake, so print one line instead of a traceback.
        print(f"error: {exc}", file=sys.stderr)
        if exc.hint:
            print(f"hint: {exc.hint}", file=sys.stderr)
        raise SystemExit(2)
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
