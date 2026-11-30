// Minimal zh → en UI string table. Keys are the Chinese labels themselves.
const EN: Record<string, string> = {
  // nav
  '首页': 'Home', '伤害计算': 'Calculator', '驱动盘优化': 'Optimizer', '图鉴': 'Codex', '配队': 'Teams',
  '抽卡记录': 'Gacha Log', '玩家查询': 'Player Lookup', '账号体检': 'Account Checkup', '设置': 'Settings',
  // common
  '代理人': 'Agents', '音擎': 'W-Engines', '驱动盘': 'Drive Discs', '邦布': 'Bangboo', '敌人': 'Enemies',
  '等级': 'Lv.', '等级上限': 'Max Lv.', '检索': 'Search', '全部': 'All', '稀有度': 'Rarity', '属性': 'Element', '阵营': 'Camp',
  '职业': 'Specialty', '选择': 'Select', '更换': 'Change', '移除': 'Remove', '应用': 'Apply', '应用配装': 'Apply Build',
  '重置': 'Reset', '确认': 'Confirm', '取消': 'Cancel', '保存': 'Save', '导出': 'Export', '导入': 'Import', '清空': 'Clear',
  '复制': 'Copy', '已复制': 'Copied', '加载中': 'Loading', '重试': 'Retry', '暂无数据': 'No data', '无': 'None',
  '最近计算': 'Recent Calculations', '暂无记录': 'No records yet', '数据版本': 'Data Version', '数据源': 'Data Source',
  '核心加成': 'Core Bonus', '暴击模式': 'Crit Mode', '额外伤害加成': 'Extra DMG Bonus', '技能等级': 'Skill Lv.',
  '技能倍率': 'Skill Multiplier', '目标敌人': 'Target Enemy', '预设': 'Preset', '怪物': 'Monster', '防御力': 'DEF',
  '抗性': 'RES', '失衡易伤': 'Stun Multiplier', '处于失衡': 'Stunned', '层数': 'Stacks', '触发条件': 'Conditions',
  '面板': 'Panel', '伤害': 'Damage', '乘区明细': 'Damage Zones', '套装效果': 'Set Bonuses', '启用': 'Enabled',
  '未启用': 'Inactive', '示例背包': 'Demo Inventory', '目标套装': 'Target Sets', '四件套': '4-pc', '二件套': '2-pc',
  '锁定': 'Lock', '开始优化': 'Optimize', '优化结果': 'Results', '较基准提升': 'vs. Baseline', '组合数': 'Combinations',
  '耗时': 'Time', '剪枝': 'Pruned', '背包': 'Inventory', '添加驱动盘': 'Add Disc', '编辑驱动盘': 'Edit Disc',
  '主词条': 'Main Stat', '副词条': 'Sub Stats', '强化次数': 'Rolls', '套装': 'Set', '部位': 'Slot', '不可用': 'Unavailable',
  '配装建议': 'Recommended Build', '推荐套装': 'Recommended Sets', '推荐词条': 'Recommended Stats', '使用此配装': 'Use This Build',
  '技能': 'Skills', '影画': 'Cinema', '核心被动': 'Core Passive', '额外能力': 'Additional Ability', '档案': 'Profile',
  '阵容': 'Lineup', '队伍加成': 'Team Buffs', '属性分布': 'Element Spread', '输入链接': 'Paste URL', '获取记录': 'Fetch Records',
  '合并记录': 'Merge Records', '总抽数': 'Total Pulls', '五星': '5★', '四星': '4★', '平均': 'Avg.', '最近五星': 'Latest 5★',
  '已保存到云端': 'Saved to cloud', '自动保存': 'Auto save', '语言': 'Language', '纯黑模式': 'OLED Black', '服务地址': 'Server URL',
  '关于': 'About', '版本': 'Version', '连接状态': 'Status', '在线': 'Online', '离线': 'Offline', '暗区': 'Hollow',
  '影画层数': 'Mindscape', '连携技': 'Chain Attack', '普通攻击': 'Basic Attack', '闪避': 'Dodge', '特殊技': 'Special Attack',
  '支援突击': 'Assist', '强化特殊技': 'EX Special', '闪避反击': 'Dodge Counter', '命中': 'Hit', '暴击': 'Crit', '失衡': 'Stun',
  '推荐配装': 'Recommended Build', '导入配装': 'Import Build', '导出配装': 'Export Build', '套装数量': 'Set Count',
  '期望伤害': 'Expected DMG', '不暴击': 'No Crit', '必定暴击': 'Always Crit', '含暴击期望': 'Avg. with Crit',
}

export type Lang = 'zh' | 'en'
export type T = (zh: string) => string
export const translate = (lang: Lang, zh: string) => (lang === 'en' ? EN[zh] ?? zh : zh)
export const localize = (lang: Lang, zh?: string | null, en?: string | null) =>
  lang === 'en' && en ? en : zh ?? en ?? ''
