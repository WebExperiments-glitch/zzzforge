import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowUpRight, Info } from 'lucide-react'
import { useApp } from '@/lib/appContext'
import { CRIT_MODE_ZH, ELEMENT_COLOR, ELEMENT_ZH, SPECIALTY_ZH, SPECIALTY_COLOR, fmt, isPctStat, pct, presetLabel as fmtPreset, statLabel } from '@/lib/format'
import type { CalcResult, Panel, SetBlock, Zone } from '@/lib/types'
import { Asset, ElementIcon, SpecialtyIcon, RarityStars } from '@/components/icons'
import { RichText } from '@/components/RichText'
import { cn } from '@/lib/cn'

export const ZONE_ZH: Record<string, string> = {
  base: '攻击 × 倍率', damage_bonus: '增伤区', crit: '暴击区', defence: '防御区', resistance: '抗性区',
  stun_vulnerability: '失衡易伤区', level_suppress: '等级压制区', dmg_taken: '易伤区', sheer: '贯穿区',
}
export const ZONE_EN: Record<string, string> = {
  base: 'ATK × MV', damage_bonus: 'DMG Bonus', crit: 'Crit', defence: 'DEF', resistance: 'RES', stun_vulnerability: 'Stun Vuln.',
  level_suppress: 'Lv. Suppress', dmg_taken: 'Vulnerability', sheer: 'Sheer',
}

function useCountUp(value: number, duration = 0.5) {
  const [display, setDisplay] = useState(value)
  const prev = useRef(value)
  useEffect(() => {
    const from = prev.current
    prev.current = value
    const start = performance.now()
    let raf = 0
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / (duration * 1000))
      const e = 1 - Math.pow(1 - p, 3)
      setDisplay(from + (value - from) * e)
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [value, duration])
  return display
}

