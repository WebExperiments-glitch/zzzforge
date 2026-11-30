import type {
  BangbooDetail, BangbooSummary, BuildIn, CalcResult, CharacterDetail, CharacterSummary, DiscSet,
  EnemyPreset, GachaResponse, Meta, MonsterSummary, OptimizeResult, OptimizeResultItem, DiscIn, WeaponDetail, WeaponSummary,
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
}

export type { OptimizeResultItem }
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
