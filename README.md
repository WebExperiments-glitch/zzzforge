# zzzforge

**绝区零（Zenless Zone Zero）可审计数值基础设施 —— 引擎 + HTTP 服务 + Web 客户端。**

给定配置，算出伤害，并把每一乘区摊开给你看。目标不是再做一个「伤害计算器」，而是做一层可以被校验、被脚本调用、被 AI agent 编排的**数值基础设施**。

```
MIT License · SemVer 0.3.0-rc.2 · Python 3.10+ · Node 20+
```

**在线试用**：<https://zzzforge.app.workbuddy.host/?sharecode=2WWXTIBKSS>

> ⚠️ **必须带 `?sharecode=2WWXTIBKSS` 才能打开。** 去掉这一串会返回「链接不完整」的 403 页面，那不是站点挂了。
> 首次访问后浏览器会记住授权，之后直接输域名也能进。

浏览器里能算伤害、跑驱动盘优化、查图鉴、按 UID 看展示栏角色。

---


## 仓库结构

这是**一个 monorepo**。三个部分共用一份契约、同一版本号，一起发版：

```
zzzforge/
+-- src/zzzforge/      引擎：面板、乘区、套装规则、数据层（零运行时依赖）
+-- server/            HTTP 服务：FastAPI，/api/calc、/api/optimize、
|                      UID 查询、米游社扫码登录、全量角色毕业诊断
+-- web/               React 18 + TS + Tailwind PWA 客户端
+-- tools/             取数与一致性夹具生成
+-- docs/CONTRACT.md   引擎与客户端之间的接口契约
+-- VERSIONING.md      版本规则（SemVer 2.0.0）
```

依赖方向是单向的：`web -> server -> 引擎`。伤害数学只在 `src/zzzforge` 里有一份实现。

## 为什么还要再造一个

社区已经有一百多个绝区零伤害计算器。它们的共同短板不是功能少，而是**结果不可验证**：

| 现状 | 后果 |
|---|---|
| 只输出一个总数，不显示乘区 | 数字对不上时无法定位是哪一项错 |
| 套装效果硬编码在 UI 里 | 版本一改就失真，且无法被第三方引用 |
| 用贪心算法配词条 | 数学上不保证最优，且差距可以很大 |
| 只覆盖直伤 | 异常/紊乱已补；二次暴击与锋御资源循环仍缺 |

关于贪心到底差多少，有实测数据。ITB 2026 那篇以《艾尔登法环》为对象的论文，用 568 件装备做对照：

| 预算 W | 精确 DP | 贪心 | 差距 |
|---:|---:|---:|---:|
| 8 | 11.0 | 10.0 | 9.1% |
| 20 | 25.0 | 15.0 | **40.0%** |
| 60 | 43.0 | 15.0 | **65.1%** |

贪心在 W≥20 之后完全停滞。所以 zzzforge 的第一原则是：**先把伤害算准，且算得可审计**；优化器在准的引擎之上做，而不是替代它。

## 现在能做什么

- **面板精确复算**：`base + growth × (L−1) + 突破档 + 核心技`，62 个代理人全部落在整数 ±0.5 内（见 `tests/test_golden.py`，这是回归测试，不是宣传语）
- **音擎被动（S 级全覆盖）**：52 把全部转录，按精炼 1-5 缩放。30 把无条件直接计入；
  22 把条件型用声明式 `when` 表达——`stacks`（按层数，默认满层）、`stack_at:N`（到层数才生效）、
  `flag:<name>`（调用方声明才生效）。仍无法建模的机制（锐化/贯穿伤害、元素专属减抗、紊乱）
  逐条写在 `unmodeled` 里，不猜。CLI 用 `--wengine-stacks` / `--wengine-flag` 控制。
