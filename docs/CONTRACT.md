# 引擎契约

本文件定义 **zzzforge 引擎** 与 **前端 / 后端 / 任何第三方实现** 之间的边界。
只要按这里写的对接，两边不会漂。

---

## 0. 一条铁律

**伤害数学只有一份实现。**

Web 层不得重写乘区公式、不得自己推主副词条成长、不得自己判套装条件。它们只做三件事：收集输入、调用引擎、呈现结果。

原因不是洁癖。两套实现必然在某个边界条件上分叉（暴击溢出、穿透顺序、阈值套装的循环依赖），而分叉**不会报错**——它只会让页面上那个数字慢慢变得不可信，且没人能定位是哪一侧错。

如果确实需要非 Python 实现（例如纯前端计算），必须通过第 5 节的一致性夹具。

## 1. 三种接入方式

| 场景 | 方式 | 说明 |
|---|---|---|
| 后端是 Python | `import zzzforge` | 直接调函数，零开销 |
| 后端是 Node / Go / 其他 | 子进程 `zzzforge ... --json` | 引擎是纯计算，无状态，天然可进程隔离 |
| 需要给 AI agent 用 | MCP server（v0.5 路线图） | 同一批操作暴露成工具 |

子进程方式示例：

```bash
zzzforge --data-dir data/nanoka dmg \
  --char 安比 --wengine 霰落星殿 --phase 1 \
  --disc "ThunderMetal:4,WoodpeckerElectro:2" \
  --flag enemyState --skill 2500 --enemy boss60weak --json
```

## 2. 单位约定（最容易被搞错的部分）

**数据集用定点整数，引擎输出用小数。** 两侧不要混。

| 数据 | 存储形式 | 换算 | 例 |
|---|---|---|---|
| 角色成长 | 整数 | `÷ 10000` | `attack_growth: 54230` → 5.423 |
| 基础暴击 | 整数 | `÷ 10000` | `crit: 500` → 0.05 |
| 能量回复 | 整数 | `÷ 100` | `sp_recover: 120` → 1.20 |
| 技能倍率 | 整数 | **`÷ 100`** | `damage_percentage: 3120` → **31.2%** |
| 音擎成长率 | 整数 | `÷ 10000` | `rate: 94090` → 9.409 |
| 驱动盘百分比词条 | 整数 | `÷ 10000` | `480` → 4.8% |
| 核心技 `extra` 值 | 整数 | 看 `format`：含 `%` → `÷10000`；能量回复 → `÷100`；否则原值 | `600` + `{0:0.#%}` → 6% |
| 引擎输出的 `panel.crit` | 小数 | 已经是 0.37 表示 37% | — |
| 引擎输出的 `skill_mv` | 百分数 | `31.2` 表示 31.2% | — |

> **勘误（2026-11-30）**：本文早期版本写作「`3120` → 312%」，是十倍误差。
> 正确口径以 `damage_percentage / 100` 为准：安比普攻一段 `3120` = 31.2%，
> 四段 `23910` = 239.1%，特殊技 `32860` = 328.6%。

CLI 的 `--dmg-bonus` 是**百分数**（`30` = +30%），HTTP API 的 `extra_dmg_bonus`
是**小数**（`0.3` = +30%）。两者不一致是历史遗留，调用时注意区分。

枚举在中文数据集里返回的是中文（`"电属性"`），英文数据集返回英文（`"Electric"`）。引擎内部统一归一成 `physical / fire / ice / electric / ether / wind / frost / lumiflux`，输出 JSON 里的 `element` 就是这个归一值，前端直接用。

## 3. 请求模型

一个配装请求由这些字段唯一确定：

```ts
type BuildRequest = {
  char: string;              // id / 中文名 / 英文名 / codename 均可
  level: number;             // 1-60
  wengine?: string | null;   // 空表示不带音擎
  wengine_level?: number;    // 默认 60
  phase?: number;            // 精炼 1-5，默认 1
  discs: { key: string; count: 2 | 4 }[];  // key 见 zzzforge sets
  flags: string[];           // 条件断言，见第 6 节
  stacks?: number;           // 叠层类套装层数，默认 1
};

type DamageRequest = BuildRequest & {
  skill_mv: number;          // 百分数
  enemy: string;             // 预设名，见 zzzforge 内置 ENEMY_PRESETS
  crit_mode: "avg" | "crit" | "nonCrit" | "doubleCrit";
  extra_dmg_bonus_pct: number;
};
```

`flags` 是**显式断言**，不是引擎自动推断。比如「敌人处于属性异常状态」这件事引擎无法从配装推出来，必须由调用方声明 `enemyState`。这是有意的：宁可少算，不要假装知道。

## 4. 响应模型

`panel` 命令输出：

