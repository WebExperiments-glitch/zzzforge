import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Disc3, Flame, Layers, ListChecks, Sparkles, Trash2, Wand2 } from 'lucide-react'
import { Button, Card, CardHeader, Chip, Stepper, Tabs, Empty } from '@/components/ui'
import { DiscCard, DiscEditor } from '@/components/discs'
import { RichText } from '@/components/RichText'
import { BuildConfig, Section } from '@/components/BuildConfig'
import { DamageHero, PanelView, SetSummary, ZoneBreakdown } from '@/components/results'
import { useApp } from '@/lib/appContext'
import { api } from '@/lib/api'
import { STORAGE_KEYS, usePersistentState } from '@/lib/store'
import { SLOT_ROMAN, uid } from '@/lib/format'
import type { BuildIn, CalcResult, CharacterDetail, CritMode, DiscIn } from '@/lib/types'
import { cn } from '@/lib/cn'

export const DEFAULT_BUILD: BuildIn = {
  character: '', level: 60, wengine: null, discs: [], flags: [], stacks: 1, set_stacks: {},
  enemy: { preset: 'boss60weak', stunned: true }, skill_mv: 100, crit_mode: 'avg', extra_dmg_bonus: 0, skill_level: 12, skill_ref: null, core_bonus: true,
}

export const SKILL_ZH: Record<string, string> = {
  basic: '普通攻击', dash: '冲刺', dodgeCounter: '闪避反击', exSpecial: '强化特殊技', special: '特殊技', chain: '连携技', ult: '终结技',
  followup: '追击', parryAssist: '招架支援', evadeAssist: '闪避支援', quickAssist: '快速支援', assist: '支援突击',
}
const STATE_ZH: Record<string, string> = { burn: '灼烧', shock: '感电', freeze: '结霜', shatter: '碎冰', corruption: '侵蚀', assault: '强击', windswept: '风侵', anomalyBreak: '异常击破' }

/** Collect non-automatic trigger kinds used by a set (top-level conditions + effect sub-triggers). */
function triggerKinds(set4: { conditions: unknown[]; effects: unknown[] }): { kind: string; skills?: string[]; states?: string[] }[] {
  const out: { kind: string; skills?: string[]; states?: string[] }[] = []
  const seen = new Set<string>()
  const walk = (c: unknown) => {
    if (!c || typeof c !== 'object') return
    const o = c as Record<string, unknown>
    if (Array.isArray(o.of)) { o.of.forEach(walk); return }
    const kind = o.kind as string | undefined
    if (kind && !seen.has(kind)) { seen.add(kind); out.push({ kind, skills: o.skills as string[] | undefined, states: o.states as string[] | undefined }) }
  }
  set4.conditions.forEach(walk)
  set4.effects.forEach((e) => { if (e && typeof e === 'object' && (e as Record<string, unknown>).subTrigger) walk((e as Record<string, unknown>).subTrigger) })
  return out
}

