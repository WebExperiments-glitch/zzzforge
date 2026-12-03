"""zzzforge MCP 服务：把引擎暴露成 AI agent 可编排的工具。

设计原则：

1. **工具描述即文档。** agent 只能看到 docstring，所以每个工具都写清「什么时候该用」、
   「参数怎么填」、「返回值里哪些字段是关键」。
2. **返回结构小而稳。** 不把 65 个角色的完整数据丢回去，只回摘要 + 必要明细；
   需要展开再调下一个工具。
3. **单位统一。** 倍率一律是百分数（328.6 = 328.6%），属性一律英文键名，
   中文只出现在给人看的 `*_zh` 字段里。
4. **错误可读。** 校验失败返回带 `hint` 的结构，而不是抛栈——agent 能据此自我修正。

启动：

    python -m zzzforge.mcp_server            # stdio
    ZZZFORGE_DATA=... python -m zzzforge.mcp_server

接入任何支持 MCP 的客户端（Claude Desktop / WorkBuddy / Cursor）：
指向命令 `python -m zzzforge.mcp_server` 即可。
"""

from __future__ import annotations

import json
from typing import Literal

from mcp.server.mcpserver import MCPServer

from .armorer import EMBERMARK_RATES, EmberLedger, rotation_summary
from .constants import ELEMENT_KEY, SPECIALTY_KEY
# Aliased on purpose: the tool functions below share these names, and a plain
# import would be shadowed by the decorated def — the tool would call itself.
from .damage import (
    ANOMALY_MULTIPLIERS,
    CRIT_MODES,
    SKILL_TYPES,
    calc_anomaly as _calc_anomaly,
    calc_damage as _calc_damage,
    calc_daze as _calc_daze,
    scaling_for_specialty,
)
from .dataset import Dataset, DatasetError, load_disc_sets, resolve_data_dir
from .discs import DiscContext, evaluate_set
from .errors import ValidationError
from .panel import apply_wengine, character_panel

ELEMENTS = ("physical", "fire", "ice", "electric", "ether", "wind")

# 招式组的中文名，用于给没有名字的命中项兜底
SKILL_GROUP_ZH = {
    "basic": "普通攻击", "dodge": "闪避", "dash": "冲刺攻击", "special": "特殊技",
    "ex": "强化特殊技", "chain": "连携技", "ult": "终结技", "assist": "支援",
    "followup": "追加攻击", "counter": "闪避反击",
}

server = MCPServer(
    name="zzzforge",
    instructions=(
        "绝区零数值引擎。可以做四件事：查角色/音擎/套装数据、按配装算面板与伤害、"
        "算异常/紊乱/失衡值、结算锋御（armorer）的资源账本。\n"
        "典型顺序：先 list_agents 找到角色英文键，再 get_agent 看技能倍率和推荐配装，"
        "最后用 calc_damage 出数。所有倍率都是百分数（328.6 表示 328.6%）。"
    ),
)

_dataset: Dataset | None = None


def _ds() -> Dataset:
    global _dataset
    if _dataset is None:
        _dataset = Dataset(resolve_data_dir())
    return _dataset


def _err(exc: Exception) -> dict:
    payload = {"ok": False, "error": str(exc)}
    hint = getattr(exc, "hint", None)
    if hint:
        payload["hint"] = hint
    field = getattr(exc, "field", None)
    if field:
        payload["field"] = field
    return payload


def _ok(**kwargs) -> dict:
    return {"ok": True, **kwargs}


def _panel(agent: str, level: int, wengine: str | None, refinement: int,
           disc_sets: str, flags: list[str] | None, stacks: int):
    """内部：组装面板。disc_sets 形如 "BranchBladeSong:4,PolarMetal:2"。"""
    ds = _ds()
    char = ds.character(agent)
    panel = character_panel(char, level)
    rules = ds.disc_sets()
    parsed = []
    for piece in (disc_sets or "").split(","):
        piece = piece.strip()
        if not piece:
            continue
        key, _, count = piece.partition(":")
        key = key.strip()
        n = int(count) if count.strip().isdigit() else 2
        evaluate_set(panel, key, n, rules, DiscContext(specialty=None,
                                                       flags={f: True for f in (flags or [])},
                                                       stacks=stacks))
        parsed.append({"set": key, "count": n, "name": rules.get(key, {}).get("name")})
    if wengine:
        apply_wengine(panel, ds.weapon(wengine), 60, refinement)
    return char, panel, parsed


