import type {
  BangbooDetail, BangbooSummary, BuildIn, CalcResult, CharacterDetail, CharacterSummary, DiscSet,
  EnemyPreset, GachaAnalysis, GachaItem, GachaResponse, Meta, MonsterSummary, OptimizeResult, OptimizeResultItem, DiscIn, WeaponDetail, WeaponSummary,
} from './types'

let base = ''
export const setApiBase = (b: string) => { base = b.replace(/\/+$/, '') }
export const getApiBase = () => base

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const ctrl = new AbortController()
  const timer = window.setTimeout(() => ctrl.abort(), 60_000)
  try {
    const res = await fetch(base + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
      signal: ctrl.signal,
    })
    if (!res.ok) {
      let msg = `${res.status} ${res.statusText}`
      try { msg = (await res.json()).detail || msg } catch { /* ignore */ }
      throw new ApiError(res.status, msg)
    }
    return (await res.json()) as T
  } finally {
    window.clearTimeout(timer)
  }
}

const post = <T>(path: string, body: unknown) => req<T>(path, { method: 'POST', body: JSON.stringify(body) })

export const api = {
  health: () => req<{ ok: boolean; version: string; data_version: string; counts: Record<string, number> }>('/api/health'),
  meta: () => req<Meta>('/api/meta'),
  characters: () => req<CharacterSummary[]>('/api/characters'),
  character: (id: string) => req<CharacterDetail>(`/api/characters/${encodeURIComponent(id)}`),
  weapons: () => req<WeaponSummary[]>('/api/weapons'),
  weapon: (id: string) => req<WeaponDetail>(`/api/weapons/${encodeURIComponent(id)}`),
  discs: () => req<DiscSet[]>('/api/discs'),
  disc: (key: string) => req<DiscSet>(`/api/discs/${encodeURIComponent(key)}`),
  bangboo: () => req<BangbooSummary[]>('/api/bangboo'),
  bangbooDetail: (id: string) => req<BangbooDetail>(`/api/bangboo/${encodeURIComponent(id)}`),
  monsters: () => req<MonsterSummary[]>('/api/monsters'),
  monster: (id: string, instance?: string | null, level = 60) =>
    req<{ id: string; zh: string; en: string; image: string; rarity: number; tags: string[]; instances: string[]; enemy: Record<string, unknown>; desc: string }>(
      `/api/monsters/${encodeURIComponent(id)}?level=${level}${instance ? `&instance=${encodeURIComponent(instance)}` : ''}`),
  enemies: () => req<{ presets: EnemyPreset[]; monsters: (MonsterSummary & { enemy: Record<string, unknown> })[] }>('/api/enemies'),
  calc: (build: BuildIn) => post<CalcResult>('/api/calc', build),
  optimize: (body: { build: BuildIn; target_sets: string[]; locked: Record<string, string>; top_n: number; per_slot: number; inventory: DiscIn[] }) =>
    post<OptimizeResult>('/api/optimize', body),
  gacha: (url: string) => post<GachaResponse>('/api/gacha', { url }),
  gachaAnalyze: (banners: Record<string, GachaItem[]>) =>
    post<GachaAnalysis>('/api/gacha/analyze', { banners }),
  profile: (uid: string, refresh = false) =>
    req<PlayerProfile>(`/api/profile/${encodeURIComponent(uid)}${refresh ? '?refresh=true' : ''}`),
  loginQr: () => post<{ ticket: string; url: string; qr: string; expires_in: number }>('/api/login/qr', {}),
  loginQrStatus: (ticket: string) =>
    post<{ status: string; cookie?: string; user_info?: Record<string, unknown> }>('/api/login/qr/status', { ticket }),
  officialRoles: (cookie: string) => post<{ roles: OfficialRole[] }>('/api/official/roles', { cookie }),
  officialProfile: (cookie: string, uid: string, region: string) =>
    post<OfficialProfile>('/api/official/profile', { cookie, uid, region }),
}

export type { OptimizeResultItem }

// --- UID profile -------------------------------------------------------------
export interface ProfileDisc {
  slot: number
  uid: number | null
  set_id: string
  set_key: string | null
  set_name: string | null
  set_icon: string
  rarity: 'S' | 'A' | 'B'
  level: number
  main: { stat: string; value: number } | null
  subs: { stat: string; value: number; per_roll: number; rolls: number }[]
  locked: boolean
  trash: boolean
}
export interface ProfileAgent {
  id: string
  name: string | null
  en: string | null
  rarity: number | null
  element: string | null
  element_zh: string | null
  specialty: string | null
  specialty_zh: string | null
  image: string
  level: number
  talent: number
  core: number
  weapon: { id: string; name: string | null; level: number; refine: number; image: string | null } | null
  discs: ProfileDisc[]
  set_counts: Record<string, number>
  hidden: boolean
  panel: Record<string, number | Record<string, number>> | null
  // Present on UID lookups: set/main/substats graded against the in-game
  // recommendation. Enka exposes no mindscape or signature-weapon data, so the
  // investment half is intentionally absent rather than scored as zero.
  build: Graduation | null
}
export interface OfficialRole {
  uid: string; region: string | null; nickname: string | null; level: number | null
}
export interface Graduation {
  score: number
  max: number
  percent: number
  grade: string
  parts: Record<string, { score: number; max: number; detail: string }>
  gaps: string[]
  investment: { cinema: number; signature: boolean; notation: string; weapon_refine: number }
  baseline: string
}
export interface OfficialAgent extends ProfileAgent {
  promotion: number
  cinema: number
  core_level: number
  signature_weapon_id: string
  signature_weapon_name: string | null
  graduation: Graduation
}
export interface OfficialProfile {
  uid: string; region: string | null; owned: number
  agents: OfficialAgent[]
  counts: { owned: number; detailed: number }
}
export interface PlayerProfile {
  uid: string
  region: string | null
  nickname: string | null
  level: number | null
  avatar_id: number | null
  agents: ProfileAgent[]
  counts: { agents: number }
  fetched_at: number
}
export const imgUrl = (name?: string | null, width?: number) =>
  name ? `${base}/api/img/${encodeURIComponent(name)}${width ? `?w=${width}` : ''}` : ''

// ---- tiny in-memory cache for static catalogue endpoints --------------------
const cache = new Map<string, Promise<unknown>>()
export function cached<T>(key: string, loader: () => Promise<T>): Promise<T> {
  const hit = cache.get(key)
  if (hit) return hit as Promise<T>
  const p = loader().catch((e) => { cache.delete(key); throw e })
  cache.set(key, p)
  return p
}
export const clearCache = () => cache.clear()
