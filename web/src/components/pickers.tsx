import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Search, Crosshair, Swords } from 'lucide-react'
import * as UI from '@/components/ui'
import { Modal, Chip, Segmented } from '@/components/ui'
import { Asset, ElementIcon, SpecialtyIcon, RarityStars } from '@/components/icons'
import { useApp } from '@/lib/appContext'
import { api, cached } from '@/lib/api'
import { ELEMENT_COLOR, SPECIALTY_COLOR, SPECIALTY_KEY_BY_ZH, SPECIALTY_ZH, SLOT_ROMAN, fmt, pct, presetLabel } from '@/lib/format'
import type { CharacterSummary, EnemyPreset, MonsterSummary, SpecialtyKey, WeaponSummary, CharacterDetail, SkillTableEntry } from '@/lib/types'
import { cn } from '@/lib/cn'
const Input = UI.Input

// ------------------------------------------------------------- agent picker
export function AgentPicker({ open, onClose, onPick, current }: {
  open: boolean; onClose: () => void; onPick: (c: CharacterSummary) => void; current?: string | null
}) {
  const { characters, t, L } = useApp()
  const [q, setQ] = useState('')
  const [el, setEl] = useState<string>('all')
  const [sp, setSp] = useState<string>('all')
  const [rar, setRar] = useState<string>('all')
  const list = useMemo(() => characters.filter((c) => {
    if (q && !c.name.toLowerCase().includes(q.toLowerCase()) && !(c.en ?? '').toLowerCase().includes(q.toLowerCase())) return false
    if (el !== 'all' && c.element !== el) return false
    if (sp !== 'all' && c.specialty !== sp) return false
    if (rar !== 'all' && String(c.rarity) !== rar) return false
    return true
  }), [characters, q, el, sp, rar])
  return (
    <Modal open={open} onClose={onClose} title={`${t('选择')}${t('代理人')}`} wide>
      <Input icon={Search} placeholder={t('检索')} value={q} onChange={setQ} onClear={() => setQ('')} className="mb-3" />
      <div className="hide-scrollbar mb-3 flex gap-2 overflow-x-auto pb-1">
        <Segmented size="sm" value={rar} onChange={setRar} options={[{ value: 'all', label: t('全部') }, { value: '4', label: 'S' }, { value: '3', label: 'A' }]} />
        <SegChips value={el} onChange={setEl} options={[['all', t('全部')], ...['electric', 'fire', 'ice', 'physical', 'ether', 'wind', 'frost', 'lumiflux'].map((k): [string, ReactNode] => [k, k])]}
          render={(v) => v === 'all' ? t('全部') : <><ElementIcon element={v} size={12} />{v}</>} />
        <SegChips value={sp} onChange={setSp} options={[['all', t('全部')], ...['attack', 'stun', 'anomaly', 'support', 'defense'].map((k): [string, ReactNode] => [k, k])]}
          render={(v) => v === 'all' ? t('全部') : <><SpecialtyIcon specialty={v} size={12} />{v}</>} />
      </div>
      <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-5">
        {list.map((c) => {
          const on = c.id === current
          const color = c.element ? ELEMENT_COLOR[c.element] : '#fff'
          return (
            <button key={c.id} type="button" onClick={() => { onPick(c); onClose() }}
              className={cn('group relative overflow-hidden rounded-xl border bg-ink-850 text-left transition-all hover:-translate-y-0.5', on ? 'border-amber shadow-glow-sm' : 'border-white/[0.06] hover:border-white/20')}>
              <Asset name={c.image} alt={c.name} className="aspect-[3/4] w-full" fallbackColor="#15151B">
                <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-ink-950 via-ink-950/40 to-transparent" />
              </Asset>
              <div className="absolute inset-x-0 bottom-0 p-2">
                <div className="truncate text-sm font-semibold text-ink-50">{L(c.zh, c.en)}</div>
                <div className="mt-1 flex items-center justify-between">
                  <span className="flex items-center gap-1.5"><ElementIcon element={c.element} size={12} /><SpecialtyIcon specialty={c.specialty} size={12} /></span>
                  <RarityStars rarity={c.rarity} size={8} />
                </div>
              </div>
              {on && <span className="absolute right-2 top-2 rounded-md bg-amber px-1.5 py-0.5 text-[10px] font-bold text-black">{t('当前')}</span>}
              <span className="absolute inset-y-0 left-0 w-[3px]" style={{ background: color }} />
            </button>
          )
        })}
      </div>
      {list.length === 0 && <div className="py-10 text-center text-sm text-ink-300">{t('暂无数据')}</div>}
    </Modal>
  )
}

export function SegChips({ value, onChange, options, render }: { value: string; onChange: (v: string) => void; options: [string, ReactNode][]; render: (v: string) => React.ReactNode }) {
  return <div className="flex gap-1.5">{options.map(([v]) => <Chip key={v} on={value === v} onClick={() => onChange(v)} className="capitalize">{render(v)}</Chip>)}</div>
}