def _collect_hits(node, name: str = "", out: list | None = None) -> list[dict]:
    """Recursively pick out every hit that carries a damage multiplier.

    The dataset nests skill params inconsistently (some under `description[].param`,
    some deeper), so this walks instead of assuming a shape.
    """
    if out is None:
        out = []
    if isinstance(node, dict):
        own = node.get("name")
        label = own or name
        if node.get("damage_percentage"):
            # "终结技：xxx · 一段伤害倍率" beats either part alone — the inner name
            # says which hit, the outer one says which skill.
            hit_name = f"{name} · {own}" if name and own and own != name else label
            out.append({
                "name": hit_name,
                "mv": round(node["damage_percentage"] / 100.0, 2),
                "stun": round((node.get("stun_ratio") or 0) / 100.0, 2),
            })
        for key, value in node.items():
            if key in ("damage_percentage", "stun_ratio"):
                continue
            _collect_hits(value, label, out)
    elif isinstance(node, list):
        for value in node:
            _collect_hits(value, name, out)
    return out


@server.tool()
def list_agents(query: str = "") -> dict:
    """列出代理人（可用中文名、英文名或 id 过滤）。

    返回 `agents: [{id, zh, en, element, specialty}]`。拿到的 `id` 可以直接传给
    其它工具，中文名同样可以。`query` 为空则返回全部 65 个。
    """
    try:
        ds = _ds()
        rows = []
        needle = query.strip().lower()
        for cid, meta in ds.index("character").items():
            zh = meta.get("zh") or ""
            en = meta.get("en") or ""
            if needle and needle not in f"{cid}{zh}{en}".lower():
                continue
            rows.append({"id": cid, "zh": zh, "en": en})
        return _ok(count=len(rows), agents=rows)
    except (DatasetError, ValidationError) as exc:
        return _err(exc)


