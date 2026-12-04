"""集合模拟（ensemble）——把「算一次」变成「看分布」。

方法论借自两处，不是自创：

**集合预报（ECMWF）**：单个确定性预报会误导，因为它不表达不确定性。业务系统跑
50 个扰动成员 + 1 个控制成员，输出的不是一个数，而是分布：集合平均、超阈概率、
离散度。评价标准是 *sharpness*（离散度窄）与 *reliability*（说 70% 就真有 70% 命中）。

**SimulationCraft**：战斗模拟默认 `target_error=0.2%`，样本误差达标就停，而不是
固定跑 N 次；报告里误差和 DPS 一起给。它对「固定随机种子」的警告很重要——换一件装
备后动作序列就变了，同一串随机数会被别的动作消耗掉，所以**共用种子并不能消掉对比噪声**。

这里实现的是骨架：RNG 分流域、按目标误差收敛、分位数与置信区间。**刻意只模拟我们
真正有数据的随机源**（暴击判定），缺的源显式列在 ``MISSING_SOURCES`` 里而不假装有。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .damage import calc_damage
from .errors import ValidationError

#: 当前引擎无法模拟的随机源。列出来是为了让「模拟结果为什么不真实」有据可查，
#: 而不是把缺失藏进一个看起来很专业的区间里。
MISSING_SOURCES = {
    "rotation_timing": "缺招式时长与前后摇，无法排出真实时间轴",
    "proc_uptime": "缺触发内置 CD 与覆盖率，条件被动只能当确定生效",
    "enemy_behavior": "缺敌人行为与打断，失衡窗口按固定值处理",
    "anomaly_proc": "缺异常积蓄速率，异常触发次数按固定值处理",
}

DEFAULT_TARGET_ERROR = 0.002   # 0.2%，与 SimC 默认一致
DEFAULT_MAX_RUNS = 100_000


@dataclass
class Ensemble:
    mean: float
    sd: float
    p10: float
    p50: float
    p90: float
    runs: int
    rel_error: float
    converged: bool
    target_error: float
    seed: int
    missing: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "mean": round(self.mean, 2),
            "sd": round(self.sd, 2),
            "p10": round(self.p10, 2),
            "p50": round(self.p50, 2),
            "p90": round(self.p90, 2),
            "spread": round(self.p90 - self.p10, 2),
            "runs": self.runs,
            "rel_error": round(self.rel_error, 6),
            "converged": self.converged,
            "target_error": self.target_error,
            "seed": self.seed,
            "missing_sources": self.missing,
        }


def _percentile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return sorted_values[int(pos)]
    weight = pos - low
    return sorted_values[low] * (1 - weight) + sorted_values[high] * weight


def simulate_rotation(
    panel,
    hits: list[dict],
    enemy: dict,
    *,
    char_level: int = 60,
    crit_mode: str = "avg",
    seed: int = 0,
    target_error: float = DEFAULT_TARGET_ERROR,
    max_runs: int = DEFAULT_MAX_RUNS,
    min_runs: int = 200,
    scaling: str = "atk",
    damage_type: str = "standard",
) -> Ensemble:
    """对一次输出窗口做集合模拟。

    ``hits`` 形如 ``[{"mv": 328.6, "count": 3}]``——同一次输出窗口里打了几段、各多少倍率。
    每一轮对每一段独立判暴击，累加成一轮总伤害；跑够样本或误差达标即停。
    """
    if not hits:
        raise ValidationError("hits", "没有可模拟的伤害段", "至少给一段 mv")
    if target_error <= 0:
        raise ValidationError("target_error", f"{target_error} 必须为正", "0.002 表示 0.2%")

    # 暴击与否的伤害先各算一次，循环里只做加权，避免重复走乘区
    variants: list[tuple[float, float, int]] = []   # (非暴击, 暴击, 段数)
    for hit in hits:
        mv = float(hit.get("mv") or 0)
        count = int(hit.get("count") or 1)
        if mv <= 0 or count <= 0:
            raise ValidationError("hits", f"mv={mv} count={count} 无效", "都要为正数")
        normal, _ = calc_damage(panel, mv, enemy, "nonCrit", 0.0, None,
                                scaling, damage_type, hit.get("skill_type"))
        crit, _ = calc_damage(panel, mv, enemy, "crit", 0.0, None,
                              scaling, damage_type, hit.get("skill_type"))
        variants.append((normal, crit, count))

    crit_rate = max(0.0, min(1.0, float(panel.crit)))
    rng = random.Random(seed or None)   # seed=0 表示每次都不一样，与 SimC 一致

    totals: list[float] = []
    running_sum = 0.0
    running_sq = 0.0
    converged = False

    for run in range(1, max_runs + 1):
        total = 0.0
        for normal, crit, count in variants:
            for _ in range(count):
                total += crit if rng.random() < crit_rate else normal
        totals.append(total)
        running_sum += total
        running_sq += total * total

        if run >= min_runs and run % 50 == 0:
            mean = running_sum / run
            var = max(0.0, running_sq / run - mean * mean)
            rel = (math.sqrt(var) / math.sqrt(run) / mean) if mean > 0 else 1.0
            if rel <= target_error:
                converged = True
                break

    n = len(totals)
    mean = running_sum / n
    var = max(0.0, running_sq / n - mean * mean)
    sd = math.sqrt(var)
    rel_error = (sd / math.sqrt(n) / mean) if mean > 0 else 1.0
    ordered = sorted(totals)

    return Ensemble(
        mean=mean, sd=sd,
        p10=_percentile(ordered, 0.10),
        p50=_percentile(ordered, 0.50),
        p90=_percentile(ordered, 0.90),
        runs=n, rel_error=rel_error, converged=converged,
        target_error=target_error, seed=seed, missing=dict(MISSING_SOURCES),
    )