// ------------------------------------------------------------ wengine picker
export function WenginePicker({ open, onClose, onPick, specialty, current, allowNone }: {
  open: boolean; onClose: () => void; onPick: (w: WeaponSummary | null) => void
  specialty?: SpecialtyKey | string | null; current?: string | null; allowNone?: boolean
}) {
  const { weapons, t, L } = useApp()
  const [q, setQ] = useState('')
  const [onlyFit, setOnlyFit] = useState(true)
  const spZh = specialty ? SPECIALTY_ZH[specialty as SpecialtyKey] ?? specialty : null
  const list = useMemo(() => weapons.filter((w) => {
    if (onlyFit && spZh && w.specialty !== spZh) return false
    if (q && !w.name.includes(q) && !(w.en ?? '').toLowerCase().includes(q.toLowerCase())) return false
    return true
  }).sort((a, b) => b.rarity - a.rarity || b.base_atk_max - a.base_atk_max), [weapons, q, onlyFit, spZh])
  return (
    <Modal open={open} onClose={onClose} title={`${t('选择')}${t('音擎')}`} wide>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input icon={Search} placeholder={t('检索')} value={q} onChange={setQ} onClear={() => setQ('')} className="min-w-[200px] flex-1" />
        <Chip on={onlyFit} onClick={() => setOnlyFit(!onlyFit)}>{t('仅同职业')}</Chip>
        {allowNone && <Chip onClick={() => { onPick(null); onClose() }}>{t('不装备')}</Chip>}
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
        {list.map((w) => {
          const on = w.id === current
          const color = w.specialty ? SPECIALTY_COLOR[SPECIALTY_KEY_BY_ZH[w.specialty] ?? 'attack'] : '#fff'
          return (
            <button key={w.id} type="button" onClick={() => { onPick(w); onClose() }}
              className={cn('flex items-center gap-3 rounded-xl border bg-ink-850 p-2.5 text-left transition-all hover:border-white/20', on ? 'border-amber shadow-glow-sm' : 'border-white/[0.06]')}>
              <Asset name={w.image} alt={w.name} className="h-14 w-14 shrink-0 rounded-lg" fallbackColor="#15151B" />
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-semibold text-ink-50">{L(w.zh, w.en)}</div>
                <div className="mt-0.5 flex items-center gap-1.5 text-[11px]" style={{ color }}>
                  <span>{w.specialty}</span><span className="text-ink-400">·</span><span className="text-ink-300">ATK {fmt(w.base_atk_max)}</span>
                </div>
                <div className="mt-1 text-[11px] text-ink-200">{w.sub_stat} <span className="font-mono text-ink-100">{w.sub_format?.includes('%') ? pct(w.sub_value_max / 10000, 1) : fmt(w.sub_value_max, 1)}</span></div>
                <RarityStars rarity={w.rarity} size={8} className="mt-1" />
              </div>
            </button>
          )
        })}
      </div>
    </Modal>
  )
}

