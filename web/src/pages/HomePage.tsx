import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Search } from 'lucide-react'
import { Card } from '@/components/ui'
import { Asset } from '@/components/icons'
import { useApp } from '@/lib/appContext'
import { STORAGE_KEYS } from '@/lib/store'
import { fmt, shortDate } from '@/lib/format'
import type { BuildIn } from '@/lib/types'

interface Recent { id: string; character: string; name: string; image: string; damage: number; mv: number; time: string; build: BuildIn }

/** Neon tag colour lifted from the reference layout: #D7FF3E on near-black. */
const NEON = '#D7FF3E'

interface Feature {
  to: string
  title: string
  desc: string
  tag: string
  image?: string
}

function FeatureGrid({ items }: { items: Feature[] }) {
  return (
    <div className="grid grid-cols-2 gap-2.5 sm:gap-3">
      {items.map((f) => (
        <Link
          key={f.to}
          to={f.to}
          className="group relative flex h-[126px] overflow-hidden rounded-xl bg-ink-900 ring-1 ring-white/[0.06] transition hover:ring-white/[0.16] sm:h-[152px]"
        >
          {f.image && (
            <div className="relative w-[44%] shrink-0 overflow-hidden">
              {/* 立绘出血到卡片左缘；放大并锚定头部，做成头肩特写而不是全身缩略 */}
              <Asset
                name={f.image}
                alt=""
                width={320}
                className="h-full w-full origin-top scale-[1.65] object-cover object-[50%_6%] transition duration-500 group-hover:scale-[1.75]"
                fallbackColor="transparent"
              />
              <div className="absolute inset-y-0 right-0 w-1/2 bg-gradient-to-r from-transparent to-ink-900" />
            </div>
          )}
          <div className="flex min-w-0 flex-1 flex-col justify-center py-3 pl-2 pr-2 sm:py-4 sm:pl-3 sm:pr-4">
            <h3 className="text-[16px] font-bold leading-tight tracking-tight text-ink-50 sm:text-[21px]">{f.title}</h3>
            <p className="mt-1 line-clamp-2 text-[10px] leading-snug text-ink-400 sm:mt-1.5 sm:text-[12px]">{f.desc}</p>
          </div>
          <span
            className="absolute right-2 top-2 rounded px-1.5 py-0.5 text-[9px] font-bold sm:right-2.5 sm:top-2.5 sm:rounded-md sm:px-2 sm:text-[10px]"
            style={{ background: NEON, color: '#15150F' }}
          >
            {f.tag}
          </span>
        </Link>
      ))}
    </div>
  )
}

/** Game matrix — the honest roadmap: ZZZ ships, the rest are planned. */
function GameMatrix() {
  const games = [
    { name: '绝区零', note: '已支持', state: 'live' },
    { name: '原神', note: '规划中', state: 'plan' },
    { name: '崩坏：星穹铁道', note: '规划中', state: 'plan' },
    { name: '星布谷地', note: '12-04 公测', state: 'new' },
  ]
  return (
    <div>
      <div className="mb-2.5 flex items-baseline justify-between">
        <h2 className="font-display text-sm font-semibold tracking-wide text-ink-300">游戏矩阵</h2>
        <span className="text-[11px] text-ink-500">同一套引擎与数据口径</span>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {games.map((g) => (
          <div
            key={g.name}
            className="relative overflow-hidden rounded-lg border border-white/[0.06] bg-ink-900/60 px-3 py-2.5"
          >
            <div className={g.state === 'live' ? 'text-[13px] font-semibold text-ink-50' : 'text-[13px] font-semibold text-ink-300'}>
              {g.name}
            </div>
            <div className="mt-0.5 text-[10px]" style={{ color: g.state === 'live' ? NEON : g.state === 'new' ? '#FFB524' : '#6B6B73' }}>
              {g.note}
            </div>
            {g.state !== 'live' && <div className="pointer-events-none absolute inset-0 bg-ink-950/25" />}
          </div>
        ))}
      </div>
      <p className="mt-2 text-[10px] leading-relaxed text-ink-500">
        星布谷地是生活模拟，没有战斗数值——它能接的是图鉴与建造数据，不是伤害计算。其余两款按同一套乘区引擎移植。
      </p>
    </div>
  )
}


/** Giant diagonal wordmark used as background texture — the official page's
 *  signature move: identity from typography instead of artwork. */
function Wordmark() {
  return (
    <div className="pointer-events-none absolute inset-0 select-none overflow-hidden" aria-hidden>
      <div className="absolute -left-1/4 top-1/2 w-[160%] -translate-y-1/2 -rotate-[18deg]">
        {[0, 1, 2, 3].map((row) => (
          <div
            key={row}
            className="whitespace-nowrap font-display font-black leading-[0.82] tracking-tighter"
            style={{
              fontSize: 'clamp(64px, 11vw, 168px)',
              color: row % 2 === 0 ? 'rgba(255,255,255,0.042)' : 'rgba(248,216,0,0.045)',
            }}
          >
            ZENLESS ZONE ZERO ZENLESS ZONE ZERO ZENLESS
          </div>
        ))}
      </div>
    </div>
  )
}

