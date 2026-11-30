import { forwardRef, type ButtonHTMLAttributes, type ReactNode, type HTMLAttributes, type InputHTMLAttributes } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Search, X } from 'lucide-react'
import { cn } from '@/lib/cn'

export function Card({ className, children, hover, ...rest }: HTMLAttributes<HTMLDivElement> & { hover?: boolean }) {
  return <div className={cn('card', hover && 'card-hover', className)} {...rest}>{children}</div>
}

export function CardHeader({ title, sub, right, className }: { title: ReactNode; sub?: ReactNode; right?: ReactNode; className?: string }) {
  return (
    <div className={cn('flex items-start justify-between gap-3 px-5 pt-4', className)}>
      <div className="min-w-0">
        <div className="panel-title">{title}</div>
        {sub && <div className="mt-1 text-xs text-ink-300">{sub}</div>}
      </div>
      {right && <div className="shrink-0">{right}</div>}
    </div>
  )
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'default' | 'primary' | 'ghost' | 'danger'; size?: 'sm' | 'md'; loading?: boolean }
export const Button = forwardRef<HTMLButtonElement, BtnProps>(function Button({ variant = 'default', size = 'md', loading, className, children, disabled, ...rest }, ref) {
  return (
    <button
      ref={ref}
      className={cn('btn focusable', size === 'sm' && 'btn-sm', variant === 'primary' && 'btn-primary', variant === 'ghost' && 'btn-ghost',
        variant === 'danger' && 'border-red-500/30 bg-red-500/10 text-red-300 hover:not(:disabled):bg-red-500/20', className)}
      disabled={disabled || loading}
      {...rest}
    >
      {loading && <Spinner className="h-4 w-4" />}
      {children}
    </button>
  )
})

