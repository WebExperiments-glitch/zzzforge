import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Calculator, Gauge, Home, Library, Settings, Shuffle, Users, UserRound, Swords, MoreHorizontal, X } from 'lucide-react'
import { Logo, Hazard } from '@/components/icons'
import { useApp } from '@/lib/appContext'
import { cn } from '@/lib/cn'
import { ACCOUNT_CHECKUP } from '@/lib/features'

const NAV = [
  { to: '/', icon: Home, zh: '首页', end: true },
  { to: '/calc', icon: Calculator, zh: '伤害计算' },
  { to: '/optimize', icon: Gauge, zh: '驱动盘优化' },
  { to: '/codex', icon: Library, zh: '图鉴' },
  { to: '/profile', icon: UserRound, zh: '玩家查询' },
  ...(ACCOUNT_CHECKUP ? [{ to: '/official', icon: Swords, zh: '账号体检' }] : []),
  { to: '/team', icon: Users, zh: '配队' },
  { to: '/gacha', icon: Shuffle, zh: '抽卡记录' },
]
const GROUPS: { label: string; items: typeof NAV }[] = [
  { label: '工坊', items: NAV.slice(1, 3) },
  { label: '资料', items: NAV.slice(3, 6) },
]
const MOBILE_TABS = [NAV[0], NAV[1], NAV[2], NAV[3]]

export function AppShell() {
  const { t, meta, online, settings } = useApp()
  const loc = useLocation()
  const [more, setMore] = useState(false)
  const title = NAV.find((n) => (n.end ? loc.pathname === n.to : loc.pathname.startsWith(n.to) && n.to !== '/'))?.zh
    ?? (loc.pathname.startsWith('/codex') ? '图鉴' : loc.pathname.startsWith('/settings') ? '设置' : '')

  return (
    <div className="min-h-full pb-[calc(72px+var(--sab))] lg:pb-0">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[248px] flex-col border-r border-white/[0.06] bg-ink-900/90 backdrop-blur-xl lg:flex">
        <div className="bg-grid px-5 pb-5 pt-6">
          <Logo />
          <p className="mt-4 text-[11px] leading-relaxed text-ink-300">基于开源引擎 zzzforge 的伤害计算器与驱动盘优化器。</p>
        </div>
        <Hazard className="opacity-70" />
        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
          <NavItem item={NAV[0]} t={t} />
          {GROUPS.map((g) => (
            <div key={g.label}>
              <div className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.25em] text-ink-400">{g.label}</div>
              <div className="space-y-1">{g.items.map((it) => <NavItem key={it.to} item={it} t={t} />)}</div>
            </div>
          ))}
        </nav>
        <div className="space-y-3 border-t border-white/[0.06] px-3 py-4">
          <NavItem item={{ to: '/settings', icon: Settings, zh: '设置' }} t={t} />
          <div className="flex items-center justify-between px-3 text-[11px] text-ink-300">
            <span className="inline-flex items-center gap-1.5">
              <span className={cn('h-1.5 w-1.5 rounded-full', online ? 'bg-emerald-400 shadow-[0_0_8px_#34d399]' : 'bg-red-400')} />
              {online ? t('在线') : t('离线')}
            </span>
            <span className="font-mono text-ink-400">data {meta?.data_version ?? '—'}</span>
          </div>
        </div>
      </aside>

      {/* mobile top bar */}
      <header className="fixed inset-x-0 top-0 z-40 flex h-[calc(3.5rem+var(--sat))] items-end justify-between border-b border-white/[0.06] bg-ink-950/85 px-4 pb-0 backdrop-blur-xl lg:hidden">
        <div className="flex h-14 flex-1 items-center justify-between">
          <Logo compact />
          <div className="font-display text-sm font-semibold tracking-[0.2em] text-ink-100">{title && t(title)}</div>
          <span className={cn('h-2 w-2 rounded-full', online ? 'bg-emerald-400' : 'bg-red-400')} />
        </div>
      </header>

      <main className="lg:pl-[248px]">
        <div className="min-h-screen pt-[calc(3.5rem+var(--sat))] lg:pt-0">
          <div className="mx-auto w-full max-w-[1440px] px-4 py-5 sm:px-6 md:py-7 lg:px-8 lg:py-8">
            <Outlet />
          </div>
        </div>
      </main>

      {/* mobile bottom tabs */}
      <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-white/[0.06] bg-ink-950/92 backdrop-blur-xl lg:hidden" style={{ paddingBottom: 'var(--sab)' }}>
        <div className="grid grid-cols-5">
          {MOBILE_TABS.map((it) => (
            <NavLink key={it.to} to={it.to} end={it.end}
              className={({ isActive }) => cn('flex flex-col items-center gap-1 py-2.5 text-[10px] font-medium transition-colors', isActive ? 'text-amber' : 'text-ink-300')}>
              <it.icon size={20} strokeWidth={2.2} />
              {t(it.zh)}
            </NavLink>
          ))}
          <button type="button" onClick={() => setMore(true)} className={cn('flex flex-col items-center gap-1 py-2.5 text-[10px] font-medium', loc.pathname === '/team' || loc.pathname === '/gacha' || loc.pathname === '/settings' ? 'text-amber' : 'text-ink-300')}>
            <MoreHorizontal size={20} strokeWidth={2.2} />
            {t('更多')}
          </button>
        </div>
      </nav>

      <AnimatePresence>
        {more && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 bg-black/70 lg:hidden" onClick={() => setMore(false)}>
            <motion.div initial={{ y: 80 }} animate={{ y: 0 }} exit={{ y: 80 }} transition={{ type: 'spring', stiffness: 380, damping: 32 }}
              onClick={(e) => e.stopPropagation()}
              className="absolute inset-x-0 bottom-0 rounded-t-3xl border-t border-white/10 bg-ink-900 p-5" style={{ paddingBottom: 'calc(var(--sab) + 20px)' }}>
              <div className="mx-auto mb-4 h-1 w-10 rounded-full bg-white/15" />
              <div className="mb-3 flex items-center justify-between">
                <span className="panel-title">{t('更多')}</span>
                <button className="btn btn-ghost btn-icon" onClick={() => setMore(false)}><X size={16} /></button>
              </div>
              <div className="grid grid-cols-3 gap-3">
                {[NAV[4], NAV[5], { to: '/settings', icon: Settings, zh: '设置' }].map((it) => (
                  <NavLink key={it.to} to={it.to} onClick={() => setMore(false)} className="card card-hover flex flex-col items-center gap-2 py-4 text-xs text-ink-100">
                    <it.icon size={22} className="text-amber" />{t(it.zh)}
                  </NavLink>
                ))}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      <span className="hidden" data-theme={settings.oled ? 'oled' : 'dark'} />
    </div>
  )
}

function NavItem({ item, t }: { item: { to: string; icon: typeof Home; zh: string; end?: boolean }; t: (s: string) => string }) {
  return (
    <NavLink to={item.to} end={item.end}
      className={({ isActive }) => cn('group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all',
        isActive ? 'bg-gradient-to-r from-amber/15 to-transparent text-amber' : 'text-ink-200 hover:bg-white/[0.04] hover:text-ink-50')}>
      {({ isActive }) => (
        <>
          {isActive && <motion.span layoutId="nav-ind" className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r bg-amber shadow-[0_0_12px_#FFB524]" />}
          <item.icon size={18} strokeWidth={2.2} className={isActive ? 'text-amber' : 'text-ink-300 group-hover:text-ink-100'} />
          <span>{t(item.zh)}</span>
        </>
      )}
    </NavLink>
  )
}
