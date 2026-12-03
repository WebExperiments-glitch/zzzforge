# 参考源码通读笔记

`G:\mihayou ZZZ\refs` 下 7 个仓库，共 69 万行。这份笔记记录**架构是什么、公式在哪、
哪些值得抄、哪些不值得**，避免下次重新翻。

## 仓库地图

| 仓库 | 行数 | 用途 |
|---|---:|---|
| **genshin-optimizer** | 690,907 | 公式权威源。`libs/zzz` 21 万行，MIT |
| ZZZ-main（yeci226） | 102,327 | TS 前端，配装/队伍界面逻辑 |
| ZenlessBuildOptimizer | 17,207 | Rust + Tauri，含驱动盘 OCR 导入 |
| ZZZeroUID | 16,515 | Python，米游社面板查询 |
| seelieEx | 5,401 | 米游社接口清单的出处 |
| ZZZStory | 3,946 | 驱动盘评分页 |
| nonebot-plugin-zzz-panel | 546 | 网页登录抓 Cookie |

## genshin-optimizer 的架构（一句话）

**标签式响应式公式图。** 每个角色/音擎/驱动盘是一个 *sheet*，往同一个图里注册 buff；
读取时按标签做图遍历求出最终值。核心在 `libs/zzz/formula/src/data/util/sheet.ts`。

```ts
const { perfectDodge } = allBoolConditionals(key)        // 声明条件
ownBuff.combat.crit_dmg_.add(                            // 注册 buff
  perfectDodge.ifOn(percent(dm.core.crit_dmg_))          // 条件成立才生效
)
ownBuff.combat.dmg_.addWithDmgType('basic', ...)         // 只对普攻生效
cmdGE(char.mindscape, 4, ...)                            // 影画门槛
```

三种注册目标：
- `own.X` —— 读自己的面板
- `ownBuff.X.add(...)` —— 给自己加
- `teamBuff.X.add(...)` —— 给全队加

**我们没有采用这套框架。** 它是为「任意队伍 + 任意配装 + 全角色遍历」设计的，
代价是抽象层很厚。我们的需求是「单角色 + 给定配装 → 一个数」，命令式 Panel 更直接、
更好审计。**值得抄的是领域知识，不是框架。**

## 公式清单（按可抄程度排序）

### 1. 普通伤害（已实现，逐项一致）

`formula/src/data/common/dmg.ts`

```
增伤区  1 + dmg_ + common_dmg_
增益区  1 + buff_
防御区  levelFactor / (max(def × (1 - defRed_ - defIgn_) × (1 - pen_) - pen, 0) + levelFactor)
抗性区  1 - enemyRes_ + enemyResRed_ + resIgn_
易伤区  1 + enemyDmgInc_ - enemyDmgRed_
失衡区  受击方 stun_ 与 unstun_ 二选一
暴击区  锐伤走 laceration_mult_，普通走 crit_mult_
```

防御区的 `levelFactor` 表是**下标即等级**的数组，第 61 项 = 794，与我们一致。

### 2. 锐化伤害（已实现）

`dmg.ts` 的 `laceration_mult_`，四种暴击口径逐项一致：

```
avg        (1 + min(CR,1)·L) × (1 + max(CR-1,0)·L)
crit       1 + L
doubleCrit (1 + L)²
nonCrit    1
```

### 3. 失衡值（已实现）

`formula/src/data/common/daze.ts`

```
dazeBuildup = base × impact × (1 + dazeInc_ - dazeRed_)
                   × (1 - enemyDazeRes_) × (1 + enemyDazeInc_ - enemyDazeRed_)
```

注意 **impact 是乘进失衡值里的**，不只是面板数字。已实现为 `calc_daze()`；
敌人失衡**阈值**不在我们分发的数据里，所以只给单次累积值，除以阈值才是次数。

### 4. 异常伤害（已实现）

`formula/src/data/common/prep.ts`

```
anomalyDmg = (base × anom_base_mult_ + anom_flat_dmg)
           × 异常暴击
           × 共用乘区（同普通伤害）
           × 防御区
           × (1 + 异常精通 × 0.01)
           × (1 + (等级 - 1) / 59)
```

