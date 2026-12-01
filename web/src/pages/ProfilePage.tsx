import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search, RefreshCw, UserRound, ShieldCheck, ExternalLink, Info } from 'lucide-react'
import { Asset, ElementIcon, SpecialtyIcon, RarityStars } from '@/components/icons'
import { Button, Card, CardHeader, Chip, Empty, ProgressBar, SectionTitle, Spinner, Stat } from '@/components/ui'
import { PageHead } from '@/pages/CalcPage'
import { ELEMENT_COLOR, SPECIALTY_COLOR, fmt } from '@/lib/format'
import { api, type PlayerProfile, type ProfileAgent, type ProfileDisc } from '@/lib/api'
import { STORAGE_KEYS } from '@/lib/store'
import { cn } from '@/lib/cn'

const STAT_LABEL: Record<string, string> = {
  hp: '生命', atk: '攻击', def: '防御', hp_: '生命%', atk_: '攻击%', def_: '防御%',
  crit_: '暴击率', crit_dmg_: '暴击伤害', pen_: '穿透率', pen: '穿透值',
  anomProf: '异常精通', anomMas_: '异常掌控', enerRegen_: '能量回复', impact_: '冲击力',
  physical_dmg_: '物理伤害', fire_dmg_: '火属性伤害', ice_dmg_: '冰属性伤害',
  electric_dmg_: '电属性伤害', ether_dmg_: '以太伤害', wind_dmg_: '风属性伤害',
}

const PART_LABEL: Record<string, string> = { set: '套装', main: '主词条', subs: '副词条' }

const PANEL_ROWS = [
  ['atk', '攻击力'], ['hp', '生命值'], ['defence', '防御力'],
  ['crit', '暴击率'], ['crit_dmg', '暴击伤害'], ['pen_rate', '穿透率'],
  ['impact', '冲击力'], ['anom_mas', '异常掌控'], ['anom_prof', '异常精通'],
  ['ener_regen', '能量回复'],
] as const

function statText(key: string, value: number) {
  if (key.endsWith('_') || key === 'crit' || key === 'crit_dmg' || key === 'pen_rate' || key === 'dmg_bonus') {
    return `${(value * 100).toFixed(1)}%`
  }
  return fmt(value)
}

