import type { ElementKey, SpecialtyKey, Rarity, DiscIn, SkillTableEntry, DiscTables, CritMode } from './types'

export const ELEMENT_COLOR: Record<ElementKey, string> = {
  electric: '#8B7CFF', fire: '#FF6B4A', ice: '#5CC8FF', physical: '#C9CDD6',
  ether: '#C48FFF', wind: '#5EE6A8', frost: '#8FE3FF', lumiflux: '#FFD166',
}
export const SPECIALTY_COLOR: Record<SpecialtyKey, string> = {
  attack: '#FF6B6B', stun: '#FFB524', anomaly: '#B26BFF', support: '#4CC9F0', defense: '#5EE6A8',
  rupture: '#FF7A5C', armorer: '#F2C14E',
}
export const RARITY_COLOR: Record<Rarity, string> = { S: '#FFB524', A: '#C77DFF', B: '#4CC9F0' }
export const rarityColor = (r: number | string | null | undefined) =>
  r === 4 || r === 5 || r === 'S' ? '#FFB524' : r === 3 || r === 'A' ? '#C77DFF' : '#4CC9F0'

export const SLOT_ROMAN = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'Ⅵ']
export const SLOT_INDEX = (slot: number) => SLOT_ROMAN[slot - 1] ?? String(slot)

export const fmt = (n: number | null | undefined, digits = 0) =>
  n === null || n === undefined || Number.isNaN(n) ? '—' : n.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })

export const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined || Number.isNaN(v) ? '—' : `${(v * 100).toFixed(digits)}%`

export const isPctStat = (key: string) => key.endsWith('_') || key === 'crit_'
export const isFlatStat = (key: string) => !isPctStat(key)

export const fmtStat = (key: string, value: number | null | undefined) =>
  isPctStat(key) ? pct(value, 1) : fmt(value, value != null && Math.abs(value) < 100 ? 1 : 0)

export const STAT_ZH: Record<string, string> = {
  hp: '生命值', atk: '攻击力', def: '防御力', hp_: '生命值', atk_: '攻击力', def_: '防御力',
  crit_: '暴击率', crit_dmg_: '暴击伤害', anomProf: '异常精通', anomMas_: '异常掌控', pen_: '穿透率',
  impact_: '冲击力', enerRegen_: '能量自动回复',
  physical_dmg_: '物理伤害加成', fire_dmg_: '火属性伤害加成', ice_dmg_: '冰属性伤害加成',
  electric_dmg_: '电属性伤害加成', ether_dmg_: '以太伤害加成', wind_dmg_: '风属性伤害加成',
  frost_dmg_: '烈霜伤害加成', lumiflux_dmg_: '流明伤害加成',
}
export const STAT_EN: Record<string, string> = {
  hp: 'HP', atk: 'ATK', def: 'DEF', hp_: 'HP %', atk_: 'ATK %', def_: 'DEF %',
  crit_: 'CRIT Rate', crit_dmg_: 'CRIT DMG', anomProf: 'Anomaly Proficiency', anomMas_: 'Anomaly Mastery',
  pen_: 'PEN Ratio', impact_: 'Impact', enerRegen_: 'Energy Regen',
  physical_dmg_: 'Physical DMG', fire_dmg_: 'Fire DMG', ice_dmg_: 'Ice DMG', electric_dmg_: 'Electric DMG',
  ether_dmg_: 'Ether DMG', wind_dmg_: 'Wind DMG', frost_dmg_: 'Frost DMG', lumiflux_dmg_: 'Lumiflux DMG',
}
export const statLabel = (key: string, lang: 'zh' | 'en', tables?: DiscTables) =>
  (lang === 'en' ? tables?.stat_en?.[key] : tables?.stat_zh?.[key]) || (lang === 'en' ? STAT_EN[key] : STAT_ZH[key]) || key

export const ELEMENT_ZH: Record<ElementKey, string> = {
  electric: '电', fire: '火', ice: '冰', physical: '物理', ether: '以太', wind: '风', frost: '烈霜', lumiflux: '流明',
}
export const SPECIALTY_ZH: Record<SpecialtyKey, string> = {
  attack: '强攻', stun: '击破', anomaly: '异常', support: '支援', defense: '防护',
  // 3.3 has both: 命破 is Rupture, 锋御 is Armorer (克拉蕾 only). Mapping armorer
  // to 命破 was wrong and made every rupture agent look like an armorer.
  rupture: '命破', armorer: '锋御',
}
export const SPECIALTY_EN: Record<SpecialtyKey, string> = {
  attack: 'Attack', stun: 'Stun', anomaly: 'Anomaly', support: 'Support', defense: 'Defense',
  rupture: 'Rupture', armorer: 'Armorer',
}
export const SPECIALTY_KEY_BY_ZH: Record<string, SpecialtyKey> = Object.fromEntries(
  (Object.keys(SPECIALTY_ZH) as SpecialtyKey[]).map((k) => [SPECIALTY_ZH[k], k]),
) as Record<string, SpecialtyKey>
export const ELEMENT_KEY_BY_ZH: Record<string, ElementKey> = Object.fromEntries(
  (Object.keys(ELEMENT_ZH) as ElementKey[]).map((k) => [ELEMENT_ZH[k], k]),
) as Record<string, ElementKey>

