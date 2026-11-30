import { useEffect, useMemo, useState } from 'react'
import { Lock, LockOpen, Plus, Trash2, Settings2 } from 'lucide-react'
import { Button, Chip, Modal, Segmented, Stepper } from '@/components/ui'
import { Asset, RarityStars } from '@/components/icons'
import { useApp } from '@/lib/appContext'
import { RARITY_COLOR, SLOT_ROMAN, discRolls, fmtStat, isPctStat, mainValue, maxRolls, pct, slotMains, statLabel, subValue, uid } from '@/lib/format'
import type { DiscIn, DiscSet, DiscTables, Rarity } from '@/lib/types'
import { cn } from '@/lib/cn'

export function useDiscText() {
  const { tables, lang } = useApp()
  return { tables, lang, label: (k: string) => statLabel(k, lang, tables) }
}

// ------------------------------------------------------------------- card ---
export function DiscCard({ disc, slot, discByKey, onClick, compact, locked, onToggleLock, className, highlight }: {
  disc?: DiscIn | null; slot: number; discByKey: Record<string, DiscSet>
  onClick?: () => void; compact?: boolean; locked?: boolean; onToggleLock?: () => void; className?: string; highlight?: boolean
}) {
  const { tables, label } = useDiscText()
  const set = disc?.set ? discByKey[disc.set] : undefined
  const color = disc ? RARITY_COLOR[disc.rarity] : '#34343E'
  if (!disc) {
    return (
      <button type="button" onClick={onClick}
        className={cn('group flex h-full min-h-[120px] w-full flex-col items-center justify-center gap-1.5 rounded-xl border border-dashed border-white/15 bg-ink-900/40 text-ink-300 transition hover:border-amber/50 hover:text-amber', className)}>
        <div className="flex h-9 w-9 items-center justify-center rounded-full border border-dashed border-white/20 text-ink-400 transition group-hover:border-amber/60 group-hover:text-amber"><Plus size={16} /></div>
        <span className="text-[11px] font-medium">驱动盘 {SLOT_ROMAN[slot - 1]}</span>
        <span className="text-[10px] text-ink-500">空槽位 · 点击装备</span>
      </button>
    )
  }
  const mainVal = disc.main ? mainValue(disc.main, disc.rarity, disc.level, tables) : 0
  return (
    <div onClick={onClick} role={onClick ? 'button' : undefined}
      className={cn('relative flex h-full w-full flex-col overflow-hidden rounded-xl border bg-ink-850 text-left transition-all', onClick && 'cursor-pointer hover:-translate-y-0.5 hover:border-white/20', className)}
      style={{ borderColor: highlight ? color : `${color}55`, boxShadow: highlight ? `0 0 0 1px ${color}` : undefined }}>
      <div className="absolute inset-x-0 top-0 h-[3px]" style={{ background: color }} />
      <div className="flex items-center gap-2 px-3 pb-1 pt-2.5">
        <Asset name={set?.icon} alt={set?.name ?? disc.set ?? ''} className="h-7 w-7 rounded-md" fallbackColor="#1C1C23" />
        <div className="min-w-0 flex-1">
          <div className="truncate text-xs font-medium text-ink-100">{set?.name ?? disc.set ?? '—'}</div>
          <div className="flex items-center gap-1 text-[10px] text-ink-400"><RarityStars rarity={disc.rarity} size={7} /><span className="ml-0.5">+{disc.level}</span></div>
        </div>
        <span className="font-display text-[11px] font-semibold text-ink-300">{SLOT_ROMAN[slot - 1]}</span>
        {onToggleLock && (
          <button type="button" onClick={(e) => { e.stopPropagation(); onToggleLock() }} className={cn('rounded p-0.5', locked ? 'text-amber' : 'text-ink-400 hover:text-ink-100')}>
            {locked ? <Lock size={12} /> : <LockOpen size={12} />}
          </button>
        )}
      </div>
      <div className="flex items-baseline justify-between px-3 pb-1.5">
        <span className="text-[11px] text-ink-300">{disc.main ? label(disc.main) : '—'}</span>
        <span className="display-num text-sm font-semibold" style={{ color }}>{disc.main ? fmtStat(disc.main, mainVal) : ''}</span>
      </div>
      {!compact && (
        <div className="space-y-0.5 px-3 pb-2.5">
          {disc.subs.length === 0 && <div className="text-[10px] italic text-ink-400">无副词条</div>}
          {disc.subs.map((s, i) => {
            const v = subValue(s.stat, disc.rarity, s.rolls, tables)
            return (
              <div key={i} className="flex items-center justify-between text-[11px]">
                <span className="text-ink-200">{label(s.stat)} {s.rolls > 1 && <span className="text-ink-400">×{s.rolls}</span>}</span>
                <span className={cn('font-mono', isPctStat(s.stat) ? 'text-sky-300' : 'text-ink-100')}>{isPctStat(s.stat) ? pct(v, 1) : fmtStat(s.stat, v)}</span>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

// ----------------------------------------------------------------- editor ---
export function DiscEditor({ open, onClose, onSave, initial, slot: initialSlot, tables }: {
  open: boolean; onClose: () => void; onSave: (d: DiscIn) => void
  initial?: DiscIn | null; slot?: number; tables?: DiscTables
}) {
  const { discs, t, lang } = useApp()
  const [d, setD] = useState<DiscIn | null>(null)
  const [setFilter, setSetFilter] = useState('')
  useEffect(() => {
    if (!open) return
    setSetFilter('')
    const slot = initial?.slot ?? initialSlot ?? 1
    setD(initial ? JSON.parse(JSON.stringify(initial)) : { id: uid(), slot, set: discs[0]?.key ?? null, rarity: 'S', level: tables?.rarity.S.max_level ?? 15, main: slotMains(slot, tables)[slot <= 3 ? 0 : 1], subs: [] })
  }, [open, initial, initialSlot, discs, tables])
  const label = (k: string) => statLabel(k, lang, tables)
  const rarity = d?.rarity ?? 'S'
  const maxLv = tables?.rarity[rarity].max_level ?? 15
  const maxSubs = tables?.rarity[rarity].subs_high ?? 4
  const rollCap = maxRolls(rarity, tables)
  const mains = slotMains(d?.slot ?? 1, tables)
  const usedRolls = d ? discRolls(d) : 0
  const errors = useMemo(() => {
    if (!d) return []
    const out: string[] = []
    if (!d.set) out.push('请选择套装')
    if (d.subs.some((s) => s.stat === d.main)) out.push('副词条不能与主词条重复')
    if (new Set(d.subs.map((s) => s.stat)).size !== d.subs.length) out.push('副词条重复')
    if (usedRolls > rollCap) out.push(`强化次数超出上限（${usedRolls}/${rollCap}）`)
    return out
  }, [d, usedRolls, rollCap])
  const setList = useMemo(() => discs.filter((s) => !setFilter || s.name.includes(setFilter) || (s.en ?? '').toLowerCase().includes(setFilter.toLowerCase())), [discs, setFilter])
  if (!d) return null
  const patch = (p: Partial<DiscIn>) => setD((x) => (x ? { ...x, ...p } : x))
  const changeRarity = (r: Rarity) => patch({ rarity: r, level: Math.min(d.level, tables?.rarity[r].max_level ?? 15) })
  const changeSlot = (s: number) => {
    const m = slotMains(s, tables)
    patch({ slot: s, main: m.includes(d.main ?? '') ? d.main : m[s <= 3 ? 0 : 1] })
  }
  const subKeys = tables?.sub_keys ?? ['hp', 'atk', 'def', 'hp_', 'atk_', 'def_', 'crit_', 'crit_dmg_', 'pen_', 'anomProf']
  return (
    <Modal open={open} onClose={onClose} title={t('编辑驱动盘')}
      footer={<><span className="mr-auto text-xs text-ink-400">{usedRolls}/{rollCap} 强化</span><Button variant="ghost" onClick={onClose}>{t('取消')}</Button><Button variant="primary" disabled={errors.length > 0} onClick={() => { onSave(d); onClose() }}>{t('保存')}</Button></>}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs text-ink-300">部位</span>
          <Segmented size="sm" value={d.slot} onChange={changeSlot} options={[1, 2, 3, 4, 5, 6].map((s) => ({ value: s, label: SLOT_ROMAN[s - 1] }))} />
          <span className="ml-auto text-xs text-ink-300">稀有度</span>
          <Segmented size="sm" value={rarity} onChange={changeRarity} options={(['S', 'A', 'B'] as Rarity[]).map((r) => ({ value: r, label: r, color: RARITY_COLOR[r] }))} />
        </div>
        <div>
          <div className="label">套装</div>
          <input className="input mb-2" placeholder="搜索套装…" value={setFilter} onChange={(e) => setSetFilter(e.target.value)} />
          <div className="hide-scrollbar grid max-h-36 grid-cols-4 gap-1.5 overflow-y-auto sm:grid-cols-6">
            {setList.map((s) => (
              <button key={s.key} type="button" onClick={() => patch({ set: s.key })}
                className={cn('flex flex-col items-center gap-1 rounded-lg border p-1.5 text-[10px] transition', d.set === s.key ? 'border-amber bg-amber/10 text-amber' : 'border-white/[0.06] bg-ink-850 text-ink-200 hover:border-white/20')}>
                <Asset name={s.icon} alt={s.name} className="h-8 w-8 rounded" />
                <span className="w-full truncate text-center">{s.name}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <div className="flex items-center justify-between"><span className="label">等级</span><span className="text-xs text-ink-400">+{d.level} / {maxLv}</span></div>
            <Stepper value={d.level} min={0} max={maxLv} onChange={(v: number) => patch({ level: v })} />
            <input type="range" min={0} max={maxLv} value={d.level} onChange={(e) => patch({ level: Number(e.target.value) })} className="mt-2 w-full accent-amber" />
          </div>
          <div>
            <div className="label">主词条</div>
            <div className="flex flex-wrap gap-1.5">
              {mains.map((m) => <Chip key={m} on={d.main === m} onClick={() => patch({ main: m, subs: d.subs.filter((s) => s.stat !== m) })}>{label(m)}</Chip>)}
            </div>
            <div className="mt-2 text-xs text-ink-300">{d.main ? `${label(d.main)} = ` : ''}<b className="font-mono text-ink-50">{d.main ? fmtStat(d.main, mainValue(d.main, rarity, d.level, tables)) : ''}</b></div>
          </div>
        </div>
        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <span className="label">副词条 <span className="text-ink-400">({usedRolls}/{rollCap})</span></span>
            {d.subs.length < maxSubs && <Button size="sm" onClick={() => patch({ subs: [...d.subs, { stat: subKeys.find((k) => k !== d.main && !d.subs.some((s) => s.stat === k)) ?? 'atk_', rolls: 1 }] })}><Plus size={14} /> 添加</Button>}
          </div>
          <div className="space-y-1.5">
            {d.subs.map((s, i) => {
              const v = subValue(s.stat, rarity, s.rolls, tables)
              return (
                <div key={i} className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-ink-850 p-2">
                  <select className="select w-36" value={s.stat} onChange={(e) => patch({ subs: d.subs.map((x, j) => (j === i ? { ...x, stat: e.target.value } : x)) })}>
                    {subKeys.map((k) => <option key={k} value={k} disabled={k === d.main || d.subs.some((x, j) => x.stat === k && j !== i)}>{label(k)}</option>)}
                  </select>
                  <Stepper value={s.rolls} min={1} max={6} onChange={(rolls: number) => patch({ subs: d.subs.map((x, j) => (j === i ? { ...x, rolls } : x)) })} />
                  <span className={cn('ml-auto font-mono text-sm', isPctStat(s.stat) ? 'text-sky-300' : 'text-ink-100')}>{isPctStat(s.stat) ? pct(v, 1) : fmtStat(s.stat, v)}</span>
                  <button type="button" className="rounded p-1 text-ink-400 hover:text-red-400" onClick={() => patch({ subs: d.subs.filter((_, j) => j !== i) })}><Trash2 size={14} /></button>
                </div>
              )
            })}
            {d.subs.length === 0 && <div className="rounded-lg border border-dashed border-white/10 p-3 text-center text-xs text-ink-400">尚无副词条</div>}
          </div>
        </div>
        {errors.length > 0 && <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">{errors.join('；')}</div>}
      </div>
    </Modal>
  )
}

// ----------------------------------------------------------- small helpers ---
export function DiscMini({ disc, discByKey }: { disc: DiscIn; discByKey: Record<string, DiscSet> }) {
  const set = discByKey[disc.set ?? '']
  const { tables, lang } = useDiscText()
  return (
    <div className="flex items-center gap-2 text-xs">
      <Asset name={set?.icon} alt="" className="h-6 w-6 rounded" />
      <span className="w-14 truncate text-ink-200">{set?.name ?? disc.set}</span>
      <span className="w-10 text-ink-400">{SLOT_ROMAN[disc.slot - 1]} +{disc.level}</span>
      <span className="text-ink-300">{disc.main ? statLabel(disc.main, lang, tables) : ''}</span>
      <span className="font-mono text-ink-100">{disc.main ? fmtStat(disc.main, mainValue(disc.main, disc.rarity, disc.level, tables)) : ''}</span>
    </div>
  )
}

export const EditIcon = Settings2