function DiscRow({ disc }: { disc: ProfileDisc }) {
  const color = disc.rarity === 'S' ? '#FFB524' : disc.rarity === 'A' ? '#C77DFF' : '#4CC9F0'
  return (
    <div className="flex gap-3 rounded-xl border border-white/[0.06] bg-ink-950/50 p-3">
      <div className="flex w-10 shrink-0 flex-col items-center justify-center gap-1 rounded-lg bg-ink-900">
        <span className="font-display text-sm font-bold text-ink-100">{disc.slot}</span>
        <span className="text-[9px] font-bold" style={{ color }}>{disc.rarity}</span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <Asset name={disc.set_icon} width={64} className="h-6 w-6 rounded" />
          <span className="truncate text-xs font-semibold text-ink-50">{disc.set_name ?? disc.set_id}</span>
          <span className="ml-auto text-[11px] text-ink-400">+{disc.level}</span>
        </div>
        {disc.main && (
          <div className="mt-2 text-xs">
            <span className="text-ink-400">主词条 </span>
            <span className="font-semibold text-amber">{STAT_LABEL[disc.main.stat] ?? disc.main.stat}</span>
            <span className="ml-1 text-ink-100">{statText(disc.main.stat, disc.main.value)}</span>
          </div>
        )}
        <div className="mt-1.5 grid gap-x-3 gap-y-1 sm:grid-cols-2">
          {disc.subs.map((sub, i) => (
            <div key={i} className="flex items-center gap-1 text-[11px] text-ink-300">
              <span className="truncate">{STAT_LABEL[sub.stat] ?? sub.stat}</span>
              <span className="ml-auto font-medium text-ink-100">{statText(sub.stat, sub.value)}</span>
              <span className="text-ink-500">×{sub.rolls}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function AgentCard({ agent, active, onClick }: { agent: ProfileAgent; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'group relative overflow-hidden rounded-2xl border text-left transition-all',
        active ? 'border-amber/60 bg-ink-850 shadow-[0_0_0_1px_rgba(255,181,36,0.15)]' : 'border-white/[0.07] bg-ink-900/70 hover:border-white/20',
      )}
    >
      <div className="flex gap-3 p-3">
        <Asset name={agent.image} alt={agent.name ?? ''} width={240}
               className="h-24 w-20 shrink-0 rounded-xl" fallbackColor="#15151B" />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span className="truncate text-sm font-bold text-ink-50">{agent.name ?? agent.id}</span>
            <RarityStars rarity={agent.rarity} />
          </div>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {agent.element && (
              <span className="inline-flex items-center gap-1 text-[10px]" style={{ color: ELEMENT_COLOR[agent.element as keyof typeof ELEMENT_COLOR] }}>
                <ElementIcon element={agent.element} size={11} />{agent.element_zh}</span>
            )}
            {agent.specialty && (
              <span className="inline-flex items-center gap-1 text-[10px]" style={{ color: SPECIALTY_COLOR[agent.specialty as keyof typeof SPECIALTY_COLOR] }}>
                <SpecialtyIcon specialty={agent.specialty} size={11} />{agent.specialty_zh}
              </span>
            )}
          </div>
          <div className="mt-1 text-[11px] text-ink-400">Lv.{agent.level} · 影画 {agent.talent} · 核心 {agent.core}</div>
          <div className="mt-1 truncate text-[11px] text-ink-300">{agent.weapon?.name ?? '无音擎'} {agent.weapon ? `· R${agent.weapon.refine}` : ''}</div>
        </div>
      </div>
      <div className="flex flex-wrap gap-1 border-t border-white/[0.05] px-3 py-2">
        {Object.entries(agent.set_counts).map(([key, n]) => (
          <Chip key={key} on={n >= 4} className="pointer-events-none text-[10px]">
            {agent.discs.find((d) => d.set_key === key)?.set_name ?? key} {n}
          </Chip>
        ))}
        {agent.panel && (
          <span className="ml-auto text-[11px] font-semibold text-amber">ATK {fmt(agent.panel.atk as number)}</span>
        )}
      </div>
    </button>
  )
}

export function ProfilePage() {
  const navigate = useNavigate()
  const [uid, setUid] = useState(() => localStorage.getItem('zzzforge.lastUid') ?? '')
  const [data, setData] = useState<PlayerProfile | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [selected, setSelected] = useState(0)

  const load = async (refresh = false) => {
    const value = uid.trim()
    if (!/^\d{8,10}$/.test(value)) {
      setError('请输入 8–10 位数字 UID')
      return
    }
    setBusy(true); setError('')
    localStorage.setItem('zzzforge.lastUid', value)
    try {
      const result = await api.profile(value, refresh)
      setData(result); setSelected(0)
    } catch (e) {
      setData(null)
      setError(e instanceof Error ? e.message : '查询失败')
    } finally {
      setBusy(false)
    }
  }

  // ?uid=... makes a profile directly linkable, and makes the page testable
  // without driving the input by hand.
  useEffect(() => {
    const fromUrl = new URLSearchParams(window.location.search).get('uid')
    if (fromUrl && /^\d{8,10}$/.test(fromUrl)) {
      setUid(fromUrl)
      localStorage.setItem('zzzforge.lastUid', fromUrl)
      void (async () => {
        setBusy(true)
        try {
          setData(await api.profile(fromUrl))
          setSelected(0)
        } catch (e) {
          setError(e instanceof Error ? e.message : '查询失败')
        } finally {
          setBusy(false)
        }
      })()
    }
  }, [])

  const apply = (agent: ProfileAgent) => {
    const build = {
      character: agent.id,
      level: agent.level,
      wengine: agent.weapon ? { id: agent.weapon.id, level: agent.weapon.level, phase: agent.weapon.refine } : null,
      discs: agent.discs.map((d) => ({
        id: d.uid ? String(d.uid) : undefined,
        slot: d.slot, set: d.set_key, rarity: d.rarity, level: d.level,
        main: d.main?.stat,
        subs: d.subs.map((s) => ({ stat: s.stat, rolls: s.rolls, value: s.value })),
      })),
      flags: [], stacks: 1, set_stacks: {}, enemy: { preset: 'boss60weak', stunned: true },
      skill_mv: 100, crit_mode: 'avg', extra_dmg_bonus: 0,
      skill_level: null, skill_ref: null, core_bonus: true,
    }
    localStorage.setItem(STORAGE_KEYS.build, JSON.stringify(build))
    navigate('/calc')
  }

  const agent = data?.agents[selected]

  return (
    <div className="space-y-6">
      <PageHead title="玩家查询" sub="输入 UID 读取展示角色，用本地引擎复算每一件驱动盘" />

      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-[220px] flex-1">
            <span className="mb-1.5 block text-[11px] font-medium text-ink-300">UID</span>
            <div className="flex items-center gap-2 rounded-xl border border-white/[0.09] bg-ink-950 px-3">
              <UserRound size={14} className="text-ink-400" />
              <input
                value={uid}
                onChange={(e) => setUid(e.target.value.replace(/\D/g, '').slice(0, 10))}
                onKeyDown={(e) => { if (e.key === 'Enter') void load() }}
                inputMode="numeric"
                placeholder="例如 1301806568"
                className="w-full bg-transparent py-2.5 text-sm text-ink-50 outline-none placeholder:text-ink-500"
              />
            </div>
          </label>
          <Button variant="primary" onClick={() => void load()} disabled={busy}>
            {busy ? <Spinner /> : <Search size={15} />}查询
          </Button>
          {data && (
            <Button variant="ghost" onClick={() => void load(true)} disabled={busy}>
              <RefreshCw size={14} />刷新
            </Button>
          )}
        </div>
        <p className="mt-3 flex items-start gap-1.5 text-[11px] leading-relaxed text-ink-400">
          <Info size={12} className="mt-0.5 shrink-0" />
          数据来自 Enka.Network 的公开展示。需要在游戏内开启「展示详细角色信息」；未加入展示栏的角色读不到。
          角色名、音擎、套装与图标由本地数据解析，不在第三方服务查询中文名。
        </p>
        {error && <div className="mt-3 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">{error}</div>}
      </Card>

      {!data && !error && (
        <Empty icon={<UserRound size={22} />} title="输入 UID 开始"
               sub="查询后能看到展示栏里的代理人、音擎、六件驱动盘，以及本地引擎复算出的面板。" />
      )}

      {data && (
        <>
          <Card className="p-4">
            <div className="flex flex-wrap items-center gap-4">
              <Asset name={data.avatar_id ? `IconRole${String(data.avatar_id).slice(-4)}` : null}
                     width={160} className="h-14 w-14 rounded-xl" fallbackColor="#15151B" />
              <div>
                <div className="text-lg font-bold text-ink-50">{data.nickname ?? '玩家'}</div>
                <div className="text-[11px] text-ink-400">UID {data.uid} · 等级 {data.level} · {data.region}</div>
              </div>
              <div className="ml-auto flex gap-3">
                <Stat label="展示角色" value={data.counts.agents} size="sm" />
                <Stat label="缓存" value={new Date(data.fetched_at * 1000).toLocaleTimeString('zh-CN')} size="sm" />
              </div>
            </div>
          </Card>

          {data.agents.length === 0 ? (
            <Empty title="展示栏为空" sub="该玩家没有公开角色详情，或在游戏里关闭了展示。" />
          ) : (
            <>
              <SectionTitle>展示代理人 <span className="text-xs font-normal text-ink-400">选择一个查看驱动盘</span></SectionTitle>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {data.agents.map((a, i) => <AgentCard key={a.id} agent={a} active={i === selected} onClick={() => setSelected(i)} />)}
              </div>

              {agent && (
                <Card className="p-4">
                  <CardHeader
                    title={`${agent.name ?? agent.id} · 配装明细`}
                    sub={`${agent.weapon?.name ?? '无音擎'} · ${Object.entries(agent.set_counts).map(([k, n]) => `${agent.discs.find((d) => d.set_key === k)?.set_name ?? k} ${n}`).join(' / ')}`}
                    right={<Button size="sm" variant="primary" onClick={() => apply(agent)}>
                      应用到计算器 <ExternalLink size={13} />
                    </Button>}
                  />
                  {agent.panel && (
                    <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-10">
                      {PANEL_ROWS.map(([key, label]) => (
                        <div key={key} className="rounded-lg border border-white/[0.05] bg-ink-950/60 px-2 py-2">
                          <div className="text-[10px] text-ink-400">{label}</div>
                          <div className="display-num mt-0.5 text-sm font-semibold text-ink-50">
                            {statText(key, agent.panel![key] as number)}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                  {agent.build && (
                    <div className="mt-4 rounded-xl border border-white/[0.06] bg-ink-950/40 p-3">
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="text-xs font-semibold text-ink-100">配装匹配度</span>
                        <span className="display-num text-lg font-bold text-amber">{agent.build.score}/{agent.build.max}</span>
                        <span className="rounded px-1.5 py-0.5 text-[10px] font-bold"
                              style={{ background: '#FFB52422', color: '#FFB524' }}>{agent.build.grade}</span>
                        <span className="text-[10px] text-ink-500">基准：{agent.build.baseline}</span>
                        <span className="ml-auto text-[10px] text-ink-500">公开展示栏不含影画/专武，故只评套装·主词条·副词条</span>
                      </div>
                      <div className="mt-2 grid gap-2 sm:grid-cols-3">
                        {Object.entries(agent.build.parts).map(([key, part]) => (
                          <div key={key}>
                            <div className="flex items-center justify-between text-[10px] text-ink-400">
                              <span>{PART_LABEL[key] ?? key}</span>
                              <span className="text-ink-200">{part.score}/{part.max}</span>
                            </div>
                            <ProgressBar value={part.score / part.max} height={4}
                                         color={part.score === part.max ? '#5EE6A8' : '#FFB524'} />
                            <div className="mt-0.5 text-[10px] text-ink-500">{part.detail}</div>
                          </div>
                        ))}
                      </div>
                      {agent.build.gaps.length > 0 && (
                        <ul className="mt-2 space-y-1">
                          {agent.build.gaps.map((g, i) => (
                            <li key={i} className="text-[10px] text-ink-300">· {g}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}

                  <div className="mt-4 grid gap-2 lg:grid-cols-2">
                    {agent.discs.map((d) => <DiscRow key={d.slot} disc={d} />)}
                  </div>
                  <p className="mt-3 flex items-center gap-1.5 text-[11px] text-ink-400">
                    <ShieldCheck size={12} className="text-emerald-400" />
                    面板由本地 zzzforge 引擎按这六件盘的**真实词条数值**复算，并向下取整以对齐游戏内显示。
                  </p>
                </Card>
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}