def _skill_hits(char: dict) -> list[dict]:
    """Label every hit with the skill it belongs to.

    The dataset nests params inconsistently and the param objects carry no name,
    so the label has to come from the enclosing skill entry — otherwise every hit
    is called "伤害倍率" and an agent cannot tell a basic attack from an ultimate.
    """

    hits: list[dict] = []
    for group, block in (char.get("skill") or {}).items():
        for entry in (block or {}).get("description") or []:
            label = entry.get("name") or SKILL_GROUP_ZH.get(group, group)
            # Walk the whole entry, not entry["desc"] — that one is prose.
            for hit in _collect_hits(entry, label, []):
                hit["group"] = group
                hit["group_zh"] = SKILL_GROUP_ZH.get(group, group)
                hits.append(hit)

    # The dataset repeats each number under a "失衡倍率" label alongside the
    # "伤害倍率" one. Keep the damage row and drop the duplicate so an agent
    # does not count the same hit twice.
    seen: set[tuple] = set()
    deduped: list[dict] = []
    for hit in hits:
        key = (hit.get("group"), hit.get("mv"), hit.get("stun"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(hit)
    return deduped


@server.tool()
def get_agent(agent: str) -> dict:
    """查看一个代理人的完整信息：属性、职业、技能倍率、官方推荐配装。

    `agent` 可以是 id（"1011"）、中文名（"安比"）或英文名。
    `skills` 里每项含 `name`、`mv`（倍率百分数）与 `stun`（失衡倍率百分数），
    可直接喂给 `calc_damage` 或 `calc_daze`。`recommended` 是游戏内推荐配装，
    也就是 `grade_build` 的评分基准。
    """
    try:
        ds = _ds()
        char = ds.character(agent)
        skills = _skill_hits(char)
        rec = char.get("fairy_recommend") or {}
        rules_by_set = load_disc_sets()

        def set_key(set_id):
            if set_id is None:
                return None
            for key, rule in rules_by_set.items():
                if str(rule.get("id")) == str(set_id):
                    return key
            return set_id
        raw_element = next(iter((char.get("element_type") or {}).values()), "")
        raw_specialty = next(iter((char.get("weapon_type") or {}).values()), "")
        return _ok(
            id=char.get("id"),
            name=char.get("name"),
            element=ELEMENT_KEY.get(raw_element),
            specialty=SPECIALTY_KEY.get(raw_specialty),
            rarity=char.get("rarity"),
            skills=skills[:40],
            skill_count=len(skills),
            recommended={
                # Keys, not raw ids — an agent can feed these straight into disc_sets.
                "set4": set_key(rec.get("slot4")),
                "set2": set_key(rec.get("slot2")),
                "main4": rec.get("part4"),
                "main5": rec.get("part5"),
                "main6": rec.get("part6"),
            },
        )
    except (DatasetError, ValidationError) as exc:
        return _err(exc)


@server.tool()
def list_disc_sets(query: str = "") -> dict:
    """列出驱动盘套装（32 套），可用关键词过滤。

    返回 `sets: [{key, name, fixed_point}]`。`key` 是英文键，传给 `calc_damage`
    的 `disc_sets` 参数；`fixed_point=true` 表示该套装 4 件套会读自身面板后迭代。
    """
    rules = load_disc_sets()
    needle = query.strip().lower()
    scored = []
    for key, rule in rules.items():
        name = rule.get("name") or ""
        haystack = f"{key}{name}".lower()
        if needle and needle not in haystack:
            continue
        # Rank so an agent gets the obvious answer first: exact key, then a name
        # starting with the query, then anything that merely contains it.
        if needle == key.lower():
            rank = 0
        elif needle and name.lower().startswith(needle):
            rank = 1
        elif needle and name.lower().find(needle) >= 0:
            rank = 2
        else:
            rank = 3
        scored.append((rank, len(name), key, {
            "key": key, "name": name,
            "fixed_point": key in {"BranchBladeSong", "KingOfTheSummit", "ThornedRose"},
        }))
    scored.sort()
    rows = [item[3] for item in scored]
    return _ok(count=len(rows), sets=rows)


def _wengine_gaps(wengine: str | None) -> list[str]:
    """List the passive parts of an equipped engine that this engine does not model."""
    if not wengine:
        return []
    try:
        from .panel import load_wengine_talents

        weapon = _ds().weapon(wengine)
        entry = load_wengine_talents().get(str(weapon.get("id")))
        if not entry:
            return [f"{weapon.get('name')}：该音擎被动尚未转录"]
        return list(entry.get("unmodeled") or [])
    except (DatasetError, ValidationError):
        return []

@server.tool()
def calc_damage(
    agent: str,
    skill_mv: float,
    wengine: str | None = None,
    refinement: int = 1,
    disc_sets: str = "",
    level: int = 60,
    enemy: Literal["boss60", "boss60weak", "boss60raw", "mob60"] = "boss60raw",
    crit_mode: Literal["avg", "crit", "nonCrit", "doubleCrit"] = "avg",
    skill_type: str | None = None,
    flags: list[str] | None = None,
    stacks: int = 1,
) -> dict:
    """算一次直伤，并给出乘区明细。

    参数：
    - `skill_mv`：技能倍率百分数，例如 328.6。
    - `disc_sets`：形如 "BranchBladeSong:4,PolarMetal:2"，空串表示不穿套装。
    - `skill_type`：招式类型（basic/dash/followup/ult/ex/...），填了才会吃到
      「普攻伤害 +15%」这类限定增伤；不填则这类词条不计入。
    - `crit_mode`：avg 期望 / crit 必暴 / nonCrit 不暴 / doubleCrit 双暴（锐伤用）。
    - 锋御（armorer）职业会自动按防御力结算，并走锐化伤害的暴击口径。

    返回 `damage`（最终值）、`zones`（每个乘区的因子与来源文字）、`panel`（关键面板）、
    `scaling`、`damage_type`。
    """
    try:
        char, panel, parsed = _panel(agent, level, wengine, refinement, disc_sets, flags, stacks)
        raw_specialty = next(iter((char.get("weapon_type") or {}).values()), "")
        specialty = SPECIALTY_KEY.get(raw_specialty)
        scaling = scaling_for_specialty(specialty)
        damage_type = "sharp" if panel.sharp_crit_dmg > 0 else "standard"
        enemy_map = {
            "boss60": {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.5, "stunned": True},
            "boss60weak": {"level": 60, "defence": 952.8, "res": -0.2, "stun": 1.5, "stunned": True},
            "boss60raw": {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False},
            "mob60": {"level": 60, "defence": 600.0, "res": 0.0, "stun": 1.5, "stunned": True},
        }[enemy]
        value, zones = _calc_damage(panel, skill_mv, enemy_map, crit_mode, 0.0, None,
                                    scaling, damage_type, skill_type)
        return _ok(
            damage=round(value, 2),
            scaling=scaling,
            damage_type=damage_type,
            skill_type=skill_type,
            enemy=enemy,
            sets=parsed,
            # An agent comparing two W-engines will read the lower number as "worse".
            # If the passive has parts this engine does not model, say so here —
            # otherwise the conclusion is confidently wrong.
            wengine_unmodeled=_wengine_gaps(wengine),
            panel={
                "atk": round(panel.atk, 1),
                "def": round(panel.defence, 1),
                "crit": round(panel.crit, 4),
                "crit_dmg": round(panel.crit_dmg, 4),
                "impact": round(panel.impact, 1),
                "anom_prof": round(panel.anom_prof_flat, 1),
            },
            zones=[{"name": z.name, "value": round(z.value, 6), "detail": z.detail} for z in zones],
        )
    except (DatasetError, ValidationError) as exc:
        return _err(exc)


@server.tool()
def calc_anomaly(
    agent: str,
    element: str,
    kind: Literal["anomaly", "disorder"] = "anomaly",
    seconds_since_anomaly: float = 0.0,
    wengine: str | None = None,
    refinement: int = 1,
    disc_sets: str = "",
    level: int = 60,
) -> dict:
    """算属性异常或紊乱伤害。

    `element` 取 physical/fire/ice/electric/ether/wind。紊乱伤害随时间衰减，
    `seconds_since_anomaly` 是从异常挂上到引爆经过的秒数（0-10 有效）。
    返回 `damage` 与 `zones`。注意异常伤害默认不暴击。
    """
    try:
        _, panel, parsed = _panel(agent, level, wengine, refinement, disc_sets, None, 1)
        enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0, "stunned": False}
        value, zones = _calc_anomaly(panel, element, enemy, level, kind, seconds_since_anomaly)
        return _ok(
            damage=round(value, 2),
            kind=kind,
            element=element,
            coefficients=ANOMALY_MULTIPLIERS,
            sets=parsed,
            zones=[{"name": z.name, "value": round(z.value, 6), "detail": z.detail} for z in zones],
        )
    except (DatasetError, ValidationError) as exc:
        return _err(exc)


@server.tool()
def calc_daze(
    agent: str,
    stun_ratio: float,
    wengine: str | None = None,
    refinement: int = 1,
    disc_sets: str = "",
    level: int = 60,
) -> dict:
    """算单次招式的失衡值。

    `stun_ratio` 是失衡倍率百分数（`get_agent` 返回的 `stun` 字段）。
    失衡值乘的是**冲击力**不是攻击力，敌人失衡抗性与伤害抗性是两套独立数值。
    返回的只是单次累积——除以敌人失衡阈值才是次数，而阈值不在本数据集里。
    """
    try:
        _, panel, parsed = _panel(agent, level, wengine, refinement, disc_sets, None, 1)
        enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.0,
                 "stunned": False, "daze_res": 0.0, "daze_inc": 0.0}
        value, zones = _calc_daze(panel, stun_ratio, enemy)
        return _ok(
            daze=round(value, 2),
            impact=round(panel.impact, 1),
            stun_ratio=stun_ratio,
            sets=parsed,
            note="单次累积值；除以敌人失衡阈值才是次数",
            zones=[{"name": z.name, "value": round(z.value, 6), "detail": z.detail} for z in zones],
        )
    except (DatasetError, ValidationError) as exc:
        return _err(exc)


