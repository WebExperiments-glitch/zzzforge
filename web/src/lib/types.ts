// Shared API types — mirrors server/src/zzzweb schemas and response shapes.

export type ElementKey =
  | 'electric' | 'fire' | 'ice' | 'physical' | 'ether' | 'wind' | 'frost' | 'lumiflux'
export type SpecialtyKey = 'attack' | 'stun' | 'anomaly' | 'support' | 'defense' | 'rupture' | 'armorer'
export type Rarity = 'S' | 'A' | 'B'
export type CritMode = 'avg' | 'crit' | 'nonCrit' | 'doubleCrit'

export interface CharacterSummary {
  id: string
  name: string
  en: string
  zh: string
  codename: string | null
  rarity: number
  element: ElementKey | null
  element_zh: string | null
  specialty: SpecialtyKey | null
  specialty_zh: string | null
  camp: Record<string, string> | null
  icon: string
  weapon_type: Record<string, string> | null
  hit_type: Record<string, string> | null
  image: string
}

export interface BaseStats {
  hp: number; atk: number; def: number; impact: number
  crit: number; crit_dmg: number; anom_mas: number; anom_prof: number; ener_regen: number
}

export interface Segment { type: 'text' | 'color' | 'icon' | 'skill'; text: string; color: string | null }

export interface SkillParamRow {
  label: string; skill_id: string; skill_name: string | null
  mv: number; growth: number; daze_mv: number; daze_growth: number
  sp_consume?: number | null; sp_recovery?: number | null
}

export interface SkillItem {
  kind: 'text' | 'params'
  name: string
  text?: string
  segments?: Segment[]
  params?: SkillParamRow[]
}

export interface SkillGroup { group: string; group_zh: string; items: SkillItem[] }

export interface SkillTableEntry {
  group: string; group_zh: string; label: string; skill_id: string; skill_name: string | null
  mv: number; growth: number; daze_mv: number; daze_growth: number
}

export interface Cinema { level: number; name: string; text: string; segments: Segment[]; flavor: string }
export interface CorePassive { level: number; name: string; text: string; segments: Segment[] }

export interface SetRef { id: string; key: string | null; name: string | null }
export interface PartRef { prop: string; name: string | null; stat: string | null }

export interface FairyRecommend {
  set4: SetRef | null; set2: SetRef | null; set2_alt: SetRef | null
  slot4: PartRef | null; slot5: PartRef | null; slot6: PartRef | null
  sub_first: PartRef | null; sub_priority: PartRef[]
  alt_build: { suits: (SetRef | null)[]; subs: PartRef[] }[]
}

export interface CharacterDetail extends CharacterSummary {
  desc: string
  stats: { lv1: BaseStats; lv60: BaseStats }
  promotion: { tier: number; level_min: number; level_max: number; hp: number; atk: number; def: number }[]
  core_bonus: { tier: number; max_level: number; extras: { prop: string; name: string; value: number; format: string }[] }[]
  skills: SkillGroup[]
  skill_params: SkillTableEntry[]
  cinema: Cinema[]
  core: CorePassive[]
  fairy_recommend: FairyRecommend | null
  profile: Record<string, unknown>
  skins: { id: string; name: string; desc: string; image: string }[]
}

export interface WeaponSummary {
  id: string; name: string; en: string; zh: string; rarity: number; icon: string
  specialty: string | null; specialty_key?: SpecialtyKey | null
  base_atk: number; base_atk_max: number; max_level: number
  sub_stat: string; sub_value: number; sub_value_max: number; sub_format: string
  desc: string; image: string
}

export interface WeaponDetail extends WeaponSummary {
  desc2: string; desc3: string
  passives: { phase: number; name: string; text: string; segments: Segment[] }[]
}

export interface DiscSetEffect { stat: string; value: number; unit: string; perStack?: boolean }
export interface DiscSet {
  key: string; id: number; name: string; en: string | null; icon: string
  set2: { raw: string; text: string }
  set4: {
    raw: string; text: string; conditions: unknown[]; effects: DiscSetEffect[]
    scope: string | null; duration: number | null; max_stacks: number; per_stack: boolean
    requires_fixed_point: boolean
  }
  scope2: string; confidence: string
}

export interface BangbooSummary { id: string; zh: string; en: string; name: string; rarity: number; image: string; desc: string }
export interface BangbooDetail extends BangbooSummary {
  stats: Record<string, unknown> | null
  skills: { slot: string; name: string; text: string; segments: Segment[]; param: unknown; levels: number }[]
}

export interface MonsterSummary { id: string; zh: string; en: string; image: string; rarity: number; instances: string[]; tags: string[] }

export interface EnemyInfo {
  level?: number; defence?: number; hp?: number; attack?: number
  res?: Record<string, number> | number; res_default?: number
  stun?: number; stunned?: boolean; preset?: string; monster?: string; instance?: number | string
  code_name?: string; tags?: string[]
}

export interface EnemyPreset { key: string; label: string; level: number; defence: number; res: number; stun: number; stunned: boolean; res_default: number }

