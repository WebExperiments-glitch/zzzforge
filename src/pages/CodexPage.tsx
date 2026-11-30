import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Link } from 'react-router-dom'
import { Search, Shield, Swords } from 'lucide-react'
import { Card, Chip, Empty, Input, Segmented, Tabs } from '@/components/ui'
import { Asset, ElementIcon, SpecialtyIcon, RarityStars } from '@/components/icons'
import { RichText } from '@/components/RichText'
import { PageHead } from '@/pages/CalcPage'
import { useApp } from '@/lib/appContext'
import { api, cached } from '@/lib/api'
import { ELEMENT_COLOR, ELEMENT_ZH, RARITY_COLOR, SPECIALTY_COLOR, SPECIALTY_KEY_BY_ZH, SPECIALTY_ZH, fmt, pct, rarityColor } from '@/lib/format'
import type { BangbooDetail, CharacterDetail, DiscSet, MonsterSummary, SpecialtyKey, WeaponDetail } from '@/lib/types'
import { cn } from '@/lib/cn'

type CodexTab = 'agent' | 'wengine' | 'disc' | 'bangboo' | 'enemy'

export function CodexPage() {
  const { t, L, characters, weapons, discs, bangboo } = useApp()
  const [tab, setTab] = useState<CodexTab>('agent')
  const [q, setQ] = useState('')
  const [el, setEl] = useState('all')
  const [sp, setSp] = useState('all')
  const [rar, setRar] = useState('all')
  const [monsters, setMonsters] = useState<MonsterSummary[]>([])
  useEffect(() => { if (tab === 'enemy' && monsters.length === 0) cached('monsters', api.monsters).then(setMonsters).catch(() => null) }, [tab, monsters.length])

  const match = (zh?: string | null, en?: string | null) => !q || (zh ?? '').includes(q) || (en ?? '').toLowerCase().includes(q.toLowerCase())
  const agents = characters.filter((c) => match(c.zh, c.en) && (el === 'all' || c.element === el) && (sp === 'all' || c.specialty === sp) && (rar === 'all' || String(c.rarity) === rar))
  const wlist = weapons.filter((w) => match(w.zh, w.en) && (sp === 'all' || w.specialty === sp) && (rar === 'all' || String(w.rarity) === rar))
  const dlist = discs.filter((d) => match(d.name, d.en))
  const blist = bangboo.filter((b) => match(b.zh, b.en) && (rar === 'all' || String(b.rarity) === rar))
  const mlist = monsters.filter((m) => match(m.zh, m.en) && (rar === 'all' || String(m.rarity) === rar)).sort((a, b) => b.rarity - a.rarity || a.zh.localeCompare(b.zh))

  return (
    <div className="space-y-5">
      <PageHead title={t('图鉴')} sub={`代理人 ${characters.length} · 音擎 ${weapons.length} · 驱动盘 ${discs.length} · 邦布 ${bangboo.length}`} />
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs value={tab} onChange={setTab} className="border-b-0" items={[
          { value: 'agent', label: t('代理人'), count: characters.length }, { value: 'wengine', label: t('音擎'), count: weapons.length },
          { value: 'disc', label: t('驱动盘'), count: discs.length }, { value: 'bangboo', label: t('邦布'), count: bangboo.length }, { value: 'enemy', label: t('敌人'), count: monsters.length || undefined },
        ]} />
        <Input icon={Search} placeholder={`${t('检索')}…`} value={q} onChange={setQ} onClear={() => setQ('')} className="w-full lg:w-72" />
      </div>
      {(tab === 'agent' || tab === 'wengine' || tab === 'bangboo' || tab === 'enemy') && (
        <div className="flex flex-wrap items-center gap-2">
          <Segmented size="sm" value={rar} onChange={setRar} options={[{ value: 'all', label: t('全部') }, { value: '4', label: 'S' }, { value: '3', label: 'A' }, ...(tab === 'enemy' ? [{ value: '2', label: 'B' }] : [])]} />
          {tab === 'agent' && <div className="flex gap-1.5">{['all', 'electric', 'fire', 'ice', 'physical', 'ether', 'wind', 'lumiflux'].map((k) => <Chip key={k} on={el === k} onClick={() => setEl(k)}>{k === 'all' ? t('属性') : <><ElementIcon element={k} size={12} />{L(ELEMENT_ZH[k as keyof typeof ELEMENT_ZH], k)}</>}</Chip>)}</div>}
          <div className="flex gap-1.5">{['all', 'attack', 'stun', 'anomaly', 'support', 'defense', 'rupture', 'armorer'].map((k) => <Chip key={k} on={sp === k} onClick={() => setSp(k)}>{k === 'all' ? t('职业') : <><SpecialtyIcon specialty={k as SpecialtyKey} size={12} />{SPECIALTY_ZH[k as SpecialtyKey]}</>}</Chip>)}</div>
        </div>
      )}

      {tab === 'agent' && (
        <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-5 xl:grid-cols-6 2xl:grid-cols-8">
          {agents.map((c) => <AgentCard key={c.id} c={c} />)}
        </div>
      )}
      {tab === 'wengine' && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
          {wlist.map((w) => <WengineCard key={w.id} w={w} />)}
        </div>
      )}
      {tab === 'disc' && (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {dlist.map((d) => <DiscSetCard key={d.key} d={d} />)}
        </div>
      )}
      {tab === 'bangboo' && (
        <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-6">
          {blist.map((b) => <BangbooCard key={b.id} b={b} />)}
        </div>
      )}
      {tab === 'enemy' && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
          {mlist.map((m) => <EnemyCard key={m.id} m={m} />)}
        </div>
      )}
      {((tab === 'agent' && !agents.length) || (tab === 'wengine' && !wlist.length) || (tab === 'disc' && !dlist.length) || (tab === 'bangboo' && !blist.length) || (tab === 'enemy' && !mlist.length)) && <Empty title={t('暂无数据')} />}
    </div>
  )
}