export function HomePage() {
  const navigate = useNavigate()
  const { t, L, characters, weapons, discs, bangboo, meta, online } = useApp()
  const [recent, setRecent] = useState<Recent[]>([])
  const [uid, setUid] = useState('')

  useEffect(() => {
    try { setRecent(JSON.parse(localStorage.getItem(STORAGE_KEYS.recent) || '[]')) } catch { setRecent([]) }
  }, [])

  // One face for the hero. Prefer an S-rank so the art carries the page.
  const face = useMemo(() => {
    const withArt = characters.filter((c) => c.image)
    return withArt.find((c) => (c.rarity ?? 0) >= 4) ?? withArt[0] ?? null
  }, [characters])

  const counts = meta?.counts ?? {}

  // 卡片立绘：四个 S 级，顺序固定，换数据也不会跳
  const faces = useMemo(
    () => characters
      .filter((c) => (c.rarity ?? 0) >= 4 && c.image && c.id !== face?.id)
      .sort((a, b) => String(a.id).localeCompare(String(b.id)))
      .slice(0, 4),
    [characters, face],
  )

  const features: Feature[] = [
    { to: '/calc', title: '伤害计算', desc: '每一个数字都能追到出处', tag: '八乘区', image: faces[0]?.image },
    { to: '/optimize', title: '驱动盘优化', desc: '在库存里筛出真正能用的', tag: '最优解', image: faces[1]?.image },
    { to: '/codex', title: '角色图鉴', desc: '技能倍率与推荐配装', tag: '全收录', image: faces[2]?.image },
    { to: '/gacha', title: '抽卡记录', desc: '保底进度与五星时间线', tag: '欧非', image: faces[3]?.image },
  ]

  const openUid = () => {
    const value = uid.trim()
    navigate(value ? `/profile?uid=${encodeURIComponent(value)}` : '/profile')
  }

  return (
    <div className="-mt-2 space-y-10">
      {/* ── hero ─────────────────────────────────────────────── */}
      <section className="relative overflow-hidden bg-ink-950">
        <Wordmark />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-ink-950 via-ink-950/70 to-transparent" />

        {face && (
          <div className="pointer-events-none absolute -right-16 bottom-0 top-0 hidden w-[46%] md:block">
            <Asset name={face.image} alt="" width={720}
                   className="h-full w-full opacity-[0.6]"
                   fallbackColor="transparent" />
            <div className="absolute inset-0 bg-gradient-to-r from-ink-950 via-ink-950/40 to-transparent" />
            <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-ink-950 to-transparent" />
          </div>
        )}

        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-ink-950 to-transparent" />
        <div className="relative mx-auto max-w-6xl px-6 py-16 sm:py-20 lg:py-24">
          <div className="flex items-center gap-2 text-[11px] font-semibold tracking-[0.2em] text-amber">
            <span className="h-1.5 w-1.5 rounded-full bg-amber" />
            {t('数据版本')} {meta?.data_version ?? '—'}
            <span className="text-ink-500">·</span>
            <span className="text-ink-400">{t(online ? '在线' : '离线')}</span>
          </div>

          <h1 className="mt-6 max-w-2xl font-display text-4xl font-black leading-[1.05] tracking-tight text-ink-50 sm:text-5xl lg:text-6xl">
            你的绝区零配装
            <br />
            <span className="text-amber">差在哪，说清楚</span>
          </h1>

          <p className="mt-5 max-w-xl text-sm leading-relaxed text-ink-300 sm:text-base">
            输入 UID，用官方推荐配装逐项对照你的套装、主词条和副词条，直接告诉你差多少分、缺什么。
            也可以从零算一枪的伤害，每个乘区都摊开给你看。
          </p>

          <div className="mt-8 flex max-w-lg items-center gap-2">
            <div className="flex flex-1 items-center gap-2 border border-white/15 bg-ink-900/80 px-3 backdrop-blur">
              <Search size={15} className="shrink-0 text-ink-400" />
              <input
                value={uid}
                onChange={(e) => setUid(e.target.value.replace(/\D/g, '').slice(0, 10))}
                onKeyDown={(e) => { if (e.key === 'Enter') openUid() }}
                inputMode="numeric"
                placeholder="输入 UID，例如 1301806568"
                className="w-full bg-transparent py-3 text-sm text-ink-50 outline-none placeholder:text-ink-500"
              />
            </div>
            <button
              type="button"
              onClick={openUid}
              className="shrink-0 bg-amber px-5 py-3 text-sm font-bold text-ink-950 transition hover:brightness-110 active:brightness-95"
            >
              查配装
            </button>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-ink-400">
            <Link to="/calc" className="transition hover:text-amber">伤害计算 →</Link>
            <Link to="/optimize" className="transition hover:text-amber">驱动盘优化 →</Link>
            <Link to="/codex" className="transition hover:text-amber">图鉴 →</Link>
            <span className="text-ink-600">|</span>
            <span className="text-ink-500">
              {counts.character ?? characters.length} 代理人 · {counts.weapon ?? weapons.length} 音擎 ·{' '}
              {counts.equipment ?? discs.length} 驱动盘 · {counts.bangboo ?? bangboo.length} 邦布
            </span>
          </div>
        </div>
      </section>

      {/* ── features: the four doors ──────────────────────────── */}
      <section className="mx-auto max-w-6xl px-6">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="font-display text-sm font-semibold tracking-wide text-ink-300">能做什么</h2>
          <span className="text-[11px] text-ink-500">点进去就是结果，不用先读文档</span>
        </div>
        <FeatureGrid items={features} />
      </section>

      {/* ── recent: quiet, one line each ──────────────────────── */}
      <section className="mx-auto max-w-6xl px-6">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="font-display text-sm font-semibold tracking-wide text-ink-300">{t('最近计算')}</h2>
          <Link to="/calc" className="text-[11px] text-ink-400 transition hover:text-amber">{t('全部')} ›</Link>
        </div>
        <Card className="divide-y divide-white/[0.05]">
          {recent.length === 0 && (
            <div className="px-4 py-6 text-xs text-ink-500">
              {t('暂无记录')}——{t('伤害计算')}页面会自动保存最近配装。
            </div>
          )}
          {recent.slice(0, 5).map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => { localStorage.setItem(STORAGE_KEYS.build, JSON.stringify(r.build)); navigate('/calc') }}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left transition hover:bg-white/[0.03]"
            >
              <Asset name={r.image} alt={r.name} width={80} className="h-9 w-9 shrink-0" />
              <span className="min-w-0 flex-1 truncate text-[13px] text-ink-100">{r.name}</span>
              <span className="text-[11px] text-ink-500">{t('技能倍率')} {r.mv.toFixed(1)}%</span>
              <span className="w-20 text-right text-[13px] font-semibold tabular-nums text-ink-100">{fmt(r.damage, 0)}</span>
              <span className="w-16 text-right text-[11px] text-ink-600">{shortDate(r.time)}</span>
            </button>
          ))}
        </Card>
      </section>

      {/* ── agents: one row, faces not chips ──────────────────── */}
      <section className="mx-auto max-w-6xl px-6 pb-4">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="font-display text-sm font-semibold tracking-wide text-ink-300">{t('代理人')}</h2>
          <Link to="/codex" className="text-[11px] text-ink-400 transition hover:text-amber">{t('图鉴')} ›</Link>
        </div>
        <div className="grid grid-cols-4 gap-2 sm:grid-cols-6 lg:grid-cols-8">
          {characters.filter((c) => (c.rarity ?? 0) >= 4 && c.image && c.id !== face?.id).slice(0, 8).map((c) => (
            <Link key={c.id} to={`/codex/agent/${c.id}`}
                  className="group relative block overflow-hidden bg-ink-900">
              <Asset name={c.image} alt={L(c.zh, c.en)} width={280} className="aspect-[3/4] w-full opacity-80 transition group-hover:opacity-100">
                <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-ink-950 via-ink-950/50 to-transparent" />
                <div className="absolute inset-x-0 bottom-0 p-1.5">
                  <div className="truncate text-[11px] font-semibold text-ink-50">{L(c.zh, c.en)}</div>
                </div>
              </Asset>
            </Link>
          ))}
        </div>
      </section>

      {/* ── game matrix ───────────────────────────────────────── */}
      <section className="mx-auto max-w-6xl px-6">
        <GameMatrix />
      </section>

      {/* ── footer line ──────────────────────────────────────── */}
      <section className="mx-auto max-w-6xl px-6 pb-6">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-white/[0.06] pt-4 text-[11px] text-ink-500">
          <span>引擎 zzzforge</span>
          <span className="text-ink-600">·</span>
          <span>数据 nanoka</span>
          <span className="text-ink-600">·</span>
          <span>计算在浏览器与自托管服务上完成</span>
          <a href="https://github.com/WebExperiments-glitch/zzzforge" target="_blank" rel="noreferrer"
             className="ml-auto inline-flex items-center gap-1 text-ink-400 transition hover:text-amber">
            开源仓库 <ArrowRight size={11} />
          </a>
        </div>
      </section>
    </div>
  )
}