- **核心技加成**：按等级分档取值，单位由记录自带的 `format` 决定（带 `%` 的 ÷10000，能量回复 ÷100）；默认开启，对齐游戏内面板
- **八乘区拆分**：基础伤害、增伤、暴击、防御、抗性、失衡易伤、贯穿，每项都打印公式与代入值
- **四种暴击口径**：`avg` / `crit` / `nonCrit` / `doubleCrit`
- **锋御资源循环（账本模型）**：残痕→毁伤→愿火→聚锋→烬痕→烬灭。
  每层残痕 40 愿火（上限 160）、120 愿火开一次执旌·聚锋；烬痕按招式类别积攒
  （关键招式 60% / 全队毁伤 40% / 其他锐伤 30%，全队增益 ×1.35），烬灭为**真实伤害**。
  这是账本不是排轴——帧级循环需要出手顺序与动画时长，不在数据集里，不猜。
  CLI `zzzforge armorer`，API `POST /api/armorer`
- **异常 / 紊乱伤害**：异常伤害 = 元素系数 × 攻击力 × 增伤区 × 防御区 × 抗性区 × 失衡区
  × (1 + 异常精通 × 1%) × (1 + (等级-1)/59)；紊乱额外带时间衰减项。
  系数取 frzyc `data/char/util.ts` 的 `anomalyMultipliers`（物理 7.13 / 冰 5 / 风 12.5 /
  电 1.25 / 以太 0.625 / 火 0.5）。CLI `--anomaly <元素>` / `--disorder <元素>`
- **失衡值**：`失衡倍率 × 冲击力 × (1 + 失衡加成) × (1 - 敌方失衡抗性) × (1 + 敌方失衡易伤)`。
  注意乘的是**冲击力**不是攻击力，敌方失衡抗性与伤害抗性是两个轴。CLI `--stun-ratio`，API `stun_ratio`
- **锐化伤害（锋御）**：倍率乘防御力而非攻击力；暴击走独立的锐暴属性（数据里 150%），
  暴击率超 100% 的部分参与第二次锐暴判定 —— 公式与 frzyc 的 `laceration_mult_` 逐项一致
- **锐伤双因子**：`(1 + min(CR,1)·L) × (1 + max(CR−1,0)·L)`，暴击率超过 100% 的部分真实参与计算，不需要为特定角色写特例
- **30 套驱动盘规则**：从游戏内中文描述转成声明式条件 + 效果，2 件套数值 30/30 与独立实现逐条对齐
- **面板阈值不动点**：折枝剑歌 / 山大王 / 荆棘玫瑰这类"套装改面板、面板决定套装"的循环，迭代到稳定
- **机器可读输出**：`--json` 给 agent、脚本、CI 用

## 现在还不能做什么

明确写出来，避免误解：

| 缺什么 | 影响 |
|---|---|
| 驱动盘主副词条 | 引擎本身还只能按套装算；主副词条实现在 `server/` 侧的 `discstats` 里，尚未下沉 |
| 求解器 | 引擎没有 `optimize` 子命令（HTTP 服务侧有） |
| 异常暴击 | 能暴击的异常（如部分角色）走 `anom_crit_`，未建模 |
| 锋御的资源机制 | 残痕 / 毁伤 / 愿火 / 烬痕（真实伤害结算）未建模，只算招式伤害 |
| 暴伤转暴击率 | 锋御「初始暴伤按 0.35% 转暴击率」未建模 |
| 音擎被动的条件部分 | 无条件属性已计入；触发类（命中后 / 后场 / 叠层）与锐化伤害、元素专属减抗仍未建模 |
| 队伍增益 | 单人计算，队友 buff 未进乘区 |
| 排轴 | 无 |

## 快速开始

zzzforge **不分发游戏数据**。先自己取一份（见「数据政策」）：

```bash
git clone https://github.com/WebExperiments-glitch/zzzforge.git
cd zzzforge

# 引擎
pip install -e .
python tools/fetch_dataset.py --out data/nanoka

# HTTP 服务（可选，Web 客户端需要）
pip install -e ./server

# Web 客户端（可选）
cd web && pnpm install && pnpm build && cd ..
```

只用 CLI 的话，后面两步可以跳过。完整启动：

```bash
python -m zzzweb --port 8000 --data-dir data/nanoka --web-dist web/dist
```

然后：