export function AgentCard({ c }: { c: import('@/lib/types').CharacterSummary }) {
  const { L } = useApp()
  return (
    <Link to={`/codex/agent/${c.id}`} className="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-ink-850 transition-all hover:-translate-y-1 hover:border-amber/40 hover:shadow-lift">
      <Asset name={c.image} alt={c.name} className="aspect-[3/4] w-full" fallbackColor="#15151B">
        <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-ink-950 via-ink-950/30 to-transparent" />
      </Asset>
      <div className="absolute inset-x-0 bottom-0 p-3">
        <div className="truncate font-display text-base font-semibold text-ink-50">{L(c.zh, c.en)}</div>
        <div className="mt-1 flex items-center gap-2 text-[11px] text-ink-300">
          <span className="inline-flex items-center gap-1" style={{ color: c.element ? ELEMENT_COLOR[c.element] : undefined }}><ElementIcon element={c.element} size={11} />{L(c.element_zh, c.element)}</span>
          <span className="inline-flex items-center gap-1" style={{ color: c.specialty ? SPECIALTY_COLOR[c.specialty] : undefined }}><SpecialtyIcon specialty={c.specialty} size={11} />{c.specialty_zh}</span>
        </div>
        <RarityStars rarity={c.rarity} size={8} className="mt-1.5" />
      </div>
      <span className="absolute inset-y-0 left-0 w-[3px]" style={{ background: c.element ? ELEMENT_COLOR[c.element] : '#fff' }} />
    </Link>
  )
}

