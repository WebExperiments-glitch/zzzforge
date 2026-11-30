import { useEffect, useState, type ReactNode } from 'react'
import { ChevronDown, Settings2, Sword, Swords, Target, Zap } from 'lucide-react'
import { Button, Segmented, Stepper, Toggle, Card } from '@/components/ui'
import { AgentPicker, EnemyPicker, SkillPicker, WenginePicker } from '@/components/pickers'
import { Asset, RarityStars } from '@/components/icons'
import { RichText } from '@/components/RichText'
import { AgentBanner } from '@/components/results'
import { useApp } from '@/lib/appContext'
import { CRIT_MODE_ZH, SPECIALTY_ZH, SPECIALTY_COLOR, findSkillEntry, fmt, pct, mvAtLevel, presetLabel } from '@/lib/format'
import type { BuildIn, CharacterDetail } from '@/lib/types'
import { cn } from '@/lib/cn'

export function Section({ title, icon: Icon, summary, children, defaultOpen = true, right, className }: {
  title: string; icon?: typeof Settings2; summary?: React.ReactNode; children: ReactNode; defaultOpen?: boolean; right?: ReactNode; className?: string
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <Card className={cn('overflow-hidden', className)}>
      <div className="flex w-full items-center gap-3 px-4 py-3">
        <button type="button" onClick={() => setOpen((o) => !o)} className="focusable flex min-w-0 flex-1 items-center gap-3 text-left">
          {Icon && <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg border border-white/[0.06] bg-ink-950/60 text-amber"><Icon size={14} /></span>}
          <span className="shrink-0 text-sm font-semibold text-ink-50">{title}</span>
          {summary && <span className="min-w-0 flex-1 truncate text-right text-xs text-ink-300">{summary}</span>}
        </button>
        {right && <span className="flex shrink-0 items-center gap-1">{right}</span>}
        <button type="button" onClick={() => setOpen((o) => !o)} className="focusable shrink-0 rounded-md p-1 text-ink-400 hover:text-ink-100">
          <ChevronDown size={16} className={cn('transition-transform', open && 'rotate-180')} />
        </button>
      </div>
      {open && <div className="animate-fade-in border-t border-white/[0.06] p-4">{children}</div>}
    </Card>
  )
}

/** Shared build configuration: agent, level, w-engine, skill, crit, enemy. */
export function BuildConfig({ build, onChange, detail, onOpenDetail, showSkill = true, className }: {
  build: BuildIn; onChange: (patch: Partial<BuildIn>) => void; detail: CharacterDetail | null
  onOpenDetail?: () => void; showSkill?: boolean; className?: string
}) {
  const { t, L, lang, meta, charById, weapons } = useApp()
  const [agentPick, setAgentPick] = useState(false)
  const [wenginePick, setWenginePick] = useState(false)
  const [enemyPick, setEnemyPick] = useState(false)
  const [skillPick, setSkillPick] = useState(false)
  const char = charById[build.character]
  const wengine = build.wengine ? weapons.find((w) => w.id === build.wengine!.id) ?? null : null
  const skill = findSkillEntry(detail?.skill_params ?? [], build.skill_ref, build.skill_level ?? 12)
  const enemyLabel = build.enemy.monster
    ? `怪物 ${build.enemy.monster}`
    : presetLabel(build.enemy.preset, lang, meta?.enemy_presets.find((p) => p.key === build.enemy.preset)?.label)

  // Keep skill_mv in sync with the selected skill reference / level.
  useEffect(() => {
    if (!detail) return
    const table = detail.skill_params ?? []
    if (!table.length) return
    const entry = build.skill_ref ? table.find((e) => e.skill_id === build.skill_ref) : null
    if (!entry) {
      const first = table[0]
      onChange({ skill_ref: first.skill_id, skill_level: build.skill_level ?? 12, skill_mv: mvAtLevel(first, build.skill_level ?? 12) })
      return
    }
    const mv = mvAtLevel(entry, build.skill_level ?? 12)
    if (Math.abs(mv - build.skill_mv) > 1e-9) onChange({ skill_mv: mv })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [detail, build.skill_ref, build.skill_level])

  return (
    <div className={cn('space-y-3', className)}>
      <Section title={`${t('代理人')} · ${t('音擎')}`} icon={Zap}
        summary={char ? `${L(char.zh, char.en)} Lv.${build.level}${wengine ? ` · ${L(wengine.zh, wengine.en)}` : ''}` : undefined}>
        <AgentBanner character={char ?? null} level={build.level} wengine={wengine} wengineLevel={build.wengine?.level} wenginePhase={build.wengine?.phase}
          onPickAgent={() => setAgentPick(true)} onPickWengine={() => setWenginePick(true)} onOpenDetail={onOpenDetail} />
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <div className="label">{t('等级')}</div>
            <Stepper value={build.level} min={1} max={60} onChange={(v) => onChange({ level: v })} suffix="/ 60" />
          </div>
          <div className="flex items-end pb-1">
            <Toggle checked={build.core_bonus} onChange={(v) => onChange({ core_bonus: v })} label={t('核心加成')} />
          </div>
        </div>
        {build.wengine && wengine && (
          <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-white/[0.06] bg-ink-950/50 p-3">
            <Asset name={wengine.image} alt={wengine.name} className="h-12 w-12 rounded-lg" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold text-ink-50">{L(wengine.zh, wengine.en)} <RarityStars rarity={wengine.rarity} size={8} /></div>
              <div className="text-[11px] text-ink-400">{t('满级')} ATK {fmt(wengine.base_atk_max)} · {wengine.sub_stat} {wengine.sub_format?.includes('%') ? pct(wengine.sub_value_max / 10000, 1) : wengine.sub_value_max}</div>
            </div>
            <div className="flex items-center gap-3">
              <div><div className="label">Lv.</div><Stepper value={build.wengine.level} min={1} max={60} onChange={(v) => onChange({ wengine: { ...build.wengine!, level: v } })} /></div>
              <div><div className="label">{t('影响')}</div><Stepper value={build.wengine.phase} min={1} max={5} onChange={(v) => onChange({ wengine: { ...build.wengine!, phase: v } })} /></div>
              <Button size="sm" variant="ghost" onClick={() => onChange({ wengine: null })}>{t('移除')}</Button>
            </div>
          </div>
        )}
      </Section>

      {showSkill && (
        <Section title={`${t('技能')} · ${t('暴击模式')}`} icon={Swords} summary={skill ? `${skill.label} ${skill.mv.toFixed(1)}%` : undefined}>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <div className="label">{t('技能倍率')}</div>
              <button type="button" onClick={() => setSkillPick(true)} className="input flex items-center justify-between text-left hover:border-amber/50">
                <span className="truncate">{skill ? `${skill.label}` : t('选择')}{skill && <span className="ml-2 font-mono text-amber">{skill.mv.toFixed(1)}%</span>}</span>                <span className="text-xs text-ink-400">Lv.{build.skill_level ?? 12} ›</span>
              </button>
              <div className="mt-2"><Stepper value={build.skill_level ?? 12} min={1} max={12} onChange={(v) => onChange({ skill_level: v, skill_mv: skill ? skill.mv + skill.growth * (v - (build.skill_level ?? 12)) : build.skill_mv })} suffix="技能等级" /></div>
            </div>
            <div>
              <div className="label">{t('暴击模式')}</div>
              <Segmented size="sm" value={build.crit_mode} onChange={(v) => onChange({ crit_mode: v })}
                options={(['avg', 'crit', 'nonCrit'] as const).map((m) => ({ value: m, label: CRIT_MODE_ZH[m] }))} className="w-full" />
              <div className="mt-3"><div className="label">{t('额外伤害加成')}</div>
                <Stepper value={Math.round(build.extra_dmg_bonus * 100)} min={-90} max={300} step={5} onChange={(v) => onChange({ extra_dmg_bonus: v / 100 })} suffix="%" /></div>
            </div>
          </div>
        </Section>
      )}

      <Section title={t('目标敌人')} icon={Target} summary={enemyLabel}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs text-ink-300">
            {build.enemy.monster ? `怪物 ${build.enemy.monster}` : enemyLabel}
            {build.enemy.level != null && <span className="ml-2">Lv.{build.enemy.level}</span>}
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Toggle checked={build.enemy.stunned ?? true} onChange={(v) => onChange({ enemy: { ...build.enemy, stunned: v } })} label={t('处于失衡')} />
            <Button size="sm" onClick={() => setEnemyPick(true)}>{t('更换')}</Button>
          </div>
        </div>
        <div className="mt-3 grid grid-cols-3 gap-2">
          <NumField label="DEF" value={build.enemy.defence ?? meta?.enemy_presets.find((p) => p.key === build.enemy.preset)?.defence ?? 952.8} onChange={(v) => onChange({ enemy: { ...build.enemy, defence: v } })} step={1} />
          <NumField label={`${t('抗性')} %`} value={(build.enemy.res ?? meta?.enemy_presets.find((p) => p.key === build.enemy.preset)?.res ?? -0.2) * 100} onChange={(v) => onChange({ enemy: { ...build.enemy, res: v / 100 } })} step={5} />
          <NumField label={t('失衡易伤')} value={build.enemy.stun ?? 1.5} onChange={(v) => onChange({ enemy: { ...build.enemy, stun: v } })} step={0.05} digits={2} />
        </div>
      </Section>

      <AgentPicker open={agentPick} onClose={() => setAgentPick(false)} current={build.character}
        onPick={(c) => onChange({ character: c.id, wengine: null, skill_ref: null, skill_level: 12, flags: [], set_stacks: {}, discs: build.discs })} />
      <WenginePicker open={wenginePick} onClose={() => setWenginePick(false)} current={build.wengine?.id} specialty={char?.specialty} allowNone
        onPick={(w) => onChange({ wengine: w ? { id: w.id, level: Math.min(60, w.max_level || 60), phase: 1 } : null })} />
      <EnemyPicker open={enemyPick} onClose={() => setEnemyPick(false)} enemy={build.enemy} element={char?.element}
        onPick={(e) => onChange({ enemy: { preset: e.preset ?? null, monster: e.monster ?? null, instance: e.instance ?? null, level: e.level ?? 60, stunned: build.enemy.stunned ?? true } })} />
      <SkillPicker open={skillPick} onClose={() => setSkillPick(false)} detail={detail} skillRef={build.skill_ref} level={build.skill_level ?? 12}
        onPick={(ref, lv) => { const e = findSkillEntry(detail?.skill_params ?? [], ref, lv); onChange({ skill_ref: ref, skill_level: lv, skill_mv: e?.mv ?? build.skill_mv }) }} />
    </div>
  )
}

export function NumField({ label, value, onChange, step = 1, digits, min, max }: { label: string; value: number; onChange: (v: number) => void; step?: number; digits?: number; min?: number; max?: number }) {
  return (
    <div>
      <div className="label">{label}</div>
      <input type="number" step={step} min={min} max={max} value={digits !== undefined ? Number(value.toFixed(digits)) : Math.round(value)}
        onChange={(e) => onChange(Number(e.target.value) || 0)} className="input font-mono" />
    </div>
  )
}

export { Sword }