export const CRIT_MODE_ZH: Record<CritMode, string> = { avg: '期望（含暴击）', crit: '必定暴击', nonCrit: '不暴击', doubleCrit: '双爆（异常）' }

export const PRESET_ZH: Record<string, string> = {
  boss60: 'Lv60 首领 · 无弱点 · 已失衡',
  boss60weak: 'Lv60 首领 · 弱点 -20% · 已失衡',
  boss60raw: 'Lv60 首领 · 无弱点 · 未失衡',
  mob60: 'Lv60 小怪 · 已失衡',
}
export const presetLabel = (key: string | null | undefined, lang: 'zh' | 'en', fallback?: string | null) =>
  (lang === 'zh' ? PRESET_ZH[key ?? ''] : null) || fallback || key || (lang === 'zh' ? '自定义' : 'Custom')

export const mvAtLevel = (e: { mv: number; growth: number }, level: number) => e.mv + e.growth * (level - 1)

export const findSkillEntry = (table: SkillTableEntry[], ref?: string | null, level = 12) => {
  if (!ref) return null
  const e = table.find((x) => x.skill_id === ref)
  return e ? { ...e, mv: mvAtLevel(e, level) } : null
}

export const DEFAULT_SUB_KEYS = ['hp', 'atk', 'def', 'hp_', 'atk_', 'def_', 'crit_', 'crit_dmg_', 'pen_', 'anomProf']

export const uid = () => Math.random().toString(36).slice(2, 10)

// ---- disc helpers ----------------------------------------------------------
export const mainValue = (stat: string, rarity: Rarity, level: number, tables?: DiscTables) => {
  const max = tables?.main_max?.[stat]?.[rarity] ?? 0
  const maxLv = tables?.rarity?.[rarity]?.max_level ?? 15
  return max * (0.25 + (0.75 * level) / maxLv)
}
export const subValue = (stat: string, rarity: Rarity, rolls: number, tables?: DiscTables) =>
  (tables?.sub_base?.[stat]?.[rarity] ?? 0) * rolls
export const discRolls = (d: DiscIn) => d.subs.reduce((s, x) => s + x.rolls, 0)
export const maxRolls = (rarity: Rarity, tables?: DiscTables) =>
  (tables?.rarity?.[rarity]?.subs_high ?? 4) + (tables?.rarity?.[rarity]?.upgrades ?? 5)
export const slotMains = (slot: number, tables?: DiscTables) =>
  tables?.slot_mains?.[String(slot)] ?? ({ 1: ['hp'], 2: ['atk'], 3: ['def'] } as Record<number, string[]>)[slot] ?? ['hp_', 'atk_', 'def_']

export function newDisc(slot: number, tables?: DiscTables, set?: string | null, rarity: Rarity = 'S'): DiscIn {
  const main = slotMains(slot, tables)[slot <= 3 ? 0 : 1] // slot 4/5/6 default to ATK%
  return { id: uid(), slot, set: set ?? null, rarity, level: tables?.rarity?.[rarity]?.max_level ?? 15, main, subs: [] }
}

/** Deterministic-ish random inventory for demos, biased toward useful sub stats. */
export function demoInventory(sets: string[], perSet = 3, tables?: DiscTables): DiscIn[] {
  const out: DiscIn[] = []
  const subs = ['atk_', 'crit_', 'crit_dmg_', 'hp_', 'def', 'atk', 'pen_', 'anomProf']
  let seed = 7
  const rnd = () => { seed = (seed * 9301 + 49297) % 233280; return seed / 233280 }
  for (const set of sets) {
    for (let slot = 1; slot <= 6; slot++) {
      for (let i = 0; i < perSet; i++) {
        const mains = slotMains(slot, tables)
        const main = slot <= 3 ? mains[0] : mains[1 + Math.floor(rnd() * (mains.length - 1))]
        const pool = subs.filter((s) => s !== main)
        const n = 3 + Math.floor(rnd() * 2)
        const picked = [...pool].sort(() => rnd() - 0.5).slice(0, n)
        const rollsLeft = maxRolls('S', tables) - n
        const subRows = picked.map((s) => ({ stat: s, rolls: 1 + Math.floor(rnd() * Math.min(3, rollsLeft)) }))
        out.push({ id: uid(), slot, set, rarity: 'S', level: 15, main, subs: subRows })
      }
    }
  }
  return out
}

export const shortDate = (iso?: string) => (iso ? new Date(iso).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : '')