@server.tool()
def armorer_ledger(
    maims: int = 3,
    key_damage: float = 0.0,
    maim_damage: float = 0.0,
    other_damage: float = 0.0,
    team_bonus: bool = True,
    entry_wishfire: bool = True,
    followup_of: float | None = None,
) -> dict:
    """锋御（Armorer，如挽昼/克拉蕾）的资源账本。

    经济：每层残痕给 40 点愿火（上限 160），120 点开一次「执旌·聚锋」。
    烬痕按招式类别积攒：关键招式 60%、全队毁伤 40%、其他锐伤 30%，
    全队增益再 ×1.35。烬灭是真实伤害，不走防御/抗性/暴击。

    `maims` 是这一窗口队伍触发了几次毁伤；`key_damage` 是聚锋与强化特殊技/
    终结技的实际伤害合计。返回愿火余额、可开次数、烬痕存量与烬灭数值。
    """
    try:
        summary = rotation_summary(
            maim_count=maims, key_damage=key_damage, maim_damage=maim_damage,
            other_damage=other_damage, team_bonus=team_bonus, entry_wishfire=entry_wishfire,
        )
        ledger = EmberLedger()
        for kind, damage in (("key", key_damage), ("maim", maim_damage), ("other", other_damage)):
            if damage:
                ledger.add(kind, damage, team_bonus)
        summary["burst"] = ledger.burst(followup_of=followup_of)
        summary["rates"] = EMBERMARK_RATES
        return _ok(**summary)
    except ValidationError as exc:
        return _err(exc)


