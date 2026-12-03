"""Terminal rendering.

Numbers are always shown with their derivation; the labels are translated
because they are cosmetic and the audience is bilingual.
"""

from __future__ import annotations

from .damage import Zone
from .panel import Panel

B, DIM, R = "\033[1m", "\033[2m", "\033[0m"
CYAN, YELLOW, GREEN = "\033[36m", "\033[33m", "\033[32m"

LABELS: dict[str, dict[str, str]] = {
    "zh": {
        "base": "基础伤害区", "damage_bonus": "增伤区", "crit": "暴击区",
        "defence": "防御区", "resistance": "抗性区",
        "stun_vulnerability": "失衡易伤区", "sheer": "贯穿增伤区",
        "daze_bonus": "失衡加成区", "daze_resistance": "失衡抗性区",
        "anomaly_proficiency": "异常精通区", "anomaly_level": "等级补正区",
        "final_anomaly": "单次异常伤害", "final_disorder": "单次紊乱伤害",
        "daze_taken": "失衡易伤区", "final_daze": "单次失衡值",
        "base_atk": "基础攻击力", "atk_pct": "攻击力加成", "atk": "攻击力",
        "hp": "生命值", "def": "防御力", "crit_rate": "暴击率",
        "crit_dmg": "暴击伤害", "pen_rate": "穿透率", "pen": "穿透值",
        "impact": "冲击力", "anom_mas": "异常掌控", "anom_prof": "异常精通",
        "ener_regen": "能量回复", "dmg_bonus": "增伤",
        "breakdown": "乘区明细", "final": "期望伤害", "panel": "面板",
        "char": "角色", "wengine": "音擎",
    },
    "en": {
        "base": "base damage", "damage_bonus": "damage bonus", "crit": "crit",
        "defence": "defence", "resistance": "resistance",
        "stun_vulnerability": "stun vulnerability", "sheer": "sheer",
        "daze_bonus": "daze bonus", "daze_resistance": "daze resistance",
        "anomaly_proficiency": "proficiency", "anomaly_level": "level scaling",
        "final_anomaly": "anomaly DMG", "final_disorder": "disorder DMG",
        "daze_taken": "daze taken", "final_daze": "daze per hit",
        "base_atk": "base ATK", "atk_pct": "ATK%", "atk": "ATK",
        "hp": "HP", "def": "DEF", "crit_rate": "CRIT rate",
        "crit_dmg": "CRIT DMG", "pen_rate": "PEN ratio", "pen": "PEN",
        "impact": "Impact", "anom_mas": "Anomaly Mastery",
        "anom_prof": "Anomaly Proficiency", "ener_regen": "Energy Regen",
        "dmg_bonus": "DMG bonus",
        "breakdown": "zone breakdown", "final": "expected damage", "panel": "panel",
        "char": "agent", "wengine": "W-engine",
    },
}


def _t(lang: str):
    table = LABELS.get(lang, LABELS["zh"])
    return lambda key: table.get(key, key)


def rule(width: int = 66) -> str:
    return DIM + "-" * width + R


def render_panel(
    title: str,
    level: int,
    panel: Panel,
    element: str | None,
    specialty: str | None,
    lang: str = "zh",
) -> str:
    t = _t(lang)
    head = f"{B}[{title}]{R} Lv{level}"
    if element:
        head += f"  {DIM}{element}{R}"
    if specialty:
        head += f"  {DIM}{specialty}{R}"

    base_note = f"{t('char')} {panel.char_base_atk:.1f}"
    if panel.wengine_base_atk:
        base_note += f" + {t('wengine')} {panel.wengine_base_atk:.1f}"

    rows: list[tuple[str, str, str]] = [
        (t("base_atk"), f"{panel.base_atk:,.1f}", base_note),
        (t("atk_pct"), f"{panel.atk_pct * 100:+.1f}%", ""),
        (t("atk"), f"{panel.atk:,.1f}", ""),
        (t("hp"), f"{panel.hp:,.1f}", ""),
        (t("def"), f"{panel.defence:,.1f}", ""),
        (t("crit_rate"), f"{panel.crit * 100:.1f}%", ""),
        (t("crit_dmg"), f"{panel.crit_dmg * 100:.1f}%", ""),
        (t("pen_rate"), f"{panel.pen_rate * 100:.1f}%", ""),
        (t("pen"), f"{panel.pen:,.1f}", ""),
        (t("impact"), f"{panel.impact:.1f}", ""),
        (t("anom_mas"), f"{panel.anom_mas:.1f}", ""),
        (t("anom_prof"), f"{panel.anom_prof:.1f}", ""),
        (t("ener_regen"), f"{panel.ener_regen:.2f}", ""),
        (t("dmg_bonus"), f"{panel.dmg_bonus * 100:.1f}%", ""),
    ]

    out = ["", head, rule()]
    for label, value, note in rows:
        tail = f"  {DIM}{note}{R}" if note else ""
        out.append(f"  {label:<12}{CYAN}{value:>12}{R}{tail}")

    for key, value in panel.extra.items():
        if key.endswith("_dmg_"):
            out.append(f"  {key:<12}{CYAN}{value * 100:>11.1f}%{R}")
    return "\n".join(out)


def render_damage(final: float, zones: list[Zone], enemy_label: str, lang: str = "zh",
                   final_label: str = "final") -> str:
    t = _t(lang)
    out = ["", f"{B}[{t('breakdown')}]{R} {DIM}{enemy_label}{R}", rule()]
    for index, zone in enumerate(zones):
        name = t(zone.name)
        if index == 0:
            out.append(f"  {name:<14}{YELLOW}{zone.value:>13,.1f}{R}   {DIM}{zone.detail}{R}")
        else:
            out.append(f"  {name:<14}{YELLOW}x{zone.value:>12.4f}{R}   {DIM}{zone.detail}{R}")
    out.append(rule())
    out.append(f"  {B}{t(final_label):<14}{GREEN}{final:>13,.0f}{R}")
    return "\n".join(out)