**倍率表找到了**：`data/char/util.ts` 的 `anomalyMultipliers`
（`physical 7.13 / ice 5 / wind 12.5 / electric 1.25 / ether 0.625 / fire 0.5`）。
已实现为 `calc_anomaly()`；紊乱另有 `disorderTimeMultipliers` 与 `(10 - 秒数)` 衰减项。
仍未建模：能暴击的异常（`anom_crit_`）。

### 5. 异常积蓄（未实现）

`anomalyBuildup.ts`：`base × (异常掌控×0.01) × (1 + 积蓄效率) × (1 - 敌人积蓄抗性)`

## 关键概念：buff 带「招式类型」标签

这是我方**曾经漏掉、已修**的一点。

他们的增伤注册成 `addWithDmgType('basic', ...)`，只在计算普攻时生效。
我们的 `basic_dmg_` / `dash_dmg_` / `followup_dmg_` 等词条原本只是存进 `extra`，
伤害计算里根本没人读——**12 处词条全是死的**。

已加入 `calc_damage(..., skill_type=)`：指定招式类型后，对应的
`{skill_type}_dmg_` 才进增伤区。实测拂晓生花 2 件套：普攻 +15%，终结技 +0%。

## 属性全集对照

他们的 `baseStatKeys`：

```
atk  def  hp  impact  crit_  crit_dmg_  laceration_dmg_
pen_  anomProf  anomMas  enerRegen
```

我们已有全部对应（`laceration_dmg_` = 我们的 `sharp_crit_dmg`）。
**我们缺的**：`anom_crit_` / `anom_crit_dmg_`（异常暴击）、`sheerForce`（贯穿力）、
`enemyDefRed_`（减防，与穿透分开）。

## 数据结构：数值不在代码里

`libs/zzz/stats/src/allStat_gen.json` 是数据挖掘产物，每个音擎：

```json
"TheBrimstone": {
  "rarity": "S", "base_statkey": "atk", "base_statvalue": 46,
  "second_statkey": "atk_", "second_statvalue": 0.12,
  "phase": [{"params": [0.035, 8, 8, 0.5]}, ...]
}
```

`params` 是 R1–R5 的五档值，**连层数上限都在里面**。
我们转录音擎时用它交叉校验过。

## 剩下的可读部分（按优先级）

| 优先级 | 文件 | 为什么 |
|---|---|---|
| 高 | `data/char/sheets/*.ts`（每角色一文件） | 技能倍率、核心技、影画的实际建模 |
| 高 | `data/util/sheet.ts` 余下部分 | 条件如何作用于 UI 列表（`registerBuff`） |
| 中 | `libs/zzz/dm/src` | 数据挖掘管线的产物结构 |
| 中 | `libs/zzz/solver/src`（317 行） | 他们的配装求解器，对比我们的 optimize |
| 低 | `disc-scanner` | OCR 导入，体系不同 |

## 一句话结论

他们的**公式**可以逐项对照，已经对完三块（普通伤害、锐化、音擎）；
他们的**数值表**可以交叉校验，已经用在音擎转录上；
他们的**框架**不要抄，抽象成本远超我们的需求。


## 锋御资源循环：数值来源

从 `nanoka 3.4` 的 `detail/character/1601.json` 原文逐句抠出，不采用攻略站口径：

| 规则 | 原文 |
|---|---|
| 愿火/层 | 「每消除一层[残痕]，挽昼获得 40 点[愿火]」 |
| 愿火上限 | 「[愿火]最多获得 160 点」 |
| 聚锋消耗 | 「可消耗 120 点[愿火]发动[普通攻击：执旌·聚锋]」 |
| 残痕上限 | 「[残痕]最多叠加 3 层」 |
| 烬痕·关键招式 | 「积攒量等同于招式造成的实际伤害的 60%」 |
| 烬痕·全队毁伤 | 「也可使目标积攒等同于该次实际伤害 40% 的[烬痕]」 |
| 烬痕·其他锐伤 | 「积攒量等同于该次实际伤害的 30%」 |
| 全队增益 | 「[烬痕]积攒量额外提升 35%」 |
| 特殊追加 | 「附加量等同于…[烬痕]量的 80%，随后消除目标所有[烬痕]」 |

实现见 `src/zzzforge/armorer.py`。**没有做帧级排轴**：出手顺序、动画时长、切换代价
都不在数据集里，编出来的循环表只会误导。做的是账本——给定毁伤次数与各档伤害，
算出愿火、可开次数、烬痕存量与烬灭数值。