export interface DiscIn {
  id?: string | null
  slot: number
  set?: string | null
  rarity: Rarity
  level: number
  main?: string | null
  subs: { stat: string; rolls: number }[]
}

export interface EnemyIn {
  preset?: string | null; monster?: string | null; instance?: string | null; level?: number | null
  defence?: number | null; res?: number | null; stun?: number | null; stunned?: boolean | null
}

export interface WEngineIn { id: string; level: number; phase: number }

export interface BuildIn {
  character: string
  level: number
  wengine: WEngineIn | null
  discs: DiscIn[]
  flags: string[]
  stacks: number
  set_stacks: Record<string, number>
  enemy: EnemyIn
  skill_mv: number
  crit_mode: CritMode
  extra_dmg_bonus: number
  skill_level?: number | null
  skill_ref?: string | null
  core_bonus: boolean
}

export interface Panel {
  base_atk: number; char_base_atk: number; wengine_base_atk: number
  atk_pct: number; atk_flat: number; atk: number
  hp_base: number; hp_pct: number; hp_flat: number; hp: number
  def_base: number; def_pct: number; def_flat: number; defence: number
  impact: number; impact_pct: number; impact_flat: number
  crit: number; crit_dmg: number; pen_rate: number; pen: number
  anom_mas: number; anom_prof: number; ener_regen: number
  dmg_bonus: number; elemental_dmg: Record<string, number>
  def_ign: number; res_ign: number; daze_inc: number; sheer_dmg: number
}

export interface Zone { name: string; value: number; detail: string | null }

export interface SetBlock {
  key: string; name: string; count: number; touched: string[]
  set2?: { active: boolean; text: string }
  set4?: { active: boolean; text: string }
  requires_fixed_point?: boolean; max_stacks?: number
}

export interface CalcResult {
  character: CharacterSummary
  level: number
  wengine: WeaponSummary | null
  wengine_level: number | null
  wengine_phase: number | null
  discs: DiscIn[]
  set_counts: Record<string, number>
  sets: SetBlock[]
  flags: string[]
  panel: Panel
  enemy: EnemyInfo
  skill_mv: number
  crit_mode: CritMode
  // 锋御 (Armorer) scales off DEF; everything else off ATK.
  scaling: 'atk' | 'def'
  scaled_stat: number
  damage_type: 'standard' | 'sharp'
  sharp_crit_dmg: number
  damage: number
  zones: Zone[]
}

export interface OptimizeResultItem {
  rank: number; damage: number; delta: number
  discs: (DiscIn | null)[]
  set_counts: Record<string, number>
  sets: SetBlock[]
  panel: Panel
  zones: Zone[]
}

export interface OptimizeResult {
  results: OptimizeResultItem[]
  baseline: { damage: number; panel: Panel }
  target_sets: string[]
  stats: {
    elapsed_ms: number; assignments: number; evaluated: number; shortlist: number
    per_slot: number; pool_sizes: Record<string, number>; inventory: number; incomplete: string[]
  }
  character: CharacterSummary
  enemy: EnemyInfo
}

export interface DiscTables {
  rarity: Record<Rarity, { max_level: number; subs_low: number; subs_high: number; upgrades: number; color: string }>
  slot_mains: Record<string, string[]>
  main_max: Record<string, Record<Rarity, number>>
  sub_base: Record<string, Record<Rarity, number>>
  sub_keys: string[]
  stat_zh: Record<string, string>
  stat_en: Record<string, string>
}

export interface Meta {
  version: string; data_version: string
  counts: Record<string, number>
  elements: { key: ElementKey; zh: string; en: string; color: string }[]
  specialties: { key: SpecialtyKey; zh: string; en: string; color: string }[]
  enemy_presets: EnemyPreset[]
  disc_tables: DiscTables
  condition_labels: Record<string, string>
  auto_conditions: string[]
  skill_groups: Record<string, string>
  gacha: { types: { type: number; name: string; key: string; pity?: number | null }[] }
}

export interface GachaItem {
  gacha_type: string; gacha_id: string; name: string; item_type: string
  rarity: string; time: string; id: string
}

export interface GachaFiveStar {
  name: string; time: string; pity: number; index: number
  item_type: string
  /** true = 歪到常驻，false = 中的当期，null = 该频段没有歪/UP 概念 */
  standard: boolean | null
}

export interface GachaBannerStats {
  gacha_type: string; name: string
  total: number; five_star_count: number; four_star_count: number; three_star_count: number
  rate_5: number
  pity_cap: number | null; current_pity: number; pity_to_cap: number | null
  avg_pity: number | null; best_pity: number | null; worst_pity: number | null
  limited_count: number | null; standard_count: number | null
  up_rate: number | null; draws_per_up: number | null
  streak_up: number | null; streak_miss: number | null
  five_stars: GachaFiveStar[]
}

export interface GachaAnalysis {
  banners: GachaBannerStats[]
  total: number; five_star_total: number; overall_rate_5: number; note: string
}

export interface GachaResponse { endpoint: string; banners: { gacha_type: number; count: number; items: GachaItem[] }[] }
