import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Box, Download, Gauge, Lock, Plus, Rocket, Upload, Trash2, AlertTriangle } from 'lucide-react'
import { Button, Card, CardHeader, Chip, Empty, Segmented, Skeleton, Stat, Stepper } from '@/components/ui'
import { DiscCard, DiscEditor } from '@/components/discs'
import { BuildConfig, Section } from '@/components/BuildConfig'
import { PageHead } from '@/pages/CalcPage'
import { useApp } from '@/lib/appContext'
import { api } from '@/lib/api'
import { STORAGE_KEYS, download, usePersistentState } from '@/lib/store'
import { SLOT_ROMAN, demoInventory, fmt, pct, uid } from '@/lib/format'
import { Asset } from '@/components/icons'
import type { BuildIn, DiscIn, OptimizeResult } from '@/lib/types'
import { cn } from '@/lib/cn'

interface OptSettings { targetSets: string[]; topN: number; perSlot: number; locked: Record<string, string> }

export function OptimizePage() {
  const navigate = useNavigate()
  const { discByKey, discs, tables, t } = useApp()
  const [build, setBuild] = usePersistentState<BuildIn>(STORAGE_KEYS.build, { character: '', level: 60, wengine: null, discs: [], flags: [], stacks: 1, set_stacks: {}, enemy: { preset: 'boss60weak', stunned: true }, skill_mv: 100, crit_mode: 'avg', extra_dmg_bonus: 0, skill_level: 12, skill_ref: null, core_bonus: true })
  const [inv, setInv] = usePersistentState<DiscIn[]>(STORAGE_KEYS.inventory, [])
  const [opt, setOpt] = usePersistentState<OptSettings>(STORAGE_KEYS.optimizer, { targetSets: discs.length >= 2 ? [discs[0].key, discs[1].key] : [], topN: 10, perSlot: 5, locked: {} })
  const [detail, setDetail] = useState<import('@/lib/types').CharacterDetail | null>(null)
  const [result, setResult] = useState<OptimizeResult | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [editor, setEditor] = useState<{ open: boolean; slot: number; disc: DiscIn | null }>({ open: false, slot: 1, disc: null })
  const [expanded, setExpanded] = useState<number>(0)

  useEffect(() => {
    if (!build.character) return
    api.character(build.character).then(setDetail).catch(() => null)
  }, [build.character])
  useEffect(() => {
    if (opt.targetSets.length === 0 && discs.length) setOpt((o) => ({ ...o, targetSets: [discs[0].key, discs[1]?.key ?? discs[0].key] }))
  }, [discs, opt.targetSets.length, setOpt])

  const poolSizes = useMemo(() => [1, 2, 3, 4, 5, 6].map((s) => inv.filter((d) => d.slot === s && opt.targetSets.includes(d.set ?? '')).length), [inv, opt.targetSets])
  const estimate = useMemo(() => {
    const base = poolSizes.reduce((a, n) => a * Math.max(1, Math.min(n, opt.perSlot)), 1)
    return base * (opt.targetSets.length === 2 ? 15 : 1)
  }, [poolSizes, opt.perSlot, opt.targetSets.length])

  const run = async () => {
    setRunning(true); setError(null)
    try {
      const out = await api.optimize({ build: { ...build, discs: [] }, target_sets: opt.targetSets, locked: opt.locked, top_n: opt.topN, per_slot: opt.perSlot, inventory: inv })
      setResult(out); setExpanded(0)
    } catch (e) { setError((e as Error).message) } finally { setRunning(false) }
  }

  const loadDemo = () => {
    const sets = opt.targetSets.length ? opt.targetSets : discs.slice(0, 2).map((d) => d.key)
    setInv(demoInventory(sets, 3, tables))
  }
  const toggleLock = (d: DiscIn) => setOpt((o) => {
    const locked = { ...o.locked }
    if (locked[d.slot] === d.id) delete locked[d.slot]
    else locked[d.slot] = d.id!
    return { ...o, locked }
  })
  const apply = (discs: (DiscIn | null)[]) => { setBuild((b) => ({ ...b, discs: discs.filter((d): d is DiscIn => !!d) })); navigate('/calc') }

  const best = result?.results[0]
  return (
    <div className="space-y-5">
      <PageHead title={t('驱动盘优化')} sub="枚举套装分配 × 逐部位剪枝 · 与计算器同一引擎" right={<Button size="sm" variant="ghost" onClick={() => navigate('/calc')}><ArrowRight size={13} />{t('伤害计算')}</Button>} />

      <div className="grid gap-5 xl:grid-cols-12">
        <div className="space-y-3 xl:col-span-7">
          <BuildConfig build={build} onChange={(p) => setBuild((b) => ({ ...b, ...p }))} detail={detail} onOpenDetail={detail ? () => navigate(`/codex/agent/${detail.id}`) : undefined} />

          <Section title={t('目标套装')} icon={Box} summary={opt.targetSets.map((k) => discByKey[k]?.name ?? k).join(' + ') || t('未选择')}>
            <div className="grid gap-3 sm:grid-cols-2">
              {[0, 1].map((i) => (
                <div key={i}>
                  <div className="label">{i === 0 ? t('四件套') : t('二件套')}</div>
                  <div className="relative">
                    <Asset name={discByKey[opt.targetSets[i]]?.icon} alt="" className="pointer-events-none absolute left-2 top-1/2 h-6 w-6 -translate-y-1/2 rounded" />
                    <select className="select pl-10" value={opt.targetSets[i] ?? ''} onChange={(e) => { const v = e.target.value; setOpt((o) => ({ ...o, targetSets: i === 0 ? [v, o.targetSets[1] ?? v] : [o.targetSets[0] ?? v, v] })) }}>
                      <option value="">—</option>
                      {discs.map((d) => <option key={d.key} value={d.key}>{d.name}</option>)}
                    </select>
                  </div>
                </div>
              ))}
            </div>
            <p className="mt-2 text-[11px] text-ink-400">四件套占 1–4 号位，二件套占 5–6 号位；同一套装重复选择即为 4+2 同套。未列入目标套装的驱动盘不会参与优化。</p>
          </Section>

          <Section title={t('背包')} icon={Gauge} summary={`${inv.length} 件 · 锁定 ${Object.keys(opt.locked).length}`}>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <Button size="sm" onClick={loadDemo}><Rocket size={13} /> {t('示例背包')}</Button>
              {[1, 2, 3, 4, 5, 6].map((s) => (
                <button key={s} type="button" onClick={() => setEditor({ open: true, slot: s, disc: null })}
                  className="chip"><Plus size={12} /> {SLOT_ROMAN[s - 1]}</button>
              ))}
              <span className="ml-auto flex items-center gap-1">
                <label className="btn btn-sm cursor-pointer"><Upload size={13} />{t('导入')}<input type="file" accept="application/json" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (!f) return; f.text().then((x) => { const arr = JSON.parse(x); if (Array.isArray(arr)) setInv(arr) }).catch(() => null); e.target.value = '' }} /></label>
                <Button size="sm" onClick={() => download('zzzforge-inventory.json', JSON.stringify(inv, null, 2))}><Download size={13} />{t('导出')}</Button>
                <Button size="sm" variant="ghost" onClick={() => setInv([])}><Trash2 size={13} /></Button>
              </span>
            </div>
            {inv.length === 0 ? (
              <Empty icon={<Box size={28} />} title={t('背包为空')} sub="添加驱动盘，或一键生成围绕目标套装的示例背包。" action={<Button size="sm" variant="primary" onClick={loadDemo}>{t('示例背包')}</Button>} />
            ) : (
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 xl:grid-cols-2 2xl:grid-cols-3">
                {[1, 2, 3, 4, 5, 6].map((slot) => {
                  const items = inv.filter((d) => d.slot === slot)
                  return (
                    <div key={slot} className="space-y-2">
                      <div className="flex items-center justify-between px-0.5"><span className="panel-title">驱动盘 {SLOT_ROMAN[slot - 1]}</span><span className="text-[10px] text-ink-400">{items.length} 件</span></div>
                      {items.length === 0 && <DiscCard slot={slot} disc={null} discByKey={discByKey} onClick={() => setEditor({ open: true, slot, disc: null })} />}
                      {items.slice(0, 6).map((d) => (
                        <DiscCard key={d.id} slot={slot} disc={d} discByKey={discByKey} compact onClick={() => setEditor({ open: true, slot, disc: d })} locked={opt.locked[slot] === d.id} onToggleLock={() => toggleLock(d)} />
                      ))}
                      {items.length > 6 && <button type="button" onClick={() => setEditor({ open: true, slot, disc: null })} className="w-full rounded-lg border border-dashed border-white/10 py-1.5 text-[11px] text-ink-300 hover:text-amber">+{items.length - 6} 更多…</button>}
                    </div>
                  )
                })}
              </div>
            )}
          </Section>
        </div>

        <div className="space-y-3 xl:col-span-5">
          <Card className="p-4">
            <div className="panel-title mb-3">{t('优化参数')}</div>
            <div className="grid grid-cols-2 gap-3">
              <div><div className="label">{t('保留方案数')}</div><Stepper value={opt.topN} min={1} max={50} onChange={(v) => setOpt((o) => ({ ...o, topN: v }))} /></div>
              <div><div className="label">{t('每部位候选')} (K)</div><Stepper value={opt.perSlot} min={1} max={8} onChange={(v) => setOpt((o) => ({ ...o, perSlot: v }))} /></div>
            </div>
            <div className="mt-3 flex items-center justify-between rounded-lg border border-white/[0.06] bg-ink-950/50 px-3 py-2 text-xs">
              <span className="text-ink-300">{t('预计组合数')}</span>
              <span className={cn('font-mono', estimate > 400_000 ? 'text-amber' : 'text-ink-100')}>{estimate.toLocaleString()}</span>
            </div>
            {estimate > 400_000 && (
              <div className="mt-2 flex items-start gap-2 rounded-lg border border-amber/30 bg-amber/10 px-3 py-2 text-[11px] text-amber"><AlertTriangle size={14} className="mt-0.5 shrink-0" />组合较多，建议降低「每部位候选」或先锁定部分部位。</div>
            )}
            <div className="mt-3 flex items-center gap-2">
              <div className="flex-1"><div className="label">槽位池</div><div className="flex gap-1">{poolSizes.map((n, i) => <span key={i} className={cn('flex-1 rounded-md border px-1 py-1 text-center font-mono text-[11px]', n ? 'border-white/10 bg-ink-850 text-ink-100' : 'border-dashed border-white/10 text-ink-500')}>{SLOT_ROMAN[i]} {n}</span>)}</div></div>
            </div>
            {Object.keys(opt.locked).length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
                <Lock size={12} className="text-amber" />{t('锁定')}：{Object.entries(opt.locked).map(([s, id]) => <button key={s} type="button" onClick={() => setOpt((o) => { const l = { ...o.locked }; delete l[s]; return { ...o, locked: l } })} className="chip chip-on">{SLOT_ROMAN[Number(s) - 1]} · {inv.find((d) => d.id === id)?.set ?? id} ✕</button>)}
              </div>
            )}
            <Button variant="primary" className="mt-4 w-full" size="md" loading={running} onClick={run} disabled={inv.length === 0 || !build.character || opt.targetSets.length === 0}>
              <Gauge size={16} /> {running ? t('计算中') : t('开始优化')}
            </Button>
            {error && <div className="mt-2 text-xs text-red-300">{error}</div>}
          </Card>

          {result && (
            <Card>
              <CardHeader title={t('优化结果')} sub={`${result.stats.evaluated.toLocaleString()} 组合 · ${result.stats.elapsed_ms.toFixed(0)} ms · 基准 ${fmt(result.baseline.damage)}`} />
              <div className="space-y-2 p-4 pt-3">
                {result.stats.incomplete?.length > 0 && <div className="rounded-lg border border-amber/30 bg-amber/10 px-3 py-2 text-[11px] text-amber">缺少可用驱动盘的部位：{result.stats.incomplete.map((s: string) => SLOT_ROMAN[Number(s) - 1]).join(' ')}</div>}
                {result.results.map((r) => {
                  const on = expanded === r.rank
                  return (
                    <div key={r.rank} className={cn('rounded-xl border transition-colors', on ? 'border-amber/40 bg-amber/[0.04]' : 'border-white/[0.06] bg-ink-950/40')}>
                      <button type="button" onClick={() => setExpanded(on ? 0 : r.rank)} className="flex w-full items-center gap-3 px-3 py-2.5 text-left">
                        <span className={cn('grid h-8 w-8 shrink-0 place-items-center rounded-lg font-display text-sm font-bold', r.rank === 1 ? 'bg-amber text-black' : 'bg-white/5 text-ink-200')}>{r.rank}</span>
                        <div className="min-w-0 flex-1">
                          <div className="display-num text-base font-semibold text-ink-50">{fmt(r.damage, 0)}</div>
                          <div className="truncate text-[11px] text-ink-400">{Object.entries(r.set_counts).map(([k, v]) => `${discByKey[k]?.name ?? k}×${v}`).join(' · ')}</div>
                        </div>
                        <div className={cn('text-right text-xs font-semibold', r.delta >= 0 ? 'text-emerald-300' : 'text-red-300')}>
                          <div>{r.delta >= 0 ? '+' : ''}{fmt(r.delta, 0)}</div>
                          <div className="font-normal text-ink-400">{r.delta >= 0 ? '+' : ''}{((r.damage / result.baseline.damage - 1) * 100).toFixed(1)}%</div>
                        </div>
                      </button>
                      {on && (
                        <div className="animate-fade-in space-y-2 border-t border-white/[0.06] px-3 py-3">
                          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
                            {r.discs.map((d, i) => d ? <DiscCard key={i} slot={d.slot} disc={d} discByKey={discByKey} compact /> : <div key={i} className="rounded-lg border border-dashed border-white/10 p-2 text-center text-[10px] text-ink-500">{SLOT_ROMAN[i]} 空</div>)}
                          </div>
                          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-ink-300">
                            <span>ATK <b className="font-mono text-ink-100">{fmt(r.panel.atk)}</b></span><span>暴击 <b className="font-mono text-ink-100">{pct(r.panel.crit)}</b></span><span>暴伤 <b className="font-mono text-ink-100">{pct(r.panel.crit_dmg)}</b></span>
                            {Object.entries(r.panel.elemental_dmg).map(([k, v]) => <span key={k}>{k.replace('_dmg_', '')} <b className="font-mono text-ink-100">{pct(v)}</b></span>)}
                          </div>
                          <div className="flex justify-end gap-2"><Button size="sm" variant="primary" onClick={() => apply(r.discs)}>{t('应用到计算器')}<ArrowRight size={13} /></Button></div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </Card>
          )}
          {!result && !running && (
            <Card className="p-4"><Empty icon={<Gauge size={28} />} title={t('尚未运行优化')} sub="设置目标套装与背包后点击「开始优化」，最优解可直接应用到伤害计算器。" /></Card>
          )}
        </div>
      </div>

      <DiscEditor open={editor.open} slot={editor.slot} initial={editor.disc} onClose={() => setEditor((e) => ({ ...e, open: false }))}
        onSave={(d) => setInv((list) => [...list.filter((x) => x.id !== d.id), { ...d, id: d.id ?? uid() }])} />
    </div>
  )
}