```json
{
  "agent": "安比", "level": 60,
  "element": "electric", "specialty": "stun",
  "panel": {
    "base_atk": 1327.457, "atk_pct": 0.28, "atk": 1699.14496,
    "hp": 7500.7134, "defence": 612.6038,
    "crit": 0.37, "crit_dmg": 0.5,
    "pen_rate": 0.0, "pen": 0.0,
    "impact": 118.0, "anom_mas": 94.0, "anom_prof": 93.0,
    "ener_regen": 1.2, "dmg_bonus": 0.0,
    "extras": { "electric_dmg_": 0.1 }
  },
  "sets": [{ "key": "ThunderMetal", "count": 4, "stats": ["electric_dmg_", "atk_"] }]
}
```

`dmg` 命令在上面的基础上增加：

```json
{
  "zones": [
    { "name": "base", "value": 42478.624, "detail": "1699.1 x 2500%" },
    { "name": "damage_bonus", "value": 1.1, "detail": "1 + 10.0%" },
    { "name": "crit", "value": 1.185, "detail": "1 + 37.0% x 50.0%" },
    { "name": "defence", "value": 0.4545454545, "detail": "794 / (952.80 + 794)" },
    { "name": "resistance", "value": 1.2, "detail": "1 - (-20%)" },
    { "name": "stun_vulnerability", "value": 1.5, "detail": "stunned x1.50" }
  ],
  "damage": 45303.45
}
```

**`zones` 是产品的一部分，不是调试信息。** 页面上应该逐项展开，这是这个项目相对其他计算器的核心差异。`name` 是稳定的 ASCII key，显示文案由前端按语言映射（引擎自带 zh/en 两套，见 `render.py` 的 `LABELS`）。

`detail` 是给人看的代入过程，可以原样展示，但不保证格式稳定——不要解析它。

## 5. 一致性夹具（任何移植都必须通过）

`tests/fixtures/golden_cases.json` —— 27 个固定用例，覆盖面板 / 套装条件 / 四种暴击口径 / 抗性 / 失衡 / 叠层 / 阈值套装。

容差 **1e-6 相对误差**。

TypeScript 侧断言示例：

```ts
import cases from "../zzzforge/tests/fixtures/golden_cases.json";

for (const c of cases.cases) {
  const out = compute(c.input);           // 你的实现
  for (const [k, want] of Object.entries(c.expect.panel)) {
    const got = (out.panel as any)[k];
    if (Math.abs(got - (want as number)) > 1e-6 * Math.max(1, Math.abs(want as number)))
      throw new Error(`${c.id}.panel.${k}: got ${got}, want ${want}`);
  }
  if (c.expect.damage != null) {
    assertClose(out.damage, c.expect.damage, `${c.id}.damage`);
  }
}
```

夹具由 `python tools/gen_golden.py` 生成。**引擎一改必须重跑**——`tests/test_conformance.py` 会在夹具过期时失败，防止对外发布的是旧数字。

## 6. 驱动盘常量（已验证，不要自己再推一遍）

来源：`frzyc/genshin-optimizer` 的 `libs/zzz/consts/src/disc.ts`（MIT），与游戏内数值一致。

### 6.1 副词条单次强化值

| 词条 | B | A | S |
|---|---:|---:|---:|
| 生命值 | 39 | 79 | 112 |
| 攻击力 | 7 | 15 | 19 |
| 防御力 | 5 | 10 | 15 |
| 生命值% | 1% | 2% | 3% |
| 攻击力% | 1% | 2% | 3% |
| 防御力% | 1.6% | 3.2% | 4.8% |
| 穿透值 | 3 | 6 | 9 |
| 暴击率 | 0.8% | 1.6% | **2.4%** |
| 暴击伤害 | 1.6% | 3.2% | **4.8%** |
| 异常精通 | 3 | 6 | 9 |

### 6.2 主词条满级值（S 为 +15）

| 词条 | B | A | S |
|---|---:|---:|---:|
| 生命值 | 734 | 1468 | 2200 |
| 攻击力 | 104 | 212 | 316 |
| 防御力 | 60 | 124 | 184 |
| 生命/攻击/防御% | 10% | 20% | 30% |
| 防御力% | 16% | 32% | 48% |
| 暴击率 | 8% | 16% | 24% |
| 暴击伤害 | 16% | 32% | 48% |
| 穿透率 | 8% | 16% | 24% |
| 属性伤害 | 10% | 20% | 30% |
| 异常掌控 | 10% | 20% | 30% |
| 能量自动回复 | 20% | 40% | 60% |
| 冲击力 | 6% | 12% | 18% |
| 异常精通 | 32 | 60 | 92 |

### 6.3 等级缩放

```
value(level) = maxValue × (0.25 + 0.75 × level / maxLevel)
maxLevel:  S = 15   A = 12   B = 9
```

