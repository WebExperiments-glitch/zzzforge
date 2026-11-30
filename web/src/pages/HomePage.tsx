import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Calculator, Gauge, Library, Shuffle, Sparkles, Zap } from 'lucide-react'
import { Button, Card, Chip } from '@/components/ui'
import { Asset, ElementIcon, SpecialtyIcon, RarityStars } from '@/components/icons'
import { AgentCard } from '@/pages/CodexPage'
import { useApp } from '@/lib/appContext'
import { STORAGE_KEYS } from '@/lib/store'
import { ELEMENT_COLOR, SPECIALTY_COLOR, fmt, shortDate } from '@/lib/format'
import type { BuildIn } from '@/lib/types'

interface Recent { id: string; character: string; name: string; image: string; damage: number; mv: number; time: string; build: BuildIn }

export function HomePage() {
  const navigate = useNavigate()
  const { t, L, characters, weapons, discs, bangboo, meta, online } = useApp()
  const [recent, setRecent] = useState<Recent[]>([])
  useEffect(() => { try { setRecent(JSON.parse(localStorage.getItem(STORAGE_KEYS.recent) || '[]')) } catch { setRecent([]) } }, [])
  const sRanks = characters.filter((c) => c.rarity >= 4).slice(0, 8)
  const counts = meta?.counts ?? {}

  return (
    <div className="space-y-8">
      {/* hero */}
      <section className="relative overflow-hidden rounded-3xl border border-white/[0.06] bg-ink-900/70">
        <div className="absolute inset-0 bg-grid" />
        <div className="absolute -right-32 -top-40 h-[480px] w-[480px] rounded-full blur-3xl" style={{ background: 'radial-gradient(circle, rgba(255,181,36,0.22), transparent 60%)' }} />
        <div className="absolute -bottom-32 -left-20 h-80 w-80 rounded-full blur-3xl" style={{ background: 'radial-gradient(circle, rgba(139,124,255,0.18), transparent 60%)' }} />
        <div className="pointer-events-none absolute right-6 top-6 hidden opacity-60 lg:block">
          <HexRing />
        </div>
        <div className="relative grid gap-8 p-6 md:p-10 lg:grid-cols-[1.2fr_1fr] lg:p-12">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-amber/30 bg-amber/10 px-3 py-1 text-[11px] font-semibold tracking-wider text-amber">
              <span className="h-1.5 w-1.5 rounded-full bg-amber animate-pulse-soft" />{t('数据版本')} {meta?.data_version ?? '—'} · {t(online ? '在线' : '离线')}
            </div>
            <h1 className="mt-5 font-display text-4xl font-bold leading-tight tracking-wide text-ink-50 sm:text-5xl lg:text-6xl">
              绝区零<span className="text-amber text-glow">配装工坊</span>
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-relaxed text-ink-200 sm:text-base">
              开源引擎驱动的伤害计算器与驱动盘优化器。八乘区模型、面板阈值不动点、30 套驱动盘结构化规则，所有计算在本地完成，不依赖第三方服务。
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Button variant="primary" size="md" onClick={() => navigate('/calc')}><Calculator size={16} />{t('伤害计算')}<ArrowRight size={14} /></Button>
              <Button size="md" onClick={() => navigate('/optimize')}><Gauge size={16} />{t('驱动盘优化')}</Button>
            </div>
            <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[['代理人', counts.character ?? characters.length], ['音擎', counts.weapon ?? weapons.length], ['驱动盘', counts.equipment ?? discs.length], ['邦布', counts.bangboo ?? bangboo.length]].map(([k, v]) => (
                <div key={k as string} className="rounded-xl border border-white/[0.06] bg-ink-950/60 px-3 py-2.5">
                  <div className="display-num text-xl font-bold text-ink-50">{v}</div>
                  <div className="text-[11px] text-ink-400">{t(k as string)}</div>
                </div>
              ))}
            </div>
          </div>
          <div className="relative hidden lg:block">
            <div className="absolute inset-x-0 bottom-0 flex items-end justify-end gap-[-8px]">
              {sRanks.slice(0, 4).map((c, i) => (
                <Link key={c.id} to={`/codex/agent/${c.id}`} className="group relative -ml-6 block w-36 overflow-hidden rounded-t-2xl border border-white/10 transition-all hover:-translate-y-2 hover:z-10" style={{ zIndex: 4 - i }}>
                  <Asset name={c.image} alt={c.name} className="aspect-[3/4] w-full" fallbackColor="#15151B">
                    <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-ink-950 to-transparent" />
                    <div className="absolute inset-x-0 bottom-0 p-2"><div className="truncate text-xs font-semibold text-ink-50">{L(c.zh, c.en)}</div></div>
                  </Asset>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* feature grid */}
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { to: '/calc', icon: Calculator, zh: '伤害计算', desc: '代理人 · 音擎 · 六件驱动盘 · 触发条件与层数，实时输出面板与乘区明细。', color: '#FFB524' },
          { to: '/optimize', icon: Gauge, zh: '驱动盘优化', desc: '录入背包，锁定部位，枚举套装分配并剪枝，秒级得到最优组合。', color: '#FF7A1A' },
          { to: '/codex', icon: Library, zh: '图鉴', desc: '代理人技能倍率、影画、核心被动、音擎、驱动盘、邦布与敌人抗性。', color: '#8B7CFF' },
          { to: '/gacha', icon: Shuffle, zh: '抽卡记录', desc: '粘贴抽卡链接导入记录，本地合并保存，统计歪率与保底进度。', color: '#4CC9F0' },
        ].map((f) => (
          <Link key={f.to} to={f.to} className="card card-hover group p-5">
            <div className="flex items-center justify-between">
              <span className="grid h-10 w-10 place-items-center rounded-xl border border-white/[0.06] bg-ink-950/60" style={{ color: f.color }}><f.icon size={18} /></span>
              <ArrowRight size={16} className="text-ink-500 transition-all group-hover:translate-x-1 group-hover:text-amber" />
            </div>
            <div className="mt-4 font-display text-lg font-semibold text-ink-50">{t(f.zh)}</div>
            <p className="mt-1 text-xs leading-relaxed text-ink-300">{f.desc}</p>
          </Link>
        ))}
      </section>

      <div className="grid gap-5 xl:grid-cols-12">
        {/* recent */}
        <section className="xl:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-ink-50">{t('最近计算')}</h2>
            <Link to="/calc" className="text-xs text-amber hover:underline">{t('全部')} ›</Link>
          </div>
          <Card className="divide-y divide-white/[0.06]">
            {recent.length === 0 && <div className="p-8 text-center text-xs text-ink-400">{t('暂无记录')}——{t('伤害计算')}页面会自动保存最近配装。</div>}
            {recent.slice(0, 6).map((r) => (
              <button key={r.id} type="button" onClick={() => { localStorage.setItem(STORAGE_KEYS.build, JSON.stringify(r.build)); navigate('/calc') }}
                className="flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-white/[0.03]">
                <Asset name={r.image} alt={r.name} className="h-11 w-11 rounded-lg" />
                <div className="min-w-0 flex-1"><div className="truncate text-sm font-medium text-ink-50">{r.name}</div><div className="text-[11px] text-ink-400">{t('技能倍率')} {r.mv.toFixed(1)}% · {shortDate(r.time)}</div></div>
                <div className="display-num text-right text-sm font-semibold text-amber">{fmt(r.damage, 0)}</div>
              </button>
            ))}
          </Card>
        </section>

        {/* agents */}
        <section className="xl:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-ink-50">{t('代理人')}</h2>
            <Link to="/codex" className="text-xs text-amber hover:underline">{t('图鉴')} ›</Link>
          </div>
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-5">
            {sRanks.slice(0, 10).map((c) => <AgentCard key={c.id} c={c} />)}
          </div>
        </section>
      </div>

      {/* pipeline strip */}
      <section className="card flex flex-wrap items-center gap-4 p-5">
        <div className="flex items-center gap-2 text-sm font-semibold text-ink-50"><Zap size={15} className="text-amber" />工作流</div>
        <div className="flex flex-wrap items-center gap-2 text-xs text-ink-300">
          <Link to="/codex" className="chip">图鉴查看倍率</Link><span className="text-ink-500">→</span>
          <Link to="/calc" className="chip">伤害计算</Link><span className="text-ink-500">→</span>
          <Link to="/optimize" className="chip">驱动盘优化</Link><span className="text-ink-500">→</span>
          <Link to="/team" className="chip">配队</Link><span className="text-ink-500">→</span>
          <Link to="/gacha" className="chip">抽卡记录</Link>
        </div>
        <div className="ml-auto flex items-center gap-1.5 text-[11px] text-ink-400"><Sparkles size={12} className="text-amber" />引擎 zzzforge · 数据 nanoka · 本地计算</div>
      </section>
    </div>
  )
}

function HexRing() {
  return (
    <svg width="260" height="260" viewBox="0 0 200 200" fill="none">
      <defs><linearGradient id="hg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#FFB524" /><stop offset="1" stopColor="#FF7A1A" /></linearGradient></defs>
      <polygon points="100,12 178,57 178,143 100,188 22,143 22,57" stroke="url(#hg)" strokeWidth="1.2" fill="none" opacity="0.5" />
      <polygon points="100,34 159,68 159,132 100,166 41,132 41,68" stroke="#FFB524" strokeWidth="0.8" fill="none" opacity="0.3" />
      <polygon points="100,58 138,80 138,120 100,142 62,120 62,80" stroke="#FFB524" strokeWidth="0.6" fill="none" opacity="0.2" />
      {Array.from({ length: 6 }).map((_, i) => { const a = (i * 60 - 90) * Math.PI / 180; return <circle key={i} cx={100 + 78 * Math.cos(a)} cy={100 + 78 * Math.sin(a)} r="2.5" fill="#FFB524" opacity="0.7" /> })}
    </svg>
  )
}

export { ELEMENT_COLOR, SPECIALTY_COLOR, ElementIcon, SpecialtyIcon, RarityStars, Chip }