export function IconButton({ className, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={cn('btn btn-ghost btn-icon focusable', className)} {...rest}>{children}</button>
}

export function Badge({ children, color, className, solid }: { children: ReactNode; color?: string; className?: string; solid?: boolean }) {
  const style = color ? (solid ? { background: color, color: '#0C0C10', borderColor: color } : { color, borderColor: `${color}66`, background: `${color}1a` }) : undefined
  return <span className={cn('inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-semibold leading-4', className)} style={style}>{children}</span>
}

export function Chip({ on, children, className, onClick, color }: { on?: boolean; children: ReactNode; className?: string; onClick?: () => void; color?: string }) {
  const style = on && color ? { color, borderColor: `${color}88`, background: `${color}22` } : undefined
  return <button type="button" onClick={onClick} className={cn('chip focusable', on && 'chip-on', className)} style={style}>{children}</button>
}

export function Segmented<T extends string | number>({ value, options, onChange, className, size = 'md' }: {
  value: T; options: { value: T; label: ReactNode; color?: string }[]; onChange: (v: T) => void; className?: string; size?: 'sm' | 'md'
}) {
  return (
    <div className={cn('inline-flex rounded-xl border border-white/10 bg-ink-950/70 p-1', className)} role="tablist">
      {options.map((o) => {
        const on = o.value === value
        return (
          <button
            key={String(o.value)} type="button" role="tab" aria-selected={on}
            onClick={() => onChange(o.value)}
            className={cn('focusable rounded-lg font-medium transition-all', size === 'sm' ? 'px-2.5 py-1 text-xs' : 'px-3.5 py-1.5 text-sm',
              on ? 'bg-white/10 text-amber shadow-inner' : 'text-ink-200 hover:text-ink-50')}
            style={on && o.color ? { color: o.color } : undefined}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

export function Toggle({ checked, onChange, label, className }: { checked: boolean; onChange: (v: boolean) => void; label?: ReactNode; className?: string }) {
  return (
    <label className={cn('inline-flex cursor-pointer select-none items-center gap-3', className)}>
      <button
        type="button" role="switch" aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cn('focusable relative h-6 w-11 shrink-0 rounded-full border transition-colors', checked ? 'border-amber/60 bg-amber/80' : 'border-white/15 bg-ink-700')}
      >
        <span className="absolute top-0.5 rounded-full bg-white shadow transition-all" style={{ height: 18, width: 18, left: checked ? 22 : 2 }} />
      </button>
      {label && <span className="text-sm text-ink-100">{label}</span>}
    </label>
  )
}

export function Field({ label, hint, children, className, right }: { label: ReactNode; hint?: ReactNode; children: ReactNode; className?: string; right?: ReactNode }) {
  return (
    <div className={cn('space-y-1.5', className)}>
      <div className="flex items-center justify-between">
        <span className="label mb-0">{label}</span>
        {right}
      </div>
      {children}
      {hint && <div className="text-[11px] text-ink-300">{hint}</div>}
    </div>
  )
}

export function Spinner({ className }: { className?: string }) {
  return <span className={cn('inline-block animate-spin rounded-full border-2 border-current border-t-transparent', className ?? 'h-5 w-5')} />
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('skeleton', className)} />
}

export function Empty({ icon, title, sub, action }: { icon?: ReactNode; title: ReactNode; sub?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
      {icon && <div className="text-ink-400">{icon}</div>}
      <div className="text-sm font-medium text-ink-200">{title}</div>
      {sub && <div className="max-w-sm text-xs text-ink-300">{sub}</div>}
      {action}
    </div>
  )
}

export function ProgressBar({ value, max = 1, color = '#FFB524', className, height = 6 }: { value: number; max?: number; color?: string; className?: string; height?: number }) {
  const w = Math.max(0, Math.min(100, (value / (max || 1)) * 100))
  return (
    <div className={cn('w-full overflow-hidden rounded-full bg-white/[0.06]', className)} style={{ height }}>
      <div className="h-full rounded-full transition-all duration-500" style={{ width: `${w}%`, background: color }} />
    </div>
  )
}

export function Stat({ label, value, sub, color, size = 'md', align = 'left' }: { label: ReactNode; value: ReactNode; sub?: ReactNode; color?: string; size?: 'sm' | 'md' | 'lg'; align?: 'left' | 'center' | 'right' }) {
  return (
    <div className={cn('min-w-0', align === 'center' && 'text-center', align === 'right' && 'text-right')}>
      <div className="panel-title truncate">{label}</div>
      <div className={cn('display-num text-ink-50', size === 'lg' ? 'text-3xl' : size === 'sm' ? 'text-sm' : 'text-lg')} style={color ? { color } : undefined}>{value}</div>
      {sub && <div className="text-[11px] text-ink-300">{sub}</div>}
    </div>
  )
}

// ---- overlays ---------------------------------------------------------------
export function Modal({ open, onClose, title, children, footer, wide, className }: {
  open: boolean; onClose: () => void; title?: ReactNode; children: ReactNode; footer?: ReactNode; wide?: boolean; className?: string
}) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}
          className="fixed inset-0 z-[90] flex items-end justify-center bg-black/70 p-0 backdrop-blur-sm sm:items-center sm:p-6"
          onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
          <motion.div
            initial={{ y: 24, scale: 0.98, opacity: 0 }} animate={{ y: 0, scale: 1, opacity: 1 }} exit={{ y: 16, scale: 0.98, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 380, damping: 32 }}
            className={cn('flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-3xl border border-white/10 bg-ink-900 shadow-lift sm:rounded-2xl', wide ? 'sm:max-w-4xl' : 'sm:max-w-xl', className)}
            role="dialog" aria-modal="true">
            <div className="flex items-center justify-between gap-3 border-b border-white/[0.06] px-5 py-3.5">
              <div className="font-display text-sm font-semibold uppercase tracking-[0.18em] text-ink-100">{title}</div>
              <IconButton onClick={onClose} aria-label="close"><X className="h-4 w-4" /></IconButton>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
            {footer && <div className="flex items-center justify-end gap-2 border-t border-white/[0.06] px-5 py-3">{footer}</div>}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export function Tooltip({ content, children }: { content: ReactNode; children: ReactNode }) {
  return <span title={typeof content === 'string' ? content : undefined} className="inline-flex">{children}</span>
}

export function Tabs<T extends string>({ value, onChange, items, className }: { value: T; onChange: (v: T) => void; items: { value: T; label: ReactNode; count?: number }[]; className?: string }) {
  return (
    <div className={cn('hide-scrollbar flex gap-1 overflow-x-auto border-b border-white/[0.06]', className)}>
      {items.map((it) => {
        const on = it.value === value
        return (
          <button key={it.value} type="button" onClick={() => onChange(it.value)}
            className={cn('focusable relative whitespace-nowrap px-4 py-3 text-sm font-medium transition-colors', on ? 'text-amber' : 'text-ink-300 hover:text-ink-100')}>
            {it.label}
            {it.count !== undefined && <span className="ml-1.5 text-[11px] text-ink-400">{it.count}</span>}
            {on && <motion.span layoutId="tab-underline" className="absolute inset-x-3 -bottom-px h-0.5 bg-amber" />}
          </button>
        )
      })}
    </div>
  )
}

export function SectionTitle({ children, right, className }: { children: ReactNode; right?: ReactNode; className?: string }) {
  return (
    <div className={cn('mb-4 flex items-end justify-between gap-3', className)}>
      <h2 className="font-display text-xl font-semibold tracking-wide text-ink-50">{children}</h2>
      {right}
    </div>
  )
}

export function Kbd({ children }: { children: ReactNode }) { return <span className="kbd">{children}</span> }

export type StepperProps = { value: number; min: number; max: number; onChange: (v: number) => void; step?: number; suffix?: string }
export function Stepper({ value, min, max, onChange, step = 1, suffix }: StepperProps) {
  const clamp = (v: number) => Math.min(max, Math.max(min, v))
  return (
    <div className="inline-flex items-center overflow-hidden rounded-lg border border-white/10 bg-ink-950/70">
      <button type="button" className="px-2.5 py-1.5 text-ink-200 hover:bg-white/5 hover:text-amber" onClick={() => onChange(clamp(value - step))}>−</button>
      <input type="number" value={value} min={min} max={max} step={step} onChange={(e) => onChange(clamp(Number(e.target.value) || min))}
        className="w-14 bg-transparent py-1.5 text-center font-mono text-sm text-ink-50 outline-none" />
      <button type="button" className="px-2.5 py-1.5 text-ink-200 hover:bg-white/5 hover:text-amber" onClick={() => onChange(clamp(value + step))}>+</button>
      {suffix && <span className="pr-2 text-xs text-ink-400">{suffix}</span>}
    </div>
  )
}

export function Input({ icon: Icon, value, onChange, onClear, className, ...rest }: Omit<InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange'> & {
  icon?: typeof Search; value: string; onChange: (v: string) => void; onClear?: () => void
}) {
  return (
    <div className={cn('relative', className)}>
      {Icon && <Icon size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-400" />}
      <input {...rest} value={value} onChange={(e) => onChange(e.target.value)} className={cn('input', Icon && 'pl-9', onClear && value && 'pr-9')} />
      {onClear && value && <button type="button" onClick={onClear} className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-ink-400 hover:text-ink-100"><X size={14} /></button>}
    </div>
  )
}