```bash
# 面板
zzzforge --data-dir data/nanoka panel --char 安比

# 伤害 + 乘区明细（328.6% = 安比特殊技一段，raw damage_percentage 32860 ÷ 100）
zzzforge --data-dir data/nanoka dmg \
  --char 安比 --wengine 霰落星殿 \
  --disc "ThunderMetal:4,WoodpeckerElectro:2" \
  --flag enemyState \
  --skill 328.6 --enemy boss60weak
```

输出：

```
[安比 + 霰落星殿 (R1)] Lv60  电  击破
------------------------------------------------------------------
  基础攻击力            1,402.5  角色 659.0 + 音擎 743.5
  攻击力加成             +28.0%
  攻击力              1,795.1
  生命值              7,500.7
  防御力                612.6
  暴击率                37.0%
  暴击伤害               50.0%
  穿透率                 0.0%
  穿透值                  0.0
  冲击力                136.0
  异常掌控                94.0
  异常精通                93.0
  能量回复                1.20
  增伤                  0.0%
  electric_dmg_       10.0%

[乘区明细] boss60weak  Lv60 boss, -20% weakness, stunned
------------------------------------------------------------------
  基础伤害区               5,898.8   1795.1 x 329%
  增伤区           x      1.1000   1 + 10.0%
  暴击区           x      1.1850   1 + 37.0% x 50.0%
  防御区           x      0.4545   794 / (952.80 + 794)
  抗性区           x      1.2000   1 - (-20%)
  失衡易伤区         x      1.5000   stunned x1.50
------------------------------------------------------------------
  期望伤害                  6,291
```

注意 `角色 659.0` —— 游戏内画面显示的就是这个数（成长 584 + 核心技 75）。
要拿不带核心技的成长值，加 `--no-core`。

## 命令

| 命令 | 作用 |
|---|---|
| `panel` | 面板各项 |
| `dmg` | 伤害与乘区明细 |
| `chars` / `weapons` / `monsters` | 列出实体，支持 `--filter` |
| `sets` | 列出 30 套驱动盘 key（不需要外部数据） |

通用参数：

| 参数 | 说明 |
|---|---|
| `--data-dir PATH` | 数据集根目录；也可用 `$ZZZFORGE_DATA` |
| `--char` | 名称或 ID，中英文与 codename 都可 |
| `--wengine` / `--phase` | 音擎与精炼等级 |
| `--disc "Key:4,Key2:2"` | 套装与件数，穿 4 件自动含 2 件效果 |
| `--flag KIND` | 断言规则条件成立，可重复，如 `--flag skillCrit` |
| `--stacks N` | 叠层类套装的层数 |
| `--crit avg\|crit\|nonCrit\|doubleCrit` | 暴击口径 |
| `--json` | 机器可读输出 |

## 给 AI 用：MCP 服务

除了 CLI 和 HTTP，引擎还能作为 **MCP 服务**被 AI agent 直接调用——这是本项目
一开始就想做的形态：agent 查数据、算数值、给解释，人只看结论。

```bash
pip install "zzzforge[mcp]"
zzzforge-mcp                      # stdio 传输
```

接入任意支持 MCP 的客户端（Claude Desktop / WorkBuddy / Cursor 等），配置：

```json
{
  "mcpServers": {
    "zzzforge": {
      "command": "zzzforge-mcp",
      "env": { "ZZZFORGE_DATA": "/path/to/data/nanoka" }
    }
  }
}
```

也可以直接 `python -m zzzforge.mcp_server`，省掉入口脚本。

**8 个工具：**

| 工具 | 作用 |
|---|---|
| `list_agents` | 按中/英文名或 id 检索代理人 |
| `get_agent` | 属性、职业、全部技能倍率与失衡倍率、推荐配装 |
| `list_disc_sets` | 32 套驱动盘键名 |
| `calc_damage` | 直伤 + 乘区明细（锋御自动切防御力/锐化） |
| `calc_anomaly` | 异常 / 紊乱伤害 |
| `calc_daze` | 单次失衡值 |
| `armorer_ledger` | 锋御资源账本（愿火/烬痕/烬灭） |
| `check_sets` | 核对配装与推荐方案的偏差 |

