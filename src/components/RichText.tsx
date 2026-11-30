import type { Segment } from '@/lib/types'
import { cn } from '@/lib/cn'

/** Renders rich-text segments produced by the backend (text / color / icon / skill). */
export function RichText({ segments, text, className }: { segments?: Segment[] | null; text?: string | null; className?: string }) {
  if (!segments || segments.length === 0) {
    return <p className={cn('whitespace-pre-wrap leading-relaxed', className)}>{text ?? ''}</p>
  }
  return (
    <p className={cn('whitespace-pre-wrap leading-relaxed', className)}>
      {segments.map((s, i) => {
        if (s.type === 'color') {
          const isNum = /^[\d.%+]+$/.test(s.text.trim())
          return <span key={i} style={{ color: s.color ?? undefined }} className={cn(isNum && 'font-semibold')}>{s.text}</span>
        }
        if (s.type === 'skill') return <span key={i} className="rt-skill">{s.text}</span>
        if (s.type === 'icon') return <span key={i} className="rt-skill border-white/20 bg-white/10 text-ink-100">{s.text}</span>
        return <span key={i}>{s.text}</span>
      })}
    </p>
  )
}