function WengineCard({ w }: { w: import('@/lib/types').WeaponSummary }) {
  const { L, lang } = useApp()
  const color = w.specialty ? SPECIALTY_COLOR[SPECIALTY_KEY_BY_ZH[w.specialty] ?? 'attack'] : undefined
  return (
    <Link to={`/codex/wengine/${w.id}`} className="card card-hover flex items-center gap-3 p-3">
      <Asset name={w.image} alt={w.name} className="h-16 w-16 shrink-0 rounded-xl" fallbackColor="#15151B" />
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold text-ink-50">{L(w.zh, w.en)}</div>
        <div className="mt-0.5 text-[11px]" style={{ color }}>{w.specialty}{lang === 'en' ? '' : ''}</div>
        <div className="mt-1 text-[11px] text-ink-300">Lv.{w.max_level} ATK <b className="font-mono text-ink-100">{fmt(w.base_atk_max)}</b> · {w.sub_stat} <b className="font-mono text-ink-100">{w.sub_format?.includes('%') ? pct(w.sub_value_max / 10000, 1) : w.sub_value_max}</b></div>
        <RarityStars rarity={w.rarity} size={8} className="mt-1" />
      </div>
    </Link>
  )
}

function DiscSetCard({ d }: { d: DiscSet }) {
  return (
    <Link to={`/codex/disc/${d.key}`} className="card card-hover p-4">
      <div className="flex items-center gap-3">
        <Asset name={d.icon} alt={d.name} className="h-12 w-12 rounded-xl" fallbackColor="#1C1C23" />
        <div className="min-w-0"><div className="truncate text-sm font-semibold text-ink-50">{d.name}</div><div className="truncate text-[11px] text-ink-400">{d.en}</div></div>
        {d.set4.requires_fixed_point && <span className="ml-auto rounded-md bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-sky-300">不动点</span>}
      </div>
      <div className="mt-3 space-y-1.5 text-xs leading-relaxed">
        <p className="text-ink-200"><span className="mr-1.5 font-semibold text-amber">2件</span>{d.set2.text}</p>
        <p className="line-clamp-3 text-ink-300"><span className="mr-1.5 font-semibold text-amber">4件</span>{d.set4.text}</p>
      </div>
    </Link>
  )
}

function BangbooCard({ b }: { b: import('@/lib/types').BangbooSummary }) {
  const { L } = useApp()
  return (
    <Link to={`/codex/bangboo/${b.id}`} className="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-ink-850 p-3 text-center transition-all hover:-translate-y-1 hover:border-amber/40">
      <Asset name={b.image} alt={b.name} className="mx-auto aspect-square w-full rounded-xl" fallbackColor="#15151B" />
      <div className="mt-2 truncate text-xs font-semibold text-ink-50">{L(b.zh, b.en)}</div>
      <RarityStars rarity={b.rarity} size={8} className="mt-1 justify-center" />
    </Link>
  )
}

function EnemyCard({ m }: { m: MonsterSummary }) {
  const { L } = useApp()
  return (
    <Link to={`/codex/enemy/${m.id}`} className="card card-hover flex items-center gap-3 p-3">
      <Asset name={m.image} alt={m.zh} className="h-14 w-14 shrink-0 rounded-xl" fallbackColor="#15151B" />
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold text-ink-50">{L(m.zh, m.en)}</div>
        <div className="mt-0.5 flex flex-wrap gap-1">{m.tags.filter((x) => ['Boss', 'Elite', 'Ether'].includes(x)).map((x) => <span key={x} className="rounded bg-white/5 px-1.5 py-0.5 text-[10px] text-ink-300">{x}</span>)}</div>
        <RarityStars rarity={m.rarity} size={8} className="mt-1" />
      </div>
    </Link>
  )
}

// ---------------------------------------------------------------- details ---
function useDetail<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [d, setD] = useState<T | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { let alive = true; setD(null); loader().then((x) => alive && setD(x)).catch((e) => alive && setErr(e.message)); return () => { alive = false } }, deps) // eslint-disable-line react-hooks/exhaustive-deps
  return { d, err }
}