+0 时是满级值的 25%，线性上升到 100%。

### 6.4 副词条条数

```
S: 初始 3-4 条，共 5 次强化
A: 初始 2-3 条，共 4 次强化
B: 初始 1-2 条，共 3 次强化
```

### 6.5 部位 → 主词条

| 部位 | 可选主词条 |
|---|---|
| 1 | 生命值 |
| 2 | 攻击力 |
| 3 | 防御力 |
| 4 | 生命%/攻击%/防御%/暴击率/暴击伤害/异常精通 |
| 5 | 生命%/攻击%/防御%/六种属性伤害 |
| 6 | 生命%/攻击%/防御%/异常掌控/冲击力/能量自动回复 |

### 6.6 核心技加成（`extra_level`）

每个角色的核心技按等级分 6 档，**每档重复的是该阶段的累计值**，不是增量。取值规则：

```
选第一个 max_level >= 当前等级 的档位，直接用它的 extra 值
```

单位由记录自带的 `format` 决定，不要按属性名猜：

| `format` | 处理 | 例 |
|---|---|---|
| 含 `%` | `÷ 10000` | 照 `生命值 600` + `{0:0.#%}` → HP +6% |
| 属性为「基础能量自动回复」 | `÷ 100` | 妮可 `12` → 能量回复 +0.12 |
| 其它 | 原值 | 安比 `冲击力 18` → +18 冲击力 |

62 个角色实际出现的字段只有 11 种组合：

| 属性 | format | 目标 |
|---|---|---|
| 基础攻击力 | `{0:0.#}` | `char_base_atk` |
| 冲击力 | `{0:0.#}` | `impact_flat` |
| 异常掌控 | `{0:0.#}` | `anom_mas_flat` |
| 异常精通 | `{0:0}` | `anom_prof_flat` |
| 生命值 | `{0:0.#%}` | `hp_pct` |
| 生命值 | `{0:0}` | `hp_flat` |
| 攻击力 | `{0:0.#%}` | `atk_pct` |
| 暴击率 | `{0:0.#%}` | `crit` |
| 暴击伤害 | `{0:0.#%}` | `crit_dmg` |
| 穿透率 | `{0:0.#%}` | `pen_rate` |
| 基础能量自动回复 | `{0:0.##}` | `ener_regen_base`（÷100） |

**默认包含核心技**，因为游戏内面板就是这么显示的（安比 60 级显示 659，而非 584）。
CLI 用 `--no-core` 关闭；API 用 `core_bonus: false`。两者必须与计算器用同一个开关，
否则会出现「图鉴 659、计算器 584」这种前后不一致。

## 7. 数据集布局

```
<data-dir>/
  character.json            # 索引：{id: {zh, en, codename, ...}}
  weapon.json  equipment.json  bangboo.json  monster.json
  detail/
    character/<id>.json     # 完整记录：stats / level（突破档）/ 技能
    weapon/<id>.json
```

`zzzforge --data-dir` 或 `$ZZZFORGE_DATA` 指定；获取用 `python tools/fetch_dataset.py --out <dir>`。

**仓库不包含游戏数据。** 前端要用图标、立绘，属于 Web 层自己解决的事（见第 8 节）。

## 8. 已知坑

1. **图片端点按文件名寻址，不是按实体 ID。** 正确形式是
   `https://static.nanoka.cc/assets/zzz/<basename>.webp`，`<basename>` 直接取自数据集记录里的 `icon` 字段（角色的 `icon` 就是 `"IconRole01"`，由 `UI/Sprite/.../IconRole01.png` 去掉路径与扩展名得到）。
   实测：`IconRole01.webp` → 200 / 207 KB，`IconRoleSelect01.webp` → 200 / 22 KB。
   **按数字 ID 拼（`1011.webp`）会 404** —— 这是最容易踩的一步。
   另：站点自己 HTML 里引用的 `/assets/favicon.png` 本身是 404，不要照抄。
2. **穿 4 件自动含 2 件效果**。引擎已处理，前端不要重复叠加。
3. **6 套套装依赖自身面板阈值**（折枝剑歌、山大王、荆棘玫瑰等）。引擎迭代到不动点，前端不要自己判——只要传 `flags`。
4. **`flags` 必须显式传**。引擎不会猜「敌人是否处于异常状态」。
5. **`detail` 字段是给人读的**，格式会变，不要用正则解析它。

## 9. 分工

| 归属 | 内容 |
|---|---|
| 引擎（本仓库） | 面板、乘区、套装规则、数据层、一致性夹具、MCP |
| Web 层（另一侧） | 页面、交互、状态、账号与存档、部署、图标资源 |

接口变更走这里：先改本文件，再改引擎，重跑 `gen_golden.py`，最后通知 Web 侧更新夹具。
