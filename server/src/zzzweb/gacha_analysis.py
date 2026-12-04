"""抽卡记录分析。

`/api/gacha` 拿到的是原始条目（谁、什么稀有度、什么时候）。这里把它变成结论：
保底还剩多少、平均多少抽出、哪些是歪的。

有意不猜软保底曲线。ZZZ 的软保底概率提升没有官方公开数据，社区拟合值各家不一，
硬套一条曲线会让「预计还需 N 抽」变成看起来很专业的错误数字。这里只报**可观测**的量：
实际间隔分布、当前计数、硬保底距离。
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: 各频段的硬保底抽数（游戏内写死的上限）
PITY_CAP = {
    "2001": 90,   # 角色频段（独家）
    "3001": 80,   # 音擎频段
    "5001": 80,   # 邦布频段
    "1001": 90,   # 常驻频段
}
#: 别名：接口有时返回 "2"/"3"/"5" 这种短码
PITY_ALIAS = {"2": "2001", "3": "3001", "5": "5001",
              1001: "2001", 2001: "2001", 3001: "3001", 5001: "5001"}

BANNER_ZH = {"2001": "角色频段", "3001": "音擎频段", "5001": "邦布频段", "1001": "常驻频段"}

#: 常驻 S 级代理人（萌娘百科「调频」条目：格莉丝、丽娜、珂蕾妲、猫又、「11号」、莱卡恩）
#: 数据集里没有卡池归属字段，只能人工维护。这张表很稳定，新增常驻时改这里即可。
STANDARD_AGENTS = {
    "格莉丝", "丽娜", "珂蕾妲", "猫又", "11号", "「11号」", "莱卡恩",
}
#: 常驻 S 级音擎
STANDARD_WENGINES = {
    "啜泣摇篮", "嵌合编译器", "拘缚者", "燃狱齿轮", "硫磺石", "钢铁肉垫",
}
#: 只有这两个频段存在「歪 / UP」，常驻频段与邦布频段没有这个概念
LIMITED_BANNERS = {"2001": STANDARD_AGENTS, "3001": STANDARD_WENGINES}


def _norm(name) -> str:
    """名字归一：去掉书名号与空白，避免「11号」与 11号 对不上。"""
    text = str(name or "")
    for ch in "「」『』 \u3000":
        text = text.replace(ch, "")
    return text


def is_standard(item: dict, gacha_type: str) -> bool | None:
    """这只五星是不是常驻。非限定频段返回 None（没有歪的概念）。"""
    pool = LIMITED_BANNERS.get(gacha_type)
    if pool is None:
        return None
    name = _norm(item.get("name"))
    return any(_norm(x) == name for x in pool)



def _canon(gacha_type) -> str:
    key = str(gacha_type)
    return PITY_ALIAS.get(key, key)


@dataclass
class BannerStats:
    gacha_type: str
    total: int = 0
    five_star: list[dict] = field(default_factory=list)
    four_star_count: int = 0
    three_star_count: int = 0
    pity_cap: int | None = None

    def as_dict(self) -> dict:
        gaps = [item["pity"] for item in self.five_star]
        current = self.total - (self.five_star[-1]["index"] + 1) if self.five_star else self.total

        limited = [f for f in self.five_star if f.get("standard") is False]
        missed = [f for f in self.five_star if f.get("standard") is True]
        decided = len(limited) + len(missed)   # 只有能判定歪/UP 的才算分母

        # 连 UP / 连歪：只看能判定的那些，遇到无概念的频段整段跳过
        best_up = best_miss = cur_up = cur_miss = 0
        for item in self.five_star:
            if item.get("standard") is None:
                cur_up = cur_miss = 0
                continue
            if item["standard"]:
                cur_miss += 1
                cur_up = 0
                best_miss = max(best_miss, cur_miss)
            else:
                cur_up += 1
                cur_miss = 0
                best_up = max(best_up, cur_up)

        return {
            "gacha_type": self.gacha_type,
            "name": BANNER_ZH.get(self.gacha_type, self.gacha_type),
            "total": self.total,
            "five_star_count": len(self.five_star),
            "four_star_count": self.four_star_count,
            "three_star_count": self.three_star_count,
            "rate_5": round(len(self.five_star) / self.total, 4) if self.total else 0.0,
            "pity_cap": self.pity_cap,
            "current_pity": current,
            "pity_to_cap": (max(0, self.pity_cap - current) if self.pity_cap else None),
            "avg_pity": round(sum(gaps) / len(gaps), 1) if gaps else None,
            "best_pity": min(gaps) if gaps else None,
            "worst_pity": max(gaps) if gaps else None,
            # 歪 / UP
            "limited_count": len(limited) if decided else None,
            "standard_count": len(missed) if decided else None,
            "up_rate": round(len(limited) / decided, 4) if decided else None,
            "draws_per_up": round(self.total / len(limited), 1) if limited else None,
            "streak_up": best_up if decided else None,
            "streak_miss": best_miss if decided else None,
            "five_stars": self.five_star,
        }


def analyze(banners: list[dict]) -> dict:
    """把 ``/api/gacha`` 的 banners 变成统计结论。

    每个 banner 的 ``items`` 会按时间正序重排（接口本身是倒序），
    这样 ``pity`` 才是「距离上一个五星多少抽」。
    """
    out: list[dict] = []
    grand_total = 0
    grand_five = 0

    for banner in banners or []:
        gtype = _canon(banner.get("gacha_type"))
        stats = BannerStats(gacha_type=gtype, pity_cap=PITY_CAP.get(gtype))

        items = list(banner.get("items") or [])
        # 接口按时间倒序给；升序才能数 pity
        items.sort(key=lambda it: str(it.get("time") or ""))

        since_last = 0
        for index, item in enumerate(items):
            since_last += 1
            rarity = str(item.get("rarity") or "")
            if rarity == "5":
                stats.five_star.append({
                    "name": item.get("name"),
                    "time": item.get("time"),
                    "pity": since_last,
                    "index": index,
                    "item_type": item.get("item_type"),
                    # True = 歪了常驻, False = 中的当期, None = 该频段没有歪/UP 概念
                    "standard": is_standard(item, gtype),
                })
                since_last = 0
            elif rarity == "4":
                stats.four_star_count += 1
            else:
                stats.three_star_count += 1

        stats.total = len(items)
        grand_total += stats.total
        grand_five += len(stats.five_star)
        out.append(stats.as_dict())

    return {
        "banners": out,
        "total": grand_total,
        "five_star_total": grand_five,
        "overall_rate_5": round(grand_five / grand_total, 4) if grand_total else 0.0,
        "note": "只统计可观测的间隔与计数；软保底曲线无官方数据，不做推测",
    }