export function CharacterDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, L, discByKey } = useApp()
  const { d, err } = useDetail<CharacterDetail>(() => cached(`char:${id}`, () => api.character(id!)), [id])
  const [skillLv, setSkillLv] = useState(12)
  const [group, setGroup] = useState('basic')
  if (err) return <Empty title={t('加载失败')} sub={err} />
  if (!d) return <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-40" />)}</div>
  const color = d.element ? ELEMENT_COLOR[d.element] : '#FFB524'
  const applyBuild = () => {
    const rec = d.fairy_recommend
    const setA = rec?.set4?.key ?? discByKey[Object.keys(discByKey)[0]]?.key
    const setB = rec?.set2?.key ?? setA
    const mains: Record<number, string> = { 1: 'hp', 2: 'atk', 3: 'def', 4: rec?.slot4?.stat ?? 'atk_', 5: rec?.slot5?.stat ?? 'atk_', 6: rec?.slot6?.stat ?? 'atk_' }
    const discs = [1, 2, 3, 4, 5, 6].map((s) => ({ id: Math.random().toString(36).slice(2, 10), slot: s, set: s <= 4 ? setA : setB, rarity: 'S' as const, level: 15, main: mains[s], subs: [] }))
    localStorage.setItem('zzzforge.build', JSON.stringify({ character: d.id, level: 60, wengine: null, discs, flags: [], stacks: 1, set_stacks: {}, enemy: { preset: 'boss60weak', stunned: true }, skill_mv: 100, crit_mode: 'avg', extra_dmg_bonus: 0, skill_level: 12, skill_ref: null, core_bonus: true }))
    navigate('/calc')
  }
  const groups = d.skills.filter((g) => g.group !== 'none')
  const current = groups.find((g) => g.group === group) ?? groups[0]
  const profile = d.profile as Record<string, unknown>
  return (
    <div className="space-y-5 animate-fade-up">
      <button type="button" onClick={() => navigate(-1)} className="text-xs text-ink-300 hover:text-amber">‹ {t('返回')}</button>
      <Card className="relative overflow-hidden">
        <div className="absolute inset-0 bg-grid opacity-30" />
        <div className="absolute -right-24 -top-24 h-80 w-80 rounded-full blur-3xl" style={{ background: `${color}33` }} />
        <div className="relative grid gap-6 p-5 md:grid-cols-[auto_1fr] md:p-7">
          <div className="relative mx-auto w-48 md:w-56">
            <Asset width={640} name={d.image} alt={d.name} className="aspect-[3/4] w-full rounded-2xl border border-white/10" fallbackColor="#15151B">
              <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-ink-950 to-transparent" />
            </Asset>
            <div className="absolute bottom-3 left-3 right-3"><RarityStars rarity={d.rarity} size={12} /></div>
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-300">
              <span className="inline-flex items-center gap-1" style={{ color }}><ElementIcon element={d.element} size={14} />{L(d.element_zh, d.element)}</span>
              <span className="inline-flex items-center gap-1" style={{ color: d.specialty ? SPECIALTY_COLOR[d.specialty] : undefined }}><SpecialtyIcon specialty={d.specialty} size={14} />{d.specialty_zh}</span>
              {d.camp && <span>· {Object.values(d.camp)[0]}</span>}
              {profile.full_name ? <span>· {String(profile.full_name)}</span> : null}
            </div>
            <h1 className="mt-2 font-display text-3xl font-bold text-ink-50 md:text-4xl">{L(d.zh, d.en)}</h1>
            <div className="mt-1 text-sm text-ink-400">{d.en}{d.codename ? ` · ${d.codename}` : ''}</div>
            {d.desc && <p className="mt-3 max-w-xl text-sm leading-relaxed text-ink-200">{d.desc}</p>}
            <div className="mt-4 flex flex-wrap gap-2">
              <button className="btn btn-primary btn-sm" onClick={() => { localStorage.setItem('zzzforge.build', JSON.stringify({ ...(JSON.parse(localStorage.getItem('zzzforge.build') || '{}') as object), character: d.id, skill_ref: null })); navigate('/calc') }}>{t('伤害计算')}</button>
              {d.fairy_recommend && <button className="btn btn-sm" onClick={applyBuild}><Swords size={13} />{t('使用此配装')}</button>}
            </div>
          </div>
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="panel-title px-5 pt-4">{t('技能')}</div>
          <Tabs value={group} onChange={setGroup} className="mt-2 px-2" items={groups.map((g) => ({ value: g.group, label: g.group_zh }))} />
          <div className="space-y-4 p-5">
            {current?.items.map((it, i) => (
              <div key={i}>
                {it.kind === 'params' ? (
                  <div className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3">
                    <div className="mb-2 text-sm font-semibold text-ink-50">{it.name}</div>
                    <div className="grid gap-1.5 sm:grid-cols-2">
                      {(it.params ?? []).map((p, j) => <div key={j} className="flex items-center justify-between rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-xs"><span className="text-ink-200">{p.label}</span><span className="font-mono text-ink-50">{(p.mv + p.growth * (skillLv - 1)).toFixed(1)}%{p.daze_mv ? <span className="ml-2 text-ink-400">失衡 {(p.daze_mv + p.daze_growth * (skillLv - 1)).toFixed(1)}%</span> : null}</span></div>)}
                    </div>
                  </div>
                ) : (
                  <div>
                    <div className="text-sm font-semibold text-ink-50">{it.name}</div>
                    <RichText segments={it.segments} text={it.text} className="mt-1 text-xs text-ink-200" />
                  </div>
                )}
              </div>
            ))}
            <div className="flex items-center gap-3 text-xs text-ink-300">{t('技能等级')}<input type="range" min={1} max={12} value={skillLv} onChange={(e) => setSkillLv(Number(e.target.value))} className="accent-amber" /><b className="w-6 text-amber">{skillLv}</b></div>
          </div>
        </Card>
        <div className="space-y-4">
          <Card className="p-5">
            <div className="panel-title">Lv.60 {t('面板')}</div>
            <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
              {[['HP', fmt(d.stats.lv60.hp)], ['ATK', fmt(d.stats.lv60.atk, 1)], ['DEF', fmt(d.stats.lv60.def, 1)], ['IMPACT', fmt(d.stats.lv60.impact)], ['CRIT', pct(d.stats.lv60.crit)], ['CRIT DMG', pct(d.stats.lv60.crit_dmg)], ['ANOM PROF', fmt(d.stats.lv60.anom_prof)], ['ENER REGEN', fmt(d.stats.lv60.ener_regen, 2)]].map(([k, v]) => <div key={k} className="rounded-lg border border-white/[0.05] bg-ink-950/50 px-2.5 py-2"><div className="text-[10px] uppercase tracking-wider text-ink-400">{k}</div><div className="display-num text-sm font-semibold text-ink-50">{v}</div></div>)}
            </div>
            <div className="mt-3 text-[11px] text-ink-400">{t('核心加成')}：{d.core_bonus.at(-1)?.extras.map((e) => `${e.name} ${e.format?.includes('%') ? pct(e.value / 10000, 1) : e.value}`).join(' · ')}</div>
          </Card>
          {d.fairy_recommend && (
            <Card className="p-5">
              <div className="panel-title">{t('推荐配装')}</div>
              <div className="mt-3 space-y-2 text-xs">
                <div className="flex items-center gap-2"><span className="w-10 text-ink-400">4件</span><SetPill k={d.fairy_recommend.set4?.key} /><span className="text-ink-400">+</span><SetPill k={d.fairy_recommend.set2?.key} /></div>
                <div className="flex items-center gap-2"><span className="w-10 text-ink-400">2件</span><SetPill k={d.fairy_recommend.set2_alt?.key ?? d.fairy_recommend.set2?.key} /></div>
                <div className="flex items-center gap-2"><span className="w-10 text-ink-400">主词条</span><span className="text-ink-100">Ⅳ {d.fairy_recommend.slot4?.name ?? '—'} · Ⅴ {d.fairy_recommend.slot5?.name ?? '—'} · Ⅵ {d.fairy_recommend.slot6?.name ?? '—'}</span></div>
                <div className="flex items-center gap-2"><span className="w-10 text-ink-400">{t('副词条')}</span><span className="text-ink-100">{d.fairy_recommend.sub_priority.map((p) => p.name).filter(Boolean).join(' > ')}</span></div>
              </div>
            </Card>
          )}
          {Object.keys(d.profile).length > 0 && (
            <Card className="p-5">
              <div className="panel-title">{t('档案')}</div>
              <div className="mt-3 space-y-2 text-xs text-ink-200">
                {['gender', 'birthday', 'stature'].map((k) => profile[k] ? <div key={k} className="flex gap-2"><span className="w-10 shrink-0 text-ink-400">{{ gender: '性别', birthday: '生日', stature: '身高' }[k] ?? k}</span><span>{String(profile[k])}{k === 'stature' ? ' cm' : ''}</span></div> : null)}
                {typeof profile.profile_desc === 'string' && <p className="whitespace-pre-wrap leading-relaxed text-ink-300">{profile.profile_desc}</p>}
              </div>
            </Card>
          )}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="panel-title">{t('核心被动')} · {t('额外能力')}</div>
          <div className="mt-3 space-y-3">
            {(() => {
              const maxLv = d.core.length ? Math.max(...d.core.map((c) => c.level)) : 0
              return d.core.filter((c) => c.level === maxLv).map((c, i) => <div key={i}><div className="text-xs font-semibold text-amber">{c.name}</div><RichText segments={c.segments} text={c.text} className="mt-0.5 text-xs text-ink-200" /></div>)
            })()}
          </div>
        </Card>
        <Card className="p-5">
          <div className="panel-title">{t('影画')} · {d.cinema.length}</div>
          <div className="mt-3 space-y-2.5">
            {d.cinema.map((c) => (
              <div key={c.level} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3">
                <div className="flex items-center gap-2"><span className="grid h-6 w-6 place-items-center rounded-md bg-amber/15 font-display text-xs font-bold text-amber">{c.level}</span><span className="text-xs font-semibold text-ink-50">{c.name}</span></div>
                <RichText segments={c.segments} text={c.text} className="mt-1.5 text-xs text-ink-200" />
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}

function SetPill({ k }: { k?: string | null }) {
  const { discByKey } = useApp()
  const s = k ? discByKey[k] : undefined
  if (!s) return <span className="text-ink-400">—</span>
  return <Link to={`/codex/disc/${s.key}`} className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-ink-850 px-2 py-1 text-xs text-ink-100 hover:border-amber/50"><Asset name={s.icon} alt="" className="h-5 w-5 rounded" />{s.name}</Link>
}

export function WeaponDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, L } = useApp()
  const { d, err } = useDetail<WeaponDetail>(() => cached(`weapon:${id}`, () => api.weapon(id!)), [id])
  if (err) return <Empty title={t('加载失败')} sub={err} />
  if (!d) return <div className="skeleton h-64" />
  return (
    <div className="space-y-5 animate-fade-up">
      <button type="button" onClick={() => navigate(-1)} className="text-xs text-ink-300 hover:text-amber">‹ {t('返回')}</button>
      <Card className="grid gap-6 p-6 md:grid-cols-[auto_1fr]">
        <Asset width={640} name={d.image} alt={d.name} className="mx-auto h-40 w-40 rounded-2xl border border-white/10" fallbackColor="#15151B" />
        <div>
          <div className="flex items-center gap-2"><RarityStars rarity={d.rarity} size={11} /><span className="text-xs text-ink-300">{d.specialty}</span></div>
          <h1 className="mt-1 font-display text-3xl font-bold text-ink-50">{L(d.zh, d.en)}</h1>
          <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
            <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 p-3"><div className="text-ink-400">基础攻击力</div><div className="display-num text-lg text-ink-50">{fmt(d.base_atk_max)}</div><div className="text-ink-400">Lv.{d.max_level}</div></div>
            <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 p-3"><div className="text-ink-400">{d.sub_stat}</div><div className="display-num text-lg text-ink-50">{d.sub_format?.includes('%') ? pct(d.sub_value_max / 10000, 1) : d.sub_value_max}</div><div className="text-ink-400">Lv.{d.max_level}</div></div>
            <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 p-3"><div className="text-ink-400">Lv.1 ATK</div><div className="display-num text-lg text-ink-50">{fmt(d.base_atk)}</div><div className="text-ink-400">初始</div></div>
          </div>
          {d.desc2 && <div className="mt-3 text-xs text-amber">{d.desc2}</div>}
          <p className="mt-2 text-sm leading-relaxed text-ink-200">{d.desc}</p>
        </div>
      </Card>
      <Card className="p-6">
        <div className="panel-title">{t('音擎技能')}</div>
        <div className="mt-3 space-y-3">
          {d.passives.map((p) => <div key={p.phase} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><div className="flex items-center gap-2"><span className="rounded-md bg-amber/15 px-1.5 py-0.5 text-[10px] font-bold text-amber">影响 {p.phase}</span><span className="text-sm font-semibold text-ink-50">{p.name}</span></div><RichText segments={p.segments} text={p.text} className="mt-1.5 text-xs text-ink-200" /></div>)}
        </div>
      </Card>
    </div>
  )
}

export function DiscDetailPage() {
  const { key } = useParams()
  const navigate = useNavigate()
  const { t } = useApp()
  const { d, err } = useDetail<DiscSet>(() => cached(`disc:${key}`, () => api.disc(key!)), [key])
  if (err) return <Empty title={t('加载失败')} sub={err} />
  if (!d) return <div className="skeleton h-64" />
  return (
    <div className="space-y-5 animate-fade-up">
      <button type="button" onClick={() => navigate(-1)} className="text-xs text-ink-300 hover:text-amber">‹ {t('返回')}</button>
      <Card className="p-6">
        <div className="flex items-center gap-4">
          <Asset name={d.icon} alt={d.name} className="h-20 w-20 rounded-2xl" fallbackColor="#1C1C23" />
          <div><h1 className="font-display text-3xl font-bold text-ink-50">{d.name}</h1><div className="text-sm text-ink-400">{d.en}</div>{d.set4.requires_fixed_point && <span className="mt-1 inline-block rounded-md bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-sky-300">面板阈值不动点</span>}</div>
        </div>
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          {[['2件套', d.set2.text], ['4件套', d.set4.text]].map(([k, v]) => <div key={k} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-4"><div className="panel-title">{k}</div><p className="mt-1.5 text-sm leading-relaxed text-ink-100">{v}</p></div>)}
        </div>
        <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-ink-400">
          {d.set4.scope && <span className="chip">作用范围：{d.set4.scope}</span>}
          {d.set4.duration && <span className="chip">持续 {d.set4.duration}s</span>}
          {d.set4.max_stacks > 1 && <span className="chip">最多 {d.set4.max_stacks} 层</span>}
          {d.set4.conditions.map((c, i) => { const o = c as Record<string, unknown>; return <span key={i} className="chip">{String(o.kind)}{(o.skills as string[])?.length ? ` · ${(o.skills as string[]).join('/')}` : ''}</span> })}
        </div>
      </Card>
    </div>
  )
}

export function BangbooDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, L } = useApp()
  const { d, err } = useDetail<BangbooDetail>(() => cached(`bangboo:${id}`, () => api.bangbooDetail(id!)), [id])
  if (err) return <Empty title={t('加载失败')} sub={err} />
  if (!d) return <div className="skeleton h-64" />
  return (
    <div className="space-y-5 animate-fade-up">
      <button type="button" onClick={() => navigate(-1)} className="text-xs text-ink-300 hover:text-amber">‹ {t('返回')}</button>
      <Card className="grid gap-6 p-6 md:grid-cols-[auto_1fr]">
        <Asset width={640} name={d.image} alt={d.name} className="mx-auto h-40 w-40 rounded-2xl border border-white/10" fallbackColor="#15151B" />
        <div><RarityStars rarity={d.rarity} size={11} /><h1 className="mt-1 font-display text-3xl font-bold text-ink-50">{L(d.zh, d.en)}</h1><p className="mt-2 text-sm leading-relaxed text-ink-200">{d.desc}</p></div>
      </Card>
      <Card className="p-6">
        <div className="panel-title">{t('技能')}</div>
        <div className="mt-3 space-y-3">
          {d.skills.map((s, i) => <div key={i} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><div className="text-sm font-semibold text-ink-50">{s.name}</div><RichText segments={s.segments} text={s.text} className="mt-1.5 text-xs text-ink-200" /></div>)}
        </div>
      </Card>
    </div>
  )
}

export function EnemyDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, L } = useApp()
  const [instance, setInstance] = useState<string | null>(null)
  const [level, setLevel] = useState(60)
  const { d, err } = useDetail(() => api.monster(id!, instance, level), [id, instance, level])
  if (err) return <Empty title={t('加载失败')} sub={err} />
  if (!d) return <div className="skeleton h-64" />
  const enemy = d.enemy as { defence?: number; hp?: number; attack?: number; res?: Record<string, number>; stun?: number }
  return (
    <div className="space-y-5 animate-fade-up">
      <button type="button" onClick={() => navigate(-1)} className="text-xs text-ink-300 hover:text-amber">‹ {t('返回')}</button>
      <Card className="grid gap-6 p-6 md:grid-cols-[auto_1fr]">
        <Asset width={640} name={d.image} alt={d.zh} className="mx-auto h-40 w-40 rounded-2xl border border-white/10" fallbackColor="#15151B" />
        <div>
          <RarityStars rarity={d.rarity} size={11} />
          <h1 className="mt-1 font-display text-3xl font-bold text-ink-50">{L(d.zh, d.en)}</h1>
          <div className="mt-2 flex flex-wrap gap-1.5">{d.tags.filter(Boolean).map((x) => <span key={x} className="rounded bg-white/5 px-1.5 py-0.5 text-[10px] text-ink-300">{x}</span>)}</div>
          <div className="mt-4 flex flex-wrap items-center gap-3 text-xs">
            <span className="text-ink-300">{t('等级')}</span><input type="range" min={1} max={100} value={level} onChange={(e) => setLevel(Number(e.target.value))} className="accent-amber" /><b className="text-amber">{level}</b>
            {d.instances.length > 1 && <select className="select w-40" value={instance ?? ''} onChange={(e) => setInstance(e.target.value || null)}><option value="">默认形态</option>{d.instances.map((i) => <option key={i} value={i}>{i}</option>)}</select>}
          </div>
          <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
            <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 p-3"><div className="text-ink-400">HP</div><div className="display-num text-ink-50">{fmt(enemy.hp)}</div></div>
            <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 p-3"><div className="text-ink-400">ATK</div><div className="display-num text-ink-50">{fmt(enemy.attack)}</div></div>
            <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 p-3"><div className="text-ink-400">DEF</div><div className="display-num text-ink-50">{fmt(enemy.defence, 1)}</div></div>
          </div>
          {enemy.res && <div className="mt-3"><div className="panel-title">{t('抗性')}</div><div className="mt-2 flex flex-wrap gap-1.5">{Object.entries(enemy.res).map(([k, v]) => <span key={k} className={cn('rounded-md border px-2 py-1 font-mono text-[11px]', v < 0 ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300' : v > 0 ? 'border-red-500/40 bg-red-500/10 text-red-300' : 'border-white/10 bg-white/5 text-ink-200')}>{k} {v > 0 ? '+' : ''}{(v * 100).toFixed(0)}%</span>)}</div></div>}
          {d.desc && <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-ink-300">{d.desc}</p>}
        </div>
      </Card>
    </div>
  )
}