// --------------------------------------------------------------- damage hero
export function DamageHero({ result, baseline, loading, error }: { result: CalcResult | null; baseline?: number | null; loading?: boolean; error?: string | null }) {
  const { t, lang, meta } = useApp()
  const n = useCountUp(result?.damage ?? 0)
  const char = result?.character
  const color = char?.element ? ELEMENT_COLOR[char.element] : '#FFB524'
  const enemy = result?.enemy
  const presetLabel = (key?: string | null) => fmtPreset(key, lang, meta?.enemy_presets.find((p) => p.key === key)?.label)
  const enemyRes = typeof enemy?.res === 'number' ? enemy.res : null
  const delta = baseline != null && result ? (result.damage / baseline - 1) * 100 : null
  return (
    <div className="card corner relative overflow-hidden p-5 sm:p-6">
      <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full blur-3xl" style={{ background: `${color}22` }} />
      <div className="pointer-events-none absolute inset-0 bg-grid opacity-40" />
      <div className="relative flex flex-col gap-5 md:flex-row md:items-end md:justify-between">
        <div>
          <div className="panel-title flex items-center gap-2">
            {char && <><ElementIcon element={char.element} size={12} />{char.element_zh}<span className="text-ink-500">/</span><SpecialtyIcon specialty={char.specialty} size={12} />{char.specialty_zh}</>}
            <span className="text-ink-500">·</span><span>{t('期望伤害')}</span>
          </div>
          {result?.scaling === 'def' && (
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center gap-1 rounded border border-amber/30 bg-amber/[0.08] px-2 py-1 text-[10px] font-semibold text-amber">
                锋御职业 · 倍率作用于防御力 {fmt(result.scaled_stat, 0)}
              </span>
              {result.damage_type === 'sharp' && (
                <span className="inline-flex items-center rounded border border-white/15 px-2 py-1 text-[10px] text-ink-300">
                  锐化伤害 · 锐暴 {fmt(result.sharp_crit_dmg * 100, 1)}%
                </span>
              )}
            </div>
          )}
          <div className="mt-2 flex items-baseline gap-3">
            <span className="display-num text-5xl font-bold text-ink-50 sm:text-6xl" style={{ textShadow: `0 0 32px ${color}55` }}>
              {loading ? <span className="inline-block h-12 w-48 animate-pulse rounded-lg bg-white/[0.06]" /> : error ? '—' : fmt(n, 0)}
            </span>
            {delta !== null && (
              <span className={cn('inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-xs font-semibold', delta >= 0 ? 'bg-emerald-500/15 text-emerald-300' : 'bg-red-500/15 text-red-300')}>
                <ArrowUpRight size={12} className={cn(delta < 0 && 'rotate-90')} />{delta >= 0 ? '+' : ''}{delta.toFixed(1)}%
              </span>
            )}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-300">
            {result && <>
              <span>{t('技能倍率')} <b className="font-mono text-ink-100">{result.skill_mv.toFixed(1)}%</b></span>
              <span>{t('暴击模式')} <b className="text-ink-100">{CRIT_MODE_ZH[result.crit_mode]}</b></span>
              <span>暴击 <b className="font-mono text-ink-100">{pct(result.panel.crit)}</b> / <b className="font-mono text-ink-100">{pct(result.panel.crit_dmg)}</b></span>
            </>}
          </div>
        </div>
        {enemy && (
          <div className="rounded-xl border border-white/[0.06] bg-ink-950/60 px-4 py-3 text-xs">
            <div className="panel-title mb-1.5">{t('目标敌人')}</div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-ink-200">
              <span className="text-ink-100">{enemy.monster ? `${enemy.monster}` : (presetLabel(enemy.preset) ?? enemy.preset ?? '自定义')}</span>
              <span>Lv.{enemy.level ?? 60}</span>
              <span>DEF <b className="font-mono text-ink-50">{fmt(enemy.defence, 1)}</b></span>
              <span>RES <b className="font-mono" style={{ color: (enemyRes ?? 0) < 0 ? '#5EE6A8' : (enemyRes ?? 0) > 0 ? '#FF6B6B' : '#D2D2DC' }}>{pct(enemyRes, 0)}</b></span>
              {enemy.stunned && <span className="text-amber">失衡 ×{(enemy.stun ?? 1).toFixed(2)}</span>}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

// ------------------------------------------------------------------- panel ---
export function PanelView({ panel, element, className, compact }: { panel: Panel; element?: string | null; className?: string; compact?: boolean }) {
  const { lang, t, tables } = useApp()
  const L = (k: string) => statLabel(k, lang, tables)
  const elKey = element ? `${element}_dmg_` : null
  const elDmg = elKey ? panel.elemental_dmg?.[elKey] ?? 0 : 0
  const rows: { k: string; v: React.ReactNode; sub?: React.ReactNode; color?: string }[] = [
    { k: 'HP', v: fmt(panel.hp), sub: `${fmt(panel.hp_base)} × 1+${pct(panel.hp_pct)}${panel.hp_flat ? ` +${fmt(panel.hp_flat)}` : ''}` },
    { k: 'ATK', v: fmt(panel.atk), sub: `${fmt(panel.base_atk)} × 1+${pct(panel.atk_pct)}${panel.atk_flat ? ` +${fmt(panel.atk_flat)}` : ''}`, color: '#FFB524' },
    { k: 'DEF', v: fmt(panel.defence), sub: `${fmt(panel.def_base)} × 1+${pct(panel.def_pct)}${panel.def_flat ? ` +${fmt(panel.def_flat)}` : ''}` },
    { k: 'IMPACT', v: fmt(panel.impact) },
    { k: 'CRIT', v: pct(panel.crit), color: '#5CC8FF' },
    { k: 'CRIT DMG', v: pct(panel.crit_dmg), color: '#5CC8FF' },
    { k: 'PEN', v: pct(panel.pen_rate), sub: panel.pen ? `固定 ${fmt(panel.pen)}` : undefined },
    { k: 'ANOMALY PROF', v: fmt(panel.anom_prof) },
    { k: 'ANOMALY MASTERY', v: fmt(panel.anom_mas) },
    { k: 'ENERGY REGEN', v: fmt(panel.ener_regen, 2) },
  ]
  if (elDmg > 0 || panel.dmg_bonus > 0) rows.push({ k: element ? `${ELEMENT_ZH[element as keyof typeof ELEMENT_ZH] ?? element} DMG`.toUpperCase() : 'DMG BONUS', v: pct(elDmg + panel.dmg_bonus), color: element ? ELEMENT_COLOR[element as keyof typeof ELEMENT_COLOR] : undefined })
  if (!compact) rows.push({ k: 'DEF IGNORE', v: pct(panel.def_ign) }, { k: 'RES IGNORE', v: pct(panel.res_ign) })
  const zh = lang === 'zh'
  return (
    <div className={cn('grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-4', className)}>
      {rows.map((r, i) => (
        <div key={r.k} className="rounded-xl border border-white/[0.05] bg-ink-950/50 px-3 py-2.5">
          <div className="truncate text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-400">{zh ? ({ HP: '生命值', ATK: '攻击力', DEF: '防御力', IMPACT: '冲击力', CRIT: '暴击率', 'CRIT DMG': '暴击伤害', PEN: '穿透率', 'ANOMALY PROF': '异常精通', 'ANOMALY MASTERY': '异常掌控', 'ENERGY REGEN': '能量自动回复', 'DEF IGNORE': '无视防御', 'RES IGNORE': '无视抗性' } as Record<string, string>)[r.k] ?? r.k : r.k}</div>
          <div className="display-num mt-0.5 text-base font-semibold text-ink-50" style={r.color ? { color: r.color } : undefined}>{r.v}</div>
          {r.sub && <div className="truncate text-[10px] text-ink-400">{r.sub}</div>}
        </div>
      ))}
    </div>
  )
}

// ------------------------------------------------------------------- zones ---
export function ZoneBreakdown({ zones, className }: { zones: Zone[]; className?: string }) {
  const { lang } = useApp()
  const name = (z: Zone) => (lang === 'en' ? ZONE_EN[z.name] : ZONE_ZH[z.name]) ?? z.name
  const max = Math.max(...zones.map((z) => z.value), 1)
  const first = zones[0]
  return (
    <div className={cn('space-y-2', className)}>
      {zones.map((z, i) => (
        <div key={z.name + i} className="group">
          <div className="flex items-center justify-between text-xs">
            <span className="text-ink-200">{name(z)}</span>
            <span className="font-mono text-ink-50">{z.name === 'base' ? fmt(z.value, 0) : `×${z.value.toFixed(z.value < 0.1 ? 4 : 3)}`}</span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white/[0.05]">
            <motion.div initial={{ width: 0 }} animate={{ width: `${(z.value / max) * 100}%` }} transition={{ duration: 0.6, delay: i * 0.04 }}
              className="h-full rounded-full" style={{ background: z.name === 'base' ? 'linear-gradient(90deg,#FFB524,#FF7A1A)' : i % 2 ? '#8B7CFF' : '#5CC8FF' }} />
          </div>
          {z.detail && <div className="mt-0.5 truncate font-mono text-[10px] text-ink-400">{z.detail}</div>}
        </div>
      ))}
      <div className="mt-3 flex items-center justify-between border-t border-white/[0.06] pt-3 text-xs">
        <span className="text-ink-300">{first?.name === 'base' ? '乘区连乘' : ''}</span>
        <span className="font-mono text-ink-100">{zones.map((z) => (z.name === 'base' ? fmt(z.value, 0) : z.value.toFixed(3))).join(' × ')}</span>
      </div>
    </div>
  )
}

// -------------------------------------------------------------------- sets ---
export function SetSummary({ sets, className, compact }: { sets: SetBlock[]; className?: string; compact?: boolean }) {
  const { discByKey } = useApp()
  return (
    <div className={cn('space-y-2', className)}>
      {sets.length === 0 && <div className="text-xs text-ink-400">未激活任何套装效果</div>}
      {sets.map((s) => {
        const icon = discByKey[s.key]?.icon
        return (
          <div key={s.key} className={cn('rounded-xl border bg-ink-950/50 p-3', s.set4?.active ? 'border-amber/30' : 'border-white/[0.06]')}>
            <div className="flex items-center gap-2.5">
              <Asset name={icon} alt={s.name} className="h-8 w-8 rounded-md" />
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-semibold text-ink-50">{s.name} <span className="ml-1 font-mono text-xs text-ink-300">×{s.count}</span></div>
                {!compact && <div className="text-[11px] text-ink-400">{s.touched?.length ? `影响：${s.touched.join(' · ')}` : ''}</div>}
              </div>
              <div className="flex gap-1">
                <span className={cn('rounded px-1.5 py-0.5 text-[10px] font-semibold', s.set2?.active ? 'bg-amber/15 text-amber' : 'bg-white/5 text-ink-400')}>2件</span>
                <span className={cn('rounded px-1.5 py-0.5 text-[10px] font-semibold', s.set4?.active ? 'bg-amber/15 text-amber' : 'bg-white/5 text-ink-400')}>4件</span>
              </div>
            </div>
            {!compact && (s.set4?.active || s.set2?.active) && (
              <div className="mt-2 space-y-1.5 text-xs leading-relaxed text-ink-200">
                {s.set2?.active && <p><span className="mr-1 text-amber">2件</span>{s.set2.text}</p>}
                {s.set4?.active && <p><span className="mr-1 text-amber">4件</span>{s.set4.text}</p>}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

// -------------------------------------------------------------- agent banner
export function AgentBanner({ character, level, wengine, wengineLevel, wenginePhase, onPickAgent, onPickWengine, onOpenDetail }: {
  character: CalcResult['character'] | null | undefined; level?: number
  wengine?: CalcResult['wengine'] | null; wengineLevel?: number | null; wenginePhase?: number | null
  onPickAgent?: () => void; onPickWengine?: () => void; onOpenDetail?: () => void
}) {
  const { t, L } = useApp()
  if (!character) return null
  return (
    <div className="flex items-center gap-4">
      <button type="button" onClick={onOpenDetail} className="group relative shrink-0">
        <Asset name={character.image} alt={character.name} className="h-20 w-20 rounded-2xl border border-white/10 sm:h-24 sm:w-24" />
        <span className="absolute inset-x-0 bottom-0 rounded-b-2xl bg-gradient-to-t from-black/70 to-transparent px-1.5 pb-1 text-left text-[10px] font-bold tracking-wider text-white/80">LV {level ?? 60}</span>
      </button>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <ElementIcon element={character.element} size={14} />
          <h3 className="truncate font-display text-xl font-semibold text-ink-50 sm:text-2xl">{L(character.zh, character.en)}</h3>
          <RarityStars rarity={character.rarity} size={9} />
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-300">
          <span className="inline-flex items-center gap-1"><SpecialtyIcon specialty={character.specialty} size={12} />{character.specialty_zh}</span>
          {character.camp && <span>· {Object.values(character.camp)[0]}</span>}
          <span className="text-ink-500">·</span>
          <button type="button" onClick={onPickWengine} className={cn('inline-flex max-w-[220px] items-center gap-1 truncate rounded-md border border-white/10 bg-ink-850 px-2 py-0.5 hover:border-amber/50', !wengine && 'text-ink-400')}>
            {wengine ? <><span className="truncate text-ink-100">{L(wengine.zh, wengine.en)}</span><span className="text-ink-400">Lv.{wengineLevel} · 影响{wenginePhase}</span></> : '+ 音擎'}
          </button>
        </div>
        {onPickAgent && <button type="button" onClick={onPickAgent} className="mt-2 text-[11px] font-medium text-amber hover:underline">{t('更换')}{t('代理人')}</button>}
      </div>
    </div>
  )
}

export function SkillText({ name, text, segments, params }: { name?: string; text?: string; segments?: Parameters<typeof RichText>[0]['segments']; params?: { label: string; mv: number; growth: number }[] }) {
  return (
    <div className="space-y-1">
      {name && <div className="text-sm font-semibold text-ink-50">{name}</div>}
      <RichText segments={segments} text={text} className="text-xs text-ink-200" />
      {params && params.length > 0 && (
        <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-ink-400">
          {params.map((p, i) => <span key={i}>{p.label} <b className="font-mono text-ink-100">{p.mv.toFixed(1)}%</b>{p.growth ? <span className="text-ink-400"> (+{p.growth.toFixed(1)})</span> : null}</span>)}
        </div>
      )}
    </div>
  )
}
