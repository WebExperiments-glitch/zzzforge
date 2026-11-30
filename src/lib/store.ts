import { useCallback, useEffect, useRef, useState } from 'react'

const read = <T,>(key: string, fallback: T): T => {
  try {
    const raw = localStorage.getItem(key)
    return raw === null ? fallback : (JSON.parse(raw) as T)
  } catch {
    return fallback
  }
}

const write = <T,>(key: string, value: T) => {
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* quota or private mode */ }
}

export const STORAGE_KEYS = {
  settings: 'zzzforge.settings',
  build: 'zzzforge.build',
  inventory: 'zzzforge.inventory',
  recent: 'zzzforge.recent',
  gacha: 'zzzforge.gacha',
  team: 'zzzforge.team',
  optimizer: 'zzzforge.optimizer',
} as const

/** useState persisted to localStorage. */
export function usePersistentState<T>(key: string, initial: T) {
  const [state, setState] = useState<T>(() => read(key, initial))
  const first = useRef(true)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    write(key, state)
  }, [key, state])
  const reset = useCallback(() => setState(initial), [initial])
  return [state, setState, reset] as const
}

export const readJSON = read
export const writeJSON = write
export const removeKey = (key: string) => { try { localStorage.removeItem(key) } catch { /* ignore */ } }

export const download = (filename: string, content: string, mime = 'application/json') => {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export const copyText = async (text: string) => {
  try { await navigator.clipboard.writeText(text); return true } catch { return false }
}

export function useDebouncedCallback<A extends unknown[]>(fn: (...args: A) => void, delay: number) {
  const timer = useRef<number | undefined>(undefined)
  const ref = useRef(fn)
  ref.current = fn
  return useCallback((...args: A) => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => ref.current(...args), delay)
  }, [delay])
}

export function useMediaQuery(query: string) {
  const [match, setMatch] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const onChange = () => setMatch(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [query])
  return match
}
