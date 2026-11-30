import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Plus, Trash2, Users, Cat, ArrowRight, Wand2 } from 'lucide-react'
import { Button, Card, CardHeader, Chip, Modal, Input, Empty } from '@/components/ui'
import { AgentPicker, WenginePicker } from '@/components/pickers'
import { Asset, ElementIcon, SpecialtyIcon, RarityStars } from '@/components/icons'
import { RichText } from '@/components/RichText'
import { PageHead } from '@/pages/CalcPage'
import { useApp } from '@/lib/appContext'
import { STORAGE_KEYS, usePersistentState } from '@/lib/store'
import { ELEMENT_COLOR, SPECIALTY_COLOR, ELEMENT_ZH, SPECIALTY_ZH, fmt, pct } from '@/lib/format'
import type { BangbooSummary, BuildIn, SpecialtyKey } from '@/lib/types'
import { cn } from '@/lib/cn'

interface TeamState { agents: (string | null)[]; bangboo: string | null; wengines: (string | null)[] }
const TEAM_SETS = ['SwingJazz', 'ProtoPunk', 'AstralVoice', 'KingOfTheSummit', 'MoonlightLullaby', 'BunnyInWonderland', 'FangedMetal']

export function TeamPage() {
  const navigate = useNavigate()
  const { t, L, characters, charById, weapons, bangboo, discByKey } = useApp()
  const [team, setTeam] = usePersistentState<TeamState>(STORAGE_KEYS.team, { agents: [null, null, null], bangboo: null, wengines: [null, null, null] })
  const [slot, setSlot] = useState<number | null>(null)
  const [wslot, setWslot] = useState<number | null>(null)
  const [boo, setBoo] = useState(false)
  const [buffs, setBuffs] = useState<string[]>([])

  const members = team.agents.map((id) => (id ? charById[id] : null))
  const elementCounts = useMemo(() => members.reduce<Record<string, number>>((m, c) => { if (c?.element) m[c.element] = (m[c.element] ?? 0) + 1; return m }, {}), [members])
  const spCounts = useMemo(() => members.reduce<Record<string, number>>((m, c) => { if (c?.specialty) m[c.specialty] = (m[c.specialty] ?? 0) + 1; return m }, {}), [members])
  const archetype = useMemo(() => {
    const keys = Object.keys(spCounts)
    if (spCounts.anomaly) return { name: '异常队', desc: '以属性异常为核心输出，优先考虑异常精通与属性伤害加成。' }
    if (spCounts.stun && spCounts.attack) return { name: '击破/强攻队', desc: '击破手快速积累失衡，强攻手在失衡窗口爆发。' }
    if (keys.length >= 2 && spCounts.support) return { name: '速切队', desc: '依赖支援与快速支援累积「协同』，提升全队伤害。' }
    if (keys.length === 1) return { name: `${SPECIALTY_ZH[keys[0] as SpecialtyKey] ?? ''}单核队`, desc: '围绕单核构建，副属性优先暴击与属性伤害。' }
    return null
  }, [spCounts])

  const calcWith = (idx: number) => {
    const id = team.agents[idx]
    if (!id) return
    const raw = localStorage.getItem(STORAGE_KEYS.build)
    const prev = raw ? (JSON.parse(raw) as BuildIn) : null
    localStorage.setItem(STORAGE_KEYS.build, JSON.stringify({ ...(prev ?? {}), character: id, wengine: team.wengines[idx] ? { id: team.wengines[idx], level: 60, phase: 1 } : null, skill_ref: null }))
    navigate('/calc')
  }

  return (
    <div className="space-y-5">
      <PageHead title={t('配队')} sub="三人 + 邦布 · 队伍加成与属性分布" />
      <div className="grid gap-4 md:grid-cols-3">
        {team.agents.map((id, i) => {
          const c = id ? charById[id] : null
          const w = team.wengines[i] ? weapons.find((x) => x.id === team.wengines[i]) : null
          return (
            <Card key={i} className={cn('relative overflow-hidden', c && 'card-hover')} onClick={() => !c && setSlot(i)}>
              {c ? (
                <div className="relative">
                  <Asset name={c.image} alt={c.name} className="aspect-[16/10] w-full" fallbackColor="#15151B">
                    <div className="absolute inset-0 bg-gradient-to-t from-ink-900 via-transparent" />
                    <div className="absolute left-3 top-3 rounded-md bg-black/50 px-1.5 py-0.5 text-[10px] font-bold tracking-widest text-amber">0{i + 1}</div>
                    <div className="absolute right-2 top-2 flex gap-1">
                      <button className="rounded-md bg-black/50 p-1.5 text-ink-200 hover:text-amber" onClick={(e) => { e.stopPropagation(); setSlot(i) }} title={t('更换')}>⟳</button>
                      <button className="rounded-md bg-black/50 p-1.5 text-ink-200 hover:text-red-400" onClick={(e) => { e.stopPropagation(); setTeam((tm) => ({ ...tm, agents: tm.agents.map((x, j) => (j === i ? null : x)), wengines: tm.wengines.map((x, j) => (j === i ? null : x)) })) }} title={t('移除')}><Trash2 size={12} /></button>
                    </div>
                    <div className="absolute inset-x-0 bottom-0 p-3">
                      <div className="truncate font-display text-lg font-semibold text-ink-50">{L(c.zh, c.en)}</div>
                      <div className="mt-0.5 flex items-center gap-2 text-[11px] text-ink-300">
                        <span className="inline-flex items-center gap-1" style={{ color: c.element ? ELEMENT_COLOR[c.element] : undefined }}><ElementIcon element={c.element} size={11} />{c.element_zh}</span>
                        <span className="inline-flex items-center gap-1" style={{ color: c.specialty ? SPECIALTY_COLOR[c.specialty] : undefined }}><SpecialtyIcon specialty={c.specialty} size={11} />{c.specialty_zh}</span>
                      </div>
                    </div>
                  </Asset>
                  <span className="absolute inset-y-0 left-0 w-[3px]" style={{ background: c.element ? ELEMENT_COLOR[c.element] : '#fff' }} />
                </div>
                ) : (
                <button type="button" onClick={() => setSlot(i)} className="flex h-full min-h-[220px] w-full flex-col items-center justify-center gap-2 text-ink-300 hover:text-amber"><Plus size={22} /><span className="text-xs">{t('选择')}{t('代理人')}</span></button>
              )}
              {c && (
                <div className="space-y-3 p-3">
                  <button type="button" onClick={() => setWslot(i)} className={cn('flex w-full items-center gap-2 rounded-lg border border-dashed px-2.5 py-2 text-left text-xs', w ? 'border-white/10 bg-ink-950/50' : 'border-white/10 text-ink-400 hover:border-amber/50')}>
                    {w ? <><Asset name={w.image} alt="" className="h-7 w-7 rounded" /><span className="truncate text-ink-100">{L(w.zh, w.en)}</span><span className="ml-auto text-ink-400">Lv.60</span></> : <><Wand2 size={13} />{t('选择')}{t('音擎')}（可选）</>}
                  </button>
                  <Button size="sm" variant="primary" className="w-full" onClick={() => calcWith(i)}>{t('伤害计算')}<ArrowRight size={13} /></Button>
                </div>
              )}
            </Card>
          )
        })}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-5">
          <div className="panel-title flex items-center gap-2"><Cat size={12} className="text-amber" />{t('邦布')}</div>
          {team.bangboo ? (() => { const b = bangboo.find((x) => x.id === team.bangboo); return b ? (
            <div className="mt-3 flex items-center gap-3">
              <Asset name={b.image} alt={b.name} className="h-16 w-16 rounded-xl" />
              <div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold text-ink-50">{L(b.zh, b.en)}</div><p className="mt-0.5 line-clamp-2 text-[11px] text-ink-400">{b.desc}</p><RarityStars rarity={b.rarity} size={8} className="mt-1" /></div>
              <button className="btn btn-ghost btn-sm" onClick={() => setBoo(true)}>{t('更换')}</button>
            </div>
          ) : null })() : <button type="button" onClick={() => setBoo(true)} className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-dashed border-white/15 py-6 text-xs text-ink-300 hover:border-amber/50 hover:text-amber"><Plus size={16} />{t('选择')}{t('邦布')}</button>}
        </Card>
        <Card className="p-5">
          <div className="panel-title">{t('属性分布')}</div>
          <div className="mt-3 flex flex-wrap gap-2">
            {Object.entries(elementCounts).map(([k, v]) => <Chip key={k} on color={ELEMENT_COLOR[k as keyof typeof ELEMENT_COLOR]}><ElementIcon element={k} size={12} />{ELEMENT_ZH[k as keyof typeof ELEMENT_ZH] ?? k} ×{v}</Chip>)}
            {Object.keys(elementCounts).length === 0 && <span className="text-xs text-ink-400">—</span>}
          </div>
          <div className="panel-title mt-4">{t('职业')}</div>
          <div className="mt-3 flex flex-wrap gap-2">
            {Object.entries(spCounts).map(([k, v]) => <Chip key={k} on color={SPECIALTY_COLOR[k as SpecialtyKey]}><SpecialtyIcon specialty={k} size={12} />{SPECIALTY_ZH[k as SpecialtyKey] ?? k} ×{v}</Chip>)}
            {Object.keys(spCounts).length === 0 && <span className="text-xs text-ink-400">—</span>}
          </div>
          {archetype && <div className="mt-4 rounded-xl border border-amber/25 bg-amber/[0.06] p-3"><div className="text-sm font-semibold text-amber">{archetype.name}</div><p className="mt-1 text-xs text-ink-300">{archetype.desc}</p></div>}
        </Card>
        <Card className="p-5">
          <div className="panel-title flex items-center gap-2"><Users size={12} className="text-amber" />{t('队伍加成')}</div>
          <p className="mt-2 text-[11px] text-ink-400">勾选队友装备的四件套，查看作用于全队的效果（信息展示，不参与单人计算）。</p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {TEAM_SETS.filter((k) => discByKey[k]).map((k) => <Chip key={k} on={buffs.includes(k)} onClick={() => setBuffs((b) => (b.includes(k) ? b.filter((x) => x !== k) : [...b, k]))}><Asset name={discByKey[k].icon} alt="" className="h-4 w-4 rounded" />{discByKey[k].name}</Chip>)}
          </div>
          <div className="mt-3 space-y-2">
            {buffs.map((k) => <div key={k} className="rounded-lg border border-white/[0.06] bg-ink-950/40 p-2.5 text-xs"><div className="font-semibold text-ink-50">{discByKey[k].name} <span className="text-amber">4件</span></div><RichText text={discByKey[k].set4.text} className="mt-1 text-ink-300" /></div>)}
          </div>
        </Card>
      </div>

      <AgentPicker open={slot !== null} onClose={() => setSlot(null)} current={slot !== null ? team.agents[slot] : null} onPick={(c) => slot !== null && setTeam((tm) => ({ ...tm, agents: tm.agents.map((x, j) => (j === slot ? c.id : x)) }))} />
      <WenginePicker open={wslot !== null} onClose={() => setWslot(null)} allowNone specialty={wslot !== null ? charById[team.agents[wslot!] ?? '']?.specialty : null} current={wslot !== null ? team.wengines[wslot] : null}
        onPick={(w) => wslot !== null && setTeam((tm) => ({ ...tm, wengines: tm.wengines.map((x, j) => (j === wslot ? (w?.id ?? null) : x)) }))} />
      <BangbooPicker open={boo} onClose={() => setBoo(false)} current={team.bangboo} list={bangboo} onPick={(b) => { setTeam((tm) => ({ ...tm, bangboo: b })); setBoo(false) }} />
    </div>
  )
}

function BangbooPicker({ open, onClose, current, list, onPick }: { open: boolean; onClose: () => void; current: string | null; list: BangbooSummary[]; onPick: (id: string | null) => void }) {
  const { L, t } = useApp()
  const [q, setQ] = useState('')
  const items = list.filter((b) => !q || b.zh.includes(q) || (b.en ?? '').toLowerCase().includes(q.toLowerCase()))
  return (
    <Modal open={open} onClose={onClose} title={`${t('选择')}${t('邦布')}`} wide>
      <Input placeholder={t('检索')} value={q} onChange={setQ} onClear={() => setQ('')} className="mb-3" />
      <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-6">
        {items.map((b) => (
          <button key={b.id} type="button" onClick={() => onPick(b.id)}
            className={cn('rounded-xl border bg-ink-850 p-2 text-center transition hover:border-white/20', current === b.id && 'border-amber')}>
            <Asset name={b.image} alt={b.name} className="mx-auto aspect-square w-full rounded-lg" />
            <div className="mt-1 truncate text-[11px] text-ink-100">{L(b.zh, b.en)}</div>
            <RarityStars rarity={b.rarity} size={7} className="mt-0.5 justify-center" />
          </button>
        ))}
      </div>
      {items.length === 0 && <Empty title={t('暂无数据')} />}
    </Modal>
  )
}
