import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, cached, clearCache, setApiBase } from './api'
import { STORAGE_KEYS, usePersistentState } from './store'
import { translate, localize, type Lang, type T } from './i18n'
import type { BangbooSummary, CharacterSummary, DiscSet, DiscTables, Meta, WeaponSummary } from './types'

export interface Settings { lang: Lang; oled: boolean; apiBase: string; autoCalc: boolean }

export interface AppContextValue {
  settings: Settings
  updateSettings: (patch: Partial<Settings>) => void
  lang: Lang
  t: T
  L: (zh?: string | null, en?: string | null) => string
  meta: Meta | null
  metaError: string | null
  online: boolean
  reload: () => void
  characters: CharacterSummary[]
  weapons: WeaponSummary[]
  discs: DiscSet[]
  bangboo: BangbooSummary[]
  loading: boolean
  tables: DiscTables | undefined
  discByKey: Record<string, DiscSet>
  charById: Record<string, CharacterSummary>
}

const DEFAULTS: Settings = { lang: 'zh', oled: false, apiBase: '', autoCalc: true }
const Ctx = createContext<AppContextValue | null>(null)

export function AppProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = usePersistentState<Settings>(STORAGE_KEYS.settings, DEFAULTS)
  const [meta, setMeta] = useState<Meta | null>(null)
  const [metaError, setMetaError] = useState<string | null>(null)
  const [online, setOnline] = useState(true)
  const [characters, setCharacters] = useState<CharacterSummary[]>([])
  const [weapons, setWeapons] = useState<WeaponSummary[]>([])
  const [discs, setDiscs] = useState<DiscSet[]>([])
  const [bangboo, setBangboo] = useState<BangbooSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)

  const updateSettings = useCallback((patch: Partial<Settings>) => setSettings((s) => ({ ...s, ...patch })), [setSettings])
  const reload = useCallback(() => setTick((x) => x + 1), [])

  useEffect(() => {
    setApiBase(settings.apiBase)
    setLoading(true)
    setMetaError(null)
    clearCache()
    const offline = () => setOnline(false)
    const back = () => setOnline(true)
    window.addEventListener('offline', offline)
    window.addEventListener('online', back)
    Promise.all([
      cached('meta', api.meta),
      cached('characters', api.characters),
      cached('weapons', api.weapons),
      cached('discs', api.discs),
      cached('bangboo', api.bangboo),
    ]).then(([m, ch, wp, ds, bb]) => {
      setMeta(m); setCharacters(ch); setWeapons(wp); setDiscs(ds); setBangboo(bb); setOnline(true)
    }).catch((e: Error) => {
      setMetaError(e?.message || 'network error'); setOnline(false)
    }).finally(() => setLoading(false))
    return () => { window.removeEventListener('offline', offline); window.removeEventListener('online', back) }
    // apiBase change → refetch everything
  }, [settings.apiBase, tick])

  useEffect(() => {
    document.documentElement.classList.toggle('oled', settings.oled)
    document.documentElement.lang = settings.lang === 'en' ? 'en' : 'zh-CN'
  }, [settings.oled, settings.lang])

  const lang = settings.lang
  const t = useCallback((zh: string) => translate(lang, zh), [lang])
  const L = useCallback((zh?: string | null, en?: string | null) => localize(lang, zh, en), [lang])

  const tables = meta?.disc_tables
  const discByKey = useMemo(() => Object.fromEntries(discs.map((d) => [d.key, d])), [discs])
  const charById = useMemo(() => Object.fromEntries(characters.map((c) => [c.id, c])), [characters])

  const value = useMemo<AppContextValue>(() => ({
    settings, updateSettings, lang, t, L, meta, metaError, online, reload,
    characters, weapons, discs, bangboo, loading, tables, discByKey, charById,
  }), [settings, updateSettings, lang, t, L, meta, metaError, online, reload, characters, weapons, discs, bangboo, loading, tables, discByKey, charById])

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export const useApp = () => {
  const v = useContext(Ctx)
  if (!v) throw new Error('useApp outside AppProvider')
  return v
}