// ------------------------------------------------------------- enemy picker
export function EnemyPicker({ open, onClose, onPick, enemy, element }: {
  open: boolean; onClose: () => void; onPick: (e: { preset?: string | null; monster?: string | null; instance?: string | null; level?: number }) => void
  enemy: { preset?: string | null; monster?: string | null; instance?: string | null; level?: number | null }
  element?: string | null
}) {
  const { meta, t, lang } = useApp()
  const [q, setQ] = useState('')
  const [tab, setTab] = useState<'preset' | 'monster'>(enemy.monster ? 'monster' : 'preset')
  const [data, setData] = useState<{ presets: EnemyPreset[]; monsters: (MonsterSummary & { enemy: Record<string, unknown> })[] } | null>(null)
  useEffect(() => {
    if (open && !data) cached('enemies', api.enemies).then(setData).catch(() => setData({ presets: meta?.enemy_presets ?? [], monsters: [] }))
  }, [open, data, meta])
  const elRes = (m: { enemy: Record<string, unknown> }) => {
    const res = m.enemy.res as Record<string, number> | number | undefined
    return typeof res === 'object' && res && element ? res[element] ?? res.physical ?? 0 : typeof res === 'number' ? res : 0
  }
  const monsters = (data?.monsters ?? []).filter((m) => !q || m.zh.includes(q) || (m.en ?? '').toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => b.rarity - a.rarity || a.zh.localeCompare(b.zh))
  return (
    <Modal open={open} onClose={onClose} title={t('目标敌人')} wide>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Segmented value={tab} onChange={setTab} options={[{ value: 'preset', label: t('预设') }, { value: 'monster', label: t('怪物') }]} />
        {tab === 'monster' && <Input icon={Search} placeholder={t('检索')} value={q} onChange={setQ} onClear={() => setQ('')} className="min-w-[200px] flex-1" />}
      </div>
      {tab === 'preset' && (
        <div className="grid gap-2 sm:grid-cols-2">
          {(data?.presets ?? meta?.enemy_presets ?? []).map((p) => {
            const on = enemy.preset === p.key
            return (
              <button key={p.key} type="button" onClick={() => { onPick({ preset: p.key, monster: null }); onClose() }}
                className={cn('flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left transition', on ? 'border-amber bg-amber/10' : 'border-white/[0.06] bg-ink-850 hover:border-white/20')}>
                <div>
                  <div className="text-sm font-medium text-ink-50">{presetLabel(p.key, lang, p.label)}</div>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-ink-300">
                    <span>Lv.{p.level}</span><span>DEF {fmt(p.defence, 1)}</span><span>RES {pct(p.res, 0)}</span>
                    <span>{p.stunned ? t('处于失衡') : t('非失衡')} ×{p.stun}</span>
                  </div>
                </div>
                {on && <Crosshair size={16} className="text-amber" />}
              </button>
            )
          })}
        </div>
      )}
      {tab === 'monster' && (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
          {!data && Array.from({ length: 8 }).map((_, i) => <div key={i} className="skeleton h-20" />)}
          {monsters.map((m) => {
            const on = enemy.monster === m.id
            const r = elRes(m)
            return (
              <button key={m.id} type="button" onClick={() => { onPick({ preset: null, monster: m.id, instance: m.instances?.[0] ?? null, level: 60 }); onClose() }}
                className={cn('flex items-center gap-3 rounded-xl border bg-ink-850 p-2 text-left transition hover:border-white/20', on && 'border-amber')}>
                <Asset name={m.image} alt={m.zh} className="h-12 w-12 shrink-0 rounded-lg" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium text-ink-50">{m.zh}</div>
                  <div className="mt-0.5 text-[11px] text-ink-300">Lv.60 · <span style={{ color: r < 0 ? '#5EE6A8' : r > 0 ? '#FF6B6B' : undefined }}>{r < 0 ? '弱点' : r > 0 ? '抗性' : t('无')} {pct(Math.abs(r), 0)}</span></div>
                  <RarityStars rarity={m.rarity} size={8} className="mt-1" />
                </div>
              </button>
            )
          })}
        </div>
      )}
    </Modal>
  )
}

// ------------------------------------------------------------- skill picker
export function SkillPicker({ open, onClose, onPick, detail, skillRef, level }: {
  open: boolean; onClose: () => void; onPick: (ref: string, level: number) => void
  detail: CharacterDetail | null; skillRef?: string | null; level: number
}) {
  const { t, lang } = useApp()
  const [lv, setLv] = useState(level)
  useEffect(() => setLv(level), [level, open])
  const groups = useMemo(() => {
    const map = new Map<string, SkillTableEntry[]>()
    for (const e of detail?.skill_params ?? []) {
      const arr = map.get(e.group) ?? []
      arr.push(e)
      map.set(e.group, arr)
    }
    return [...map.entries()]
  }, [detail])
  const gz = (g: string) => detail?.skills?.find((s) => s.group === g)?.group_zh ?? g
  return (
    <Modal open={open} onClose={onClose} title={t('技能倍率')} wide
      footer={<><span className="mr-auto text-xs text-ink-300">{t('技能等级')} <b className="text-amber">{lv}</b> · {t('倍率随等级线性成长')}</span><button className="btn btn-primary btn-sm" onClick={onClose}>{t('完成')}</button></>}>
      <div className="mb-3 flex items-center gap-3">
        <span className="text-xs text-ink-300">{t('技能等级')}</span>
        <Stepper value={lv} min={1} max={12} onChange={setLv} />
      </div>
      <div className="space-y-4">
        {groups.map(([g, rows]) => (
          <div key={g}>
            <div className="panel-title mb-2 flex items-center gap-2"><Swords size={12} />{gz(g)}</div>
            <div className="grid gap-1.5 sm:grid-cols-2">
              {rows.map((r) => {
                const mv = r.mv + r.growth * (lv - 1)
                const daze = r.daze_mv + r.daze_growth * (lv - 1)
                const on = r.skill_id === skillRef
                return (
                  <button key={r.skill_id} type="button" onClick={() => { onPick(r.skill_id, lv); onClose() }}
                    className={cn('flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm transition', on ? 'border-amber bg-amber/10' : 'border-white/[0.06] bg-ink-850 hover:border-white/20')}>
                    <span className="truncate text-ink-100">{r.label || r.skill_name}</span>
                    <span className="shrink-0 font-mono text-xs"><b className="text-amber">{mv.toFixed(1)}%</b>{daze > 0 && <span className="ml-2 text-ink-400">失衡 {daze.toFixed(1)}%</span>}</span>
                  </button>
                )
              })}
            </div>
          </div>
        ))}
      </div>
    </Modal>
  )
}

export function Stepper(props: UI.StepperProps) { return <UI.Stepper {...props} /> }
export { SLOT_ROMAN }