@server.tool()
def check_sets(agent: str, disc_sets: str) -> dict:
    """核对一套驱动盘搭配相对「游戏内推荐配装」的对错。

    `disc_sets` 形如 "BranchBladeSong:4,PolarMetal:2"。返回推荐的首选/备选方案，
    以及当前搭配是否命中。逐件评分（主词条/副词条）需要具体驱动盘数据，
    请用 UID 查询接口 `GET /api/profile/<uid>`，那里能给出 S/A/B/C/D。
    """
    try:
        ds = _ds()
        char = ds.character(agent)
        rules = ds.disc_sets()
        rec = char.get("fairy_recommend") or {}

        counts: dict[str, int] = {}
        for piece in (disc_sets or "").split(","):
            piece = piece.strip()
            if not piece:
                continue
            key, _, count = piece.partition(":")
            key = key.strip()
            if key not in rules:
                raise ValidationError("disc_sets", f"未知套装键 {key!r}",
                                      "用 list_disc_sets 查可用键")
            counts[key] = counts.get(key, 0) + (int(count) if count.strip().isdigit() else 2)

        def name_of(set_id) -> str | None:
            for key, rule in rules.items():
                if str(rule.get("id")) == str(set_id):
                    return key
            return None

        primary = [name_of(rec.get("slot4")), name_of(rec.get("slot2"))]
        primary = [p for p in primary if p]
        four = next((k for k, n in counts.items() if n >= 4), None)
        twos = [k for k, n in counts.items() if 2 <= n < 4]
        matches = bool(four and primary and four == primary[0]
                       and any(t == primary[1] for t in twos))
        return _ok(
            agent=char.get("name"),
            recommended_4=primary[0] if primary else None,
            recommended_2=primary[1] if len(primary) > 1 else None,
            configured=counts,
            matches_recommendation=matches,
            note="只核对套装组合；主词条与副词条评分请走 UID 查询",
        )
    except (DatasetError, ValidationError) as exc:
        return _err(exc)


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