设计上做了三件事让 agent 好用：工具描述写清「什么时候用、参数怎么填」；
返回结构小而稳（不把 65 个角色的全量数据甩回去）；**错误作为数据返回**
（`{"ok": false, "error": ..., "hint": ...}`），agent 能据此自我修正而不用处理异常。

典型的 agent 链路：

```
list_agents("挽昼") → get_agent("挽昼") → 取一个技能的 mv
  → calc_damage("挽昼", 170.2, "蜃炎梦火", 1, "MonumentOfTheStar:4")
  → 解释：倍率作用于防御力、锐暴 150%、缺哪一件套装
```

## 数据政策

**本仓库不含任何游戏数据。**

角色、音擎、驱动盘、怪物数值的著作权属于米哈游。仓库里只有两类东西：

1. **代码**（MIT）
2. **`src/zzzforge/data/disc-sets.json`** —— 30 套驱动盘规则的结构化改写，我们自己从描述文本翻译而来；每条保留 `raw` 原文仅为可校验性，用于证明翻译没有走样

取数方式二选一：

```bash
# A. 从公开镜像拉（推荐）
python tools/fetch_dataset.py --out data/nanoka

# B. 用你自己的解包结果，只要目录结构对得上
zzzforge --data-dir /path/to/your/dump dmg ...
```

`tools/fetch_dataset.py` 默认指向 `static.nanoka.cc`。选它是因为原先的 `hakush.in` 已于 2026 年初关站——**单一数据源一定会断供**，所以脚本的 `--base` 是可换的，目录结构是唯一契约。

## 校验

```bash
pip install -e ".[dev]" -e ./server
export ZZZFORGE_DATA="$PWD/data/nanoka"

pytest -q                  # 引擎 23 项
cd server && pytest -q && cd ..   # HTTP 层 20 项
cd web && pnpm typecheck && cd ..
```

引擎测试分三层：

- `test_units.py` —— 纯函数，无需数据。锁住防御区口径、穿透顺序、锐伤双因子、30 套 2 件套数值
- `test_golden.py` —— 需要数据集。检查安比 Lv60 逐项手算值，以及"全部代理人都落在整数 ±0.5 内"这条结构性质
- `test_conformance.py` —— 校验 `tests/fixtures/golden_cases.json` 未过期

第二条是能在不解包的前提下拿到的最强校验：线性成长模型若少一项，误差会立刻超过 0.5。

第三条是对外的：`golden_cases.json` 是**任何第三方实现的验收标准**。如果你用 TypeScript 重写了引擎，跑过这 27 个用例（容差 1e-6）才算对。接口与常量表见 [docs/CONTRACT.md](docs/CONTRACT.md)。

## 路线图

| 阶段 | 内容 |
|---|---|
| v0.2 | 驱动盘主副词条、音擎被动、`optimize` 子命令（分组 DP + 支配剪枝） |
| v0.3 | 二次暴击与帧级排轴 |
| v0.4 | 队伍增益进乘区、配队搜索 |
| v0.5 | MCP server：`query_agent` / `solve_build` / `explain` |
| v1.0 | 排轴（有限视距 MDP） |

算法选型依据：词条分配是**随机背包**问题，精确解用 DP / 分支限界；MCTS 的正确战场是**排轴**（出手顺序），不是词条——这一点在 CHI 2024 的 GW2 实证研究里有直接证据。

## 贡献

最需要人手的地方是**规则翻译**：角色影画、核心技、音擎被动的中文文本要变成可执行条件，且每条都要有校验。如果你发现某套规则算错了，最有用的报告格式是：

```
角色 / 套装 / 技能段：
期望值：X
实际值：Y
来源（游戏内截图或描述原文）：
```

## 许可

MIT，见 [LICENSE](LICENSE)。第三方声明与商标说明见 [NOTICE.md](NOTICE.md)。

本项目是非官方粉丝作品，与米哈游 / HoYoverse 无关联。
