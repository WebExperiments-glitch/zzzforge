"""锋御（Armorer）资源循环的经济学模型。

这不是一个循环模拟器。帧级排轴需要出手顺序、动画时长、切换代价，那些不在
数据集里，猜出来的数字比没有更糟。这里做的是**账本**：给定「打了几次重击、
关键招式打了多少伤害」，算出积了多少愿火、存了多少烬痕、引爆时能扣多少真实血量。

数值全部取自 3.4 数据集里挽昼的技能与被动原文（`detail/character/1601.json`），
不是攻略站口径：

- 「每消除一层[残痕]，挽昼获得 40 点[愿火]，[愿火]最多获得 160 点」
- 「当[愿火]不少于 120 点…可消耗 120 点[愿火]发动[普通攻击：执旌·聚锋]」
- 「[残痕]最多叠加 3 层」
- 「聚锋 / 焚夜·长暗终焉 / 燃灯·永昼之炬 / 两个终结技…积攒量等同于实际伤害的 60%」
- 「全队代理人造成的[毁伤]伤害也可使目标积攒…40%」
- 「挽昼发动其他招式…积攒量等同于该次实际伤害的 30%」
- 「全队造成伤害和挽昼使敌人积攒[烬痕]时，[烬痕]积攒量额外提升 35%」
- 「附加量等同于此次终结技为目标积攒的[烬痕]量的 80%，随后消除目标所有[烬痕]，触发一次[烬灭]」

烬灭造成的是**真实伤害**（直接扣血，不走防御区与抗性区），所以它在本引擎里
不能也不该套用 `calc_damage` 的乘区。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import ValidationError

GASH_MAX = 3
WISHFIRE_PER_GASH = 40
WISHFIRE_MAX = 160
WISHFIRE_COST = 120
GATHERING_BLADES_ENTRY_WISHFIRE = 120

#: 积攒率：招式类别 -> 该次实际伤害计入烬痕的比例
EMBERMARK_RATES = {
    "key": 0.60,    # 聚锋 / 两个强化特殊技 / 两个终结技
    "maim": 0.40,   # 全队毁伤
    "other": 0.30,  # 其他锐化伤害
}
#: 「全队造成伤害和挽昼使敌人积攒烬痕时，积攒量额外提升 35%」
EMBERMARK_TEAM_BONUS = 0.35
#: 第一次终结技后的特殊强化特殊技，按该次终结技积攒量的 80% 追加
EMBERMARK_FOLLOWUP_RATE = 0.80


def wishfire(maims: int, start: int = 0) -> int:
    """愿火池：每消耗一层残痕（一次毁伤）得 40 点，上限 160。"""
    if maims < 0:
        raise ValidationError("maims", f"{maims} 为负数", "毁伤次数不能为负")
    return min(WISHFIRE_MAX, max(0, start) + maims * WISHFIRE_PER_GASH)


def maims_for_one_window() -> int:
    """攒够一次「执旌·聚锋」需要几次毁伤（120 / 40 = 3）。"""
    return WISHFIRE_COST // WISHFIRE_PER_GASH


def gathering_blades_available(wishfire_points: int) -> int:
    """当前愿火能开几次「执旌·聚锋」。"""
    return max(0, int(wishfire_points)) // WISHFIRE_COST


def emberburst_damage(stored: float) -> float:
    """烬灭：把存下的烬痕一次性扣成真实伤害。

    真实伤害不吃防御、抗性、易伤，也不吃暴击——所以这里不做任何乘区修正。
    """
    if stored < 0:
        raise ValidationError("stored", f"{stored} 为负数", "烬痕存量不能为负")
    return float(stored)


@dataclass
class EmberLedger:
    """一次爆发窗口的烬痕账本。"""

    stored: float = 0.0
    rows: list[dict] = field(default_factory=list)

    def add(self, kind: str, damage: float, team_bonus: bool = False) -> None:
        if kind not in EMBERMARK_RATES:
            raise ValidationError("kind", f"{kind!r} 不是已知招式类别",
                                  f"可选：{sorted(EMBERMARK_RATES)}")
        if damage < 0:
            raise ValidationError("damage", f"{damage} 为负数", "伤害不能为负")
        rate = EMBERMARK_RATES[kind]
        if team_bonus:
            rate *= 1 + EMBERMARK_TEAM_BONUS
        stored = damage * rate
        self.stored += stored
        self.rows.append({
            "kind": kind,
            "damage": float(damage),
            "rate": rate,
            "stored": stored,
            "team_bonus": bool(team_bonus),
        })

    def burst(self, followup_of: float | None = None) -> dict:
        """结算烬灭。

        ``followup_of`` 用于第一次终结技后的特殊强化特殊技：按该次终结技已积攒
        量的 80% 追加，再一并引爆。省略则直接引爆当前存量。
        """
        total = self.stored
        followup = 0.0
        if followup_of is not None:
            if followup_of < 0:
                raise ValidationError("followup_of", f"{followup_of} 为负数")
            followup = followup_of * EMBERMARK_FOLLOWUP_RATE
            total += followup
        return {
            "stored": round(self.stored, 2),
            "followup": round(followup, 2),
            "burst": round(total, 2),
            "note": "真实伤害：不经防御区 / 抗性区 / 暴击区",
        }


def rotation_summary(
    maim_count: int,
    key_damage: float = 0.0,
    maim_damage: float = 0.0,
    other_damage: float = 0.0,
    team_bonus: bool = True,
    entry_wishfire: bool = True,
) -> dict:
    """把一次爆发窗口的账算清楚。

    ``maim_count`` 是这一窗口里队伍触发了几次毁伤——它同时决定愿火和烬痕里的
    毁伤那一份，两者用同一个数，不能各填各的。
    """
    if maim_count < 0:
        raise ValidationError("maim_count", f"{maim_count} 为负数", "毁伤次数不能为负")

    start = GATHERING_BLADES_ENTRY_WISHFIRE if entry_wishfire else 0
    pool = wishfire(maim_count, start=start)
    ledger = EmberLedger()
    if key_damage:
        ledger.add("key", key_damage, team_bonus)
    if maim_damage:
        ledger.add("maim", maim_damage, team_bonus)
    if other_damage:
        ledger.add("other", other_damage, team_bonus)

    return {
        "gash_max": GASH_MAX,
        "maims": maim_count,
        "maims_for_one_window": maims_for_one_window(),
        "wishfire": pool,
        "wishfire_max": WISHFIRE_MAX,
        "entry_wishfire": start,
        "gathering_blades": gathering_blades_available(pool),
        "stored": round(ledger.stored, 2),
        "rows": ledger.rows,
        "teams_bonus_applied": team_bonus,
    }