export function CalcPage() {
  const navigate = useNavigate()
  const { characters, discByKey, meta, tables, t } = useApp()
  const [build, setBuild] = usePersistentState<BuildIn>(STORAGE_KEYS.build, DEFAULT_BUILD)
  const [detail, setDetail] = useState<CharacterDetail | null>(null)
  const [result, setResult] = useState<CalcResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [editor, setEditor] = useState<{ open: boolean; slot: number; disc: DiscIn | null }>({ open: false, slot: 1, disc: null })
  const [tab, setTab] = useState<'panel' | 'zones' | 'sets'>('panel')
  const patch = (p: Partial<BuildIn>) => setBuild((b) => ({ ...b, ...p }))

  // pick a default agent once the catalogue is ready
  useEffect(() => {
    if (!build.character && characters.length) {
      const def = characters.find((c) => c.rarity >= 4) ?? characters[0]
      patch({ character: def.id })
    }
  }, [characters, build.character])

  useEffect(() => {
    if (!build.character) return
    let alive = true
    api.character(build.character).then((d) => { if (alive) setDetail(d) }).catch((e) => setError(e.message))
    return () => { alive = false }
  }, [build.character])

  // debounced calculation
  const first = useRef(true)
  useEffect(() => {
    if (!build.character) return
    const id = window.setTimeout(() => {
      setLoading(true)
      api.calc(build).then((r) => { setResult(r); setError(null) })
        .catch((e) => setError(e?.message ?? 'calc failed'))
        .finally(() => setLoading(false))
    }, first.current ? 0 : 220)
    first.current = false
    return () => window.clearTimeout(id)
  }, [build])

  // remember recent calculations
  useEffect(() => {
    if (!result) return
    try {
      const key = STORAGE_KEYS.recent
      const list = JSON.parse(localStorage.getItem(key) || '[]') as { id: string; character: string; name: string; image: string; damage: number; mv: number; time: string; build: BuildIn }[]
      const entry = { id: build.character + ':' + Math.round(result.damage), character: build.character, name: result.character.name, image: result.character.image, damage: result.damage, mv: result.skill_mv, time: new Date().toISOString(), build }
      const next = [entry, ...list.filter((x) => x.character !== build.character)].slice(0, 8)
      localStorage.setItem(key, JSON.stringify(next))
    } catch { /* ignore */ }
  }, [result, build])

  const set4Active = useMemo(() => (result?.sets ?? []).filter((s) => s.set4?.active), [result])
  const triggers = useMemo(() => {
    const map = new Map<string, { kind: string; skills?: string[]; states?: string[]; set: string }>()
    for (const s of set4Active) {
      const def = discByKey[s.key]
      if (!def) continue
      for (const c of triggerKinds(def.set4 as never)) if (!meta?.auto_conditions.includes(c.kind)) map.set(c.kind, { ...c, set: s.key })
    }
    return [...map.values()]
  }, [set4Active, discByKey, meta])
  const stackSets = set4Active.filter((s) => (s.max_stacks ?? 1) > 1 && (discByKey[s.key]?.set4.per_stack ?? false))

  // core skill levels: the API ships one pair (core + extra) per level key
  const [coreIdx, setCoreIdx] = useState(-1)
  const coreLevels = useMemo(() => (detail?.core?.length ? [...new Set(detail.core.map((c) => c.level))] : []), [detail])
  const coreSel = coreIdx < 0 ? Math.max(0, coreLevels.length - 1) : Math.min(coreIdx, coreLevels.length - 1)
  const coreRows = useMemo(
    () => (coreLevels.length ? (detail?.core ?? []).filter((c) => c.level === coreLevels[coreSel]) : []),
    [detail, coreLevels, coreSel],
  )

  const applyRecommended = () => {
    const rec = detail?.fairy_recommend
    if (!rec) return
    const setA = rec.set4?.key ?? discByKey[Object.keys(discByKey)[0]]?.key
    const setB = rec.set2?.key ?? setA
    const mains: Record<number, string> = { 1: 'hp', 2: 'atk', 3: 'def', 4: rec.slot4?.stat ?? 'atk_', 5: rec.slot5?.stat ?? 'atk_', 6: rec.slot6?.stat ?? 'atk_' }
    const priority = [...new Set([rec.sub_first?.stat, ...rec.sub_priority.map((p) => p.stat)].filter(Boolean) as string[])]
    const fallback = ['crit_', 'crit_dmg_', 'atk_', 'anomProf']
    const discs: DiscIn[] = []
    for (let slot = 1; slot <= 6; slot++) {
      const main = mains[slot]
      const pool = [...priority, ...fallback].filter((s) => s !== main)
      const subs = pool.slice(0, 4).map((stat, i) => ({ stat, rolls: [3, 3, 2, 1][i] }))
      discs.push({ id: uid(), slot, set: slot <= 4 ? setA : setB, rarity: 'S', level: 15, main, subs })
    }
    patch({ discs })
  }

  return (
    <div className="space-y-5">
      <PageHead title={t('伤害计算')} sub="八乘区模型 · 面板阈值不动点 · 套装条件与层数" onDetail={detail ? () => navigate(`/codex/agent/${detail.id}`) : undefined} />
      <DamageHero result={result} loading={loading} error={error} />

      {error && (
        <Card className="border-red-500/30 p-4 text-sm text-red-300">
          {t('计算失败')}：{error}
        </Card>
      )}

      <div className="grid gap-5 xl:grid-cols-12">
        <div className="space-y-3 xl:col-span-7">
          <BuildConfig build={build} onChange={patch} detail={detail} onOpenDetail={detail ? () => navigate(`/codex/agent/${detail.id}`) : undefined} />

          <Section title={t('驱动盘')} icon={Disc3}
            summary={`${build.discs.length}/6 · ${(result?.sets ?? []).filter((s) => s.set4?.active).map((s) => s.name).join(' + ') || ''}`}
            right={<>
              <Button size="sm" variant="ghost" onClick={applyRecommended} disabled={!detail?.fairy_recommend}><Wand2 size={13} /> {t('推荐配装')}</Button>
              <Button size="sm" variant="ghost" onClick={() => patch({ discs: [] })}><Trash2 size={13} /></Button>
            </>}>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 xl:grid-cols-2 2xl:grid-cols-3">
              {[1, 2, 3, 4, 5, 6].map((slot) => {
                const d = build.discs.find((x) => x.slot === slot) ?? null
                return <DiscCard key={slot} slot={slot} disc={d} discByKey={discByKey} onClick={() => setEditor({ open: true, slot, disc: d })} />
              })}
            </div>
            {triggers.length > 0 && (
              <div className="mt-4">
                <div className="label flex items-center gap-1.5"><Flame size={12} className="text-amber" />{t('触发条件')}</div>
                <div className="flex flex-wrap gap-1.5">
                  {triggers.map((tr) => {
                    const on = build.flags.includes(tr.kind) || build.flags.includes(`${tr.set}:${tr.kind}`)
                    return (
                      <Chip key={tr.kind} on={on} onClick={() => patch({ flags: on ? build.flags.filter((f) => f !== tr.kind && f !== `${tr.set}:${tr.kind}`) : [...build.flags, tr.kind] })}>
                        {meta?.condition_labels?.[tr.kind] ?? tr.kind}
                        {tr.skills && <span className="text-ink-400">{tr.skills.map((s) => SKILL_ZH[s] ?? s).join('/')}</span>}
                        {tr.states && <span className="text-ink-400">{tr.states.map((s) => STATE_ZH[s] ?? s).join('/')}</span>}
                      </Chip>
                    )
                  })}
                </div>
              </div>
            )}
            {stackSets.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <span className="text-xs text-ink-300"><Layers size={12} className="mr-1 inline" />{t('层数')}</span>
                {stackSets.map((s) => (
                  <div key={s.key} className="flex items-center gap-2 text-xs text-ink-200">
                    <span>{s.name}</span>
                    <Stepper value={build.set_stacks[s.key] ?? build.stacks} min={1} max={s.max_stacks ?? 3} onChange={(v) => patch({ set_stacks: { ...build.set_stacks, [s.key]: v } })} />
                  </div>
                ))}
              </div>
            )}
          </Section>
        </div>

        <div className="space-y-3 xl:col-span-5">
          <Card>
            <Tabs value={tab} onChange={setTab} className="px-2" items={[{ value: 'panel', label: t('面板') }, { value: 'zones', label: t('乘区明细') }, { value: 'sets', label: t('套装效果') }]} />
            <div className="p-4">
              {tab === 'panel' && (result ? <PanelView panel={result.panel} element={result.character.element} /> : <Empty icon={<ListChecks size={28} />} title={t('暂无数据')} />)}
              {tab === 'zones' && (result ? <ZoneBreakdown zones={result.zones} /> : <Empty title={t('暂无数据')} />)}
              {tab === 'sets' && (result ? <SetSummary sets={result.sets} /> : <Empty title={t('暂无数据')} />)}
            </div>
          </Card>
          {coreRows.length ? (
            <Card>
              <div className="flex items-center justify-between gap-3 border-b border-white/[0.06] px-4 py-2.5">
                <div className="panel-title flex items-center gap-2"><Sparkles size={12} />{t('核心被动')}</div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-ink-400">Lv.</span>
                  <Stepper value={coreSel + 1} min={1} max={Math.max(1, coreLevels.length)} onChange={(v) => setCoreIdx(v - 1)} />
                </div>
              </div>
              <div className="space-y-3 p-4">
                {coreRows.map((c, i) => (
                  <div key={i}>
                    <div className="text-xs font-semibold text-amber">{c.name}</div>
                    <RichText segments={c.segments} text={c.text} className="mt-1 text-xs leading-relaxed text-ink-200" />
                  </div>
                ))}
              </div>
            </Card>
          ) : null}
        </div>
      </div>

      <DiscEditor open={editor.open} slot={editor.slot} initial={editor.disc} onClose={() => setEditor((e) => ({ ...e, open: false }))}
        onSave={(d) => patch({ discs: [...build.discs.filter((x) => x.slot !== d.slot), d] })} />
    </div>
  )
}

export function PageHead({ title, sub, onDetail, right }: { title: string; sub?: string; onDetail?: () => void; right?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-wide text-ink-50 sm:text-3xl">{title}</h1>
        {sub && <div className="mt-1 flex items-center gap-1.5 text-xs text-ink-300"><Sparkles size={12} className="text-amber" />{sub}</div>}
      </div>
      <div className="flex items-center gap-2">
        {onDetail && <Button size="sm" variant="ghost" onClick={onDetail}>{'查看图鉴'} ›</Button>}
        {right}
      </div>
    </div>
  )
}

export { SLOT_ROMAN, cn }
