"""通过真实 MCP stdio 会话跑一条完整链路：从「挽昼该怎么配」到数值结论。

刻意不硬编码中间结果——每一步都吃上一步的返回，模拟 agent 的真实决策过程。
"""
import asyncio
import json
import os
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

WORK = r"G:/mihayou ZZZ/zzzforge"


def show(step: str, payload: dict, keys=None):
    keys = keys or list(payload)[:4]
    brief = {k: payload[k] for k in keys if k in payload}
    text = json.dumps(brief, ensure_ascii=False)
    print(f"  {step:<44}{text[:118]}")


async def main():
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "zzzforge.mcp_server"],
        env={**os.environ, "PYTHONPATH": f"{WORK}/src",
             "ZZZFORGE_DATA": "G:/mihayou ZZZ/data/nanoka",
             "PYTHONIOENCODING": "utf-8"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [t.name for t in (await session.list_tools()).tools]
            print(f"\n[0] 连接成功，工具 {len(tools)} 个\n")

            async def call(name, args):
                r = await session.call_tool(name, args)
                return json.loads(r.content[0].text)

            # ── 1. 找角色 ──────────────────────────────────────
            found = await call("list_agents", {"query": "挽昼"})
            show("1. list_agents('挽昼')", found, ["count"])
            agent = found["agents"][0]["zh"]

            # ── 2. 看角色全貌 ─────────────────────────────────
            detail = await call("get_agent", {"agent": agent})
            show("2. get_agent", detail, ["name", "element", "specialty", "skill_count"])
            rec4, rec2 = detail["recommended"]["set4"], detail["recommended"]["set2"]

            # ── 3. 从全部技能里挑倍率最高的一段 ────────────────
            best = max(detail["skills"], key=lambda h: h["mv"])
            show("3. 最高倍率技能", {"group_zh": best.get("group_zh"), "mv": best["mv"],
                                   "stun": best["stun"]})

            # ── 4. 查驱动盘键名（不硬编码） ────────────────────
            sets = await call("list_disc_sets", {"query": "星"})
            star = sets["sets"][0]["key"] if sets.get("sets") else None
            show("4. list_disc_sets('星')", {"key": star, "name": sets["sets"][0]["name"] if star else None})

            # ── 5. 核对配装是否命中推荐 ────────────────────────
            build = f"{star}:4,{rec2}:2" if rec2 else f"{star}:4"
            checked = await call("check_sets", {"agent": agent, "disc_sets": build})
            show("5. check_sets", checked, ["recommended_4", "recommended_2", "matches_recommendation"])

            # ── 6. 专武 vs 替代武器，用同一段技能对比 ──────────
            weapons = await call("list_agents", {"query": "蜃炎"})  # 探路，失败也无妨
            results = {}
            gaps = {}
            for label, weapon in (("专武 蜃炎梦火", "蜃炎梦火"), ("替代 猩红渴望", "猩红渴望")):
                r = await call("calc_damage", {
                    "agent": agent, "skill_mv": best["mv"], "wengine": weapon,
                    "refinement": 1, "disc_sets": build, "enemy": "boss60weak",
                })
                if r.get("ok"):
                    results[label] = r["damage"]
                    gaps[label] = r.get("wengine_unmodeled") or []
                    show(f"6. calc_damage · {label}", r, ["damage", "scaling", "damage_type"])
                else:
                    show(f"6. calc_damage · {label}", r, ["error"])
                    results[label] = None

            # ── 7. 资源账本：用最高倍率技能当作聚锋那一发 ──────
            key_dmg = results.get("专武 蜃炎梦火") or 0
            ledger = await call("armorer_ledger", {
                "maims": 3, "key_damage": key_dmg * 3, "maim_damage": key_dmg * 0.35,
                "other_damage": key_dmg * 0.8, "followup_of": key_dmg * 3 * 0.6,
            })
            show("7. armorer_ledger", ledger,
                 ["wishfire", "gathering_blades", "stored"])
            burst = ledger.get("burst") or {}
            show("7b. 烬灭结算", burst, ["stored", "followup", "burst"])

            print("\n[结论]")
            if results.get("专武 蜃炎梦火") and results.get("替代 猩红渴望"):
                a, b = results["专武 蜃炎梦火"], results["替代 猩红渴望"]
                print(f"  同一段技能：专武 {a:,.0f} vs 替代 {b:,.0f}（{a / b - 1:+.1%}）")
                for label, items in gaps.items():
                    if items:
                        print(f"    ! {label} 有未建模部分，这个比较不完整：{items[0]}")
            print(f"  推荐 4 件套 {rec4} ／ 2 件套 {rec2}，当前搭配命中："
                  f"{checked.get('matches_recommendation')}")
            print(f"  三个毁伤攒满 160 愿火，可开 {ledger.get('gathering_blades')} 次聚锋；"
                  f"保存 {burst.get('stored', 0):,.0f}，引爆 {burst.get('burst', 0):,.0f} 真实伤害")


asyncio.run(main())
