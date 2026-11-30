import { useId, useState } from 'react'
import { Zap, Flame, Snowflake, Swords, Hexagon, Wind, Sparkles, Sword, Hammer, Atom, HeartHandshake, Shield, ShieldCheck, ImageOff } from 'lucide-react'
import type { ElementKey, SpecialtyKey } from '@/lib/types'
import { ELEMENT_COLOR, SPECIALTY_COLOR, rarityColor } from '@/lib/format'
import { imgUrl } from '@/lib/api'
import { cn } from '@/lib/cn'

const EL_ICON: Record<ElementKey, typeof Zap> = {
  electric: Zap, fire: Flame, ice: Snowflake, physical: Swords, ether: Hexagon, wind: Wind, frost: Snowflake, lumiflux: Sparkles,
}
const SP_ICON: Record<SpecialtyKey, typeof Sword> = {
  attack: Sword, stun: Hammer, anomaly: Atom, support: HeartHandshake, defense: Shield,
  rupture: Swords, armorer: ShieldCheck,
}

export function ElementIcon({ element, size = 16, className }: { element?: ElementKey | string | null; size?: number; className?: string }) {
  const key = (element || 'physical') as ElementKey
  const Icon = EL_ICON[key] ?? Swords
  return <Icon size={size} className={className} style={{ color: ELEMENT_COLOR[key] }} strokeWidth={2.2} />
}

export function SpecialtyIcon({ specialty, size = 16, className }: { specialty?: SpecialtyKey | string | null; size?: number; className?: string }) {
  const key = (specialty || 'attack') as SpecialtyKey
  const Icon = SP_ICON[key] ?? Sword
  return <Icon size={size} className={className} style={{ color: SPECIALTY_COLOR[key] }} strokeWidth={2.2} />
}

export function RarityStars({ rarity, size = 10, className }: { rarity: number | string | null | undefined; size?: number; className?: string }) {
  const n = typeof rarity === 'string' ? (rarity === 'S' ? 5 : rarity === 'A' ? 4 : 3) : rarity ?? 0
  return (
    <span className={cn('inline-flex gap-0.5', className)} title={`${n}★`}>
      {Array.from({ length: n }).map((_, i) => (
        <svg key={i} width={size} height={size} viewBox="0 0 24 24" fill={rarityColor(rarity)}>
          <path d="M12 2.5l2.9 6.3 6.9.8-5.1 4.7 1.4 6.8L12 17.7 5.9 21.1l1.4-6.8-5.1-4.7 6.9-.8z" />
        </svg>
      ))}
    </span>
  )
}

/** Dataset image with graceful fallback (initial letter on a dark tile). */
export function Asset({ name, alt, className, fallbackColor = '#26262F', width = 320, children }: {
  name?: string | null; alt?: string; className?: string; fallbackColor?: string
  // Downscaled variant width. Source portraits are ~1268x1716 / 200-700 KB, so a
  // list of 62 agents would otherwise pull tens of megabytes. Pass 640+ only for
  // full-size detail views.
  width?: number
  children?: React.ReactNode
}) {
  const [failed, setFailed] = useState(false)
  const src = imgUrl(name, width)
  const style = { backgroundColor: fallbackColor }
  if (!src || failed) {
    return (
      <div className={cn('relative flex items-center justify-center overflow-hidden', className)} style={style}>
        {name ? <span className="font-display text-xl font-bold text-white/20">{alt?.slice(0, 1) ?? '?'}</span> : <ImageOff className="h-5 w-5 text-white/15" />}
        {children}
      </div>
    )
  }
  return (
    <div className={cn('relative overflow-hidden', className)} style={style}>
      <img src={src} alt={alt ?? ''} loading="lazy" decoding="async" onError={() => setFailed(true)} className="h-full w-full object-cover object-top" draggable={false} />
      {children}
    </div>
  )
}

export function Logo({ className, compact }: { className?: string; compact?: boolean }) {
  const gid = 'logo-grad-' + useId().replace(/:/g, '')
  return (
    <div className={cn('flex items-center gap-3', className)}>
      <svg width={compact ? 30 : 36} height={compact ? 30 : 36} viewBox="0 0 64 64" aria-hidden>
        <defs>
          <linearGradient id={gid} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#FFB524" /><stop offset="1" stopColor="#FF7A1A" />
          </linearGradient>
        </defs>
        <path d="M32 6 54 19v26L32 58 10 45V19z" fill="none" stroke={`url(#${gid})`} strokeWidth="4" strokeLinejoin="round" />
        <path d="M37 15 21 37h9l-5 13 17-24h-10z" fill={`url(#${gid})`} />
      </svg>
      {!compact && (
        <div className="leading-none">
          <div className="font-display text-[19px] font-bold tracking-[0.22em] text-ink-50">ZZZ <span className="text-amber">FORGE</span></div>
          <div className="mt-1 text-[10px] tracking-[0.3em] text-ink-300">绝区零配装工坊</div>
        </div>
      )}
    </div>
  )
}

export function Hazard({ className }: { className?: string }) {
  return <div className={cn('hazard-bar', className)} />
}
