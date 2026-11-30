import { useEffect, useState } from 'react'
import { ShieldAlert, KeyRound, RefreshCw, ChevronDown, Target, Swords, Sparkles, CheckCircle2, QrCode, Smartphone } from 'lucide-react'
import { Asset, ElementIcon, SpecialtyIcon } from '@/components/icons'
import { Button, Card, CardHeader, Chip, Empty, ProgressBar, SectionTitle, Spinner, Stat } from '@/components/ui'
import { PageHead } from '@/pages/CalcPage'
import { ELEMENT_COLOR, SPECIALTY_COLOR, STAT_ZH } from '@/lib/format'
import { api, type OfficialAgent, type OfficialRole, type OfficialProfile } from '@/lib/api'
import { cn } from '@/lib/cn'

const PART_LABEL: Record<string, string> = {
  set: '套装', main: '主词条', subs: '副词条', level: '等级与技能', weapon: '音擎',
}
const GRADE_COLOR: Record<string, string> = {
  S: '#FFB524', A: '#5EE6A8', B: '#4CC9F0', C: '#B26BFF', D: '#FF6B6B',
}

function GradeRing({ score, grade, size = 56 }: { score: number; grade: string; size?: number }) {
  const color = GRADE_COLOR[grade] ?? '#FFB524'
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox="0 0 40 40" className="h-full w-full -rotate-90">
        <circle cx="20" cy="20" r="17" fill="none" stroke="#26262F" strokeWidth="3" />
        <circle cx="20" cy="20" r="17" fill="none" stroke={color} strokeWidth="3"
                strokeLinecap="round" strokeDasharray={`${score / 100 * 106.8} 106.8`} />
      </svg>
      <div className="absolute inset-0 grid place-items-center">
        <span className="font-display text-lg font-bold" style={{ color }}>{grade}</span>
      </div>
    </div>
  )
}

function AgentRow({ agent, open, onToggle }: { agent: OfficialAgent; open: boolean; onToggle: () => void }) {
  const g = agent.graduation
  const color = GRADE_COLOR[g.grade] ?? '#FFB524'
  return (
    <Card className="overflow-hidden">
      <button type="button" onClick={onToggle} className="flex w-full items-center gap-3 p-3 text-left">
        <Asset name={agent.image} alt={agent.name ?? ''} width={200}
               className="h-16 w-14 shrink-0 rounded-xl" fallbackColor="#15151B" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-bold text-ink-50">{agent.name ?? agent.id}</span>
            {agent.element && (
              <span className="inline-flex items-center gap-1 text-[10px]" style={{ color: ELEMENT_COLOR[agent.element as keyof typeof ELEMENT_COLOR] }}>
                <ElementIcon element={agent.element} size={11} />{agent.element_zh}
              </span>
            )}
            {agent.specialty && (
              <span className="inline-flex items-center gap-1 text-[10px]" style={{ color: SPECIALTY_COLOR[agent.specialty as keyof typeof SPECIALTY_COLOR] }}>
                <SpecialtyIcon specialty={agent.specialty} size={11} />{agent.specialty_zh}
              </span>
            )}
          </div>
          <div className="mt-1 truncate text-[11px] text-ink-400">
            Lv.{agent.level} · 核心 {agent.core_level} · {agent.weapon?.name ?? '无音擎'}
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <Chip className="pointer-events-none text-[10px]">{g.investment.notation}</Chip>
            {g.investment.signature && <Chip className="pointer-events-none text-[10px]">专武</Chip>}
            {Object.entries(agent.set_counts).map(([k, n]) => (
              <Chip key={k} on={n >= 4} className="pointer-events-none text-[10px]">{k} {n}</Chip>
            ))}
          </div>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-right">
            <div className="display-num text-lg font-bold" style={{ color }}>{g.score}</div>
            <div className="text-[10px] text-ink-400">毕业度</div>
          </div>
          <GradeRing score={g.score} grade={g.grade} />
          <ChevronDown size={15} className={cn('text-ink-400 transition-transform', open && 'rotate-180')} />
        </div>
      </button>

      {open && (
        <div className="border-t border-white/[0.06] p-4">
          <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
            <div>
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-ink-100">
                <Target size={13} className="text-amber" /> 差距拆解
                <span className="ml-auto font-normal text-ink-400">基准：{g.baseline}</span>
              </div>
              <div className="space-y-2">
                {Object.entries(g.parts).map(([key, part]) => (
                  <div key={key}>
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-ink-300">{PART_LABEL[key] ?? key}</span>
                      <span className="font-semibold text-ink-100">{part.score}/{part.max}</span>
                    </div>
                    <ProgressBar value={part.score / part.max} height={4} color={part.score === part.max ? '#5EE6A8' : '#FFB524'} />
                    <div className="mt-0.5 text-[10px] text-ink-500">{part.detail}</div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-ink-100">
                <Sparkles size={13} className="text-amber" /> 要补什么
              </div>
              {g.gaps.length === 0 ? (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/[0.06] px-3 py-2 text-xs text-emerald-300">
                  <CheckCircle2 size={14} /> 按官方推荐基准已毕业
                </div>
              ) : (
                <ul className="space-y-1.5">
                  {g.gaps.map((gap, i) => (
                    <li key={i} className="rounded-lg border border-amber/15 bg-amber/[0.05] px-3 py-1.5 text-[11px] text-ink-200">
                      {gap}
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-3 grid grid-cols-2 gap-2">
                <Stat label="抽取进度" value={g.investment.notation} sub={`影画 ${g.investment.cinema}`} size="sm" />
                <Stat label="专武" value={g.investment.signature ? '已装备' : '未装备'} sub={agent.signature_weapon_name ?? '—'} size="sm" />
              </div>
            </div>
          </div>

          <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {agent.discs.map((d) => (
              <div key={d.slot} className="flex gap-2 rounded-lg border border-white/[0.05] bg-ink-950/50 p-2">
                <span className="grid h-7 w-7 shrink-0 place-items-center rounded bg-ink-900 text-[11px] font-bold text-ink-200">{d.slot}</span>
                <div className="min-w-0">
                  <div className="truncate text-[11px] text-ink-100">
                    {d.set_name ?? d.set_id} <span className="text-ink-500">+{d.level}</span>
                  </div>
                  {d.main && (
                    <div className="text-[10px] text-amber">
                      {STAT_ZH[d.main.stat] ?? d.main.stat} {d.main.value.toFixed(d.main.stat.endsWith('_') ? 3 : 0)}
                    </div>
                  )}
                  <div className="mt-0.5 truncate text-[10px] text-ink-400">
                    {d.subs.map((s) => `${STAT_ZH[s.stat] ?? s.stat}×${s.rolls}`).join(' · ')}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  )
}

export function OfficialPage() {
  const [cookie, setCookie] = useState('')
  const [roles, setRoles] = useState<OfficialRole[]>([])
  const [role, setRole] = useState<OfficialRole | null>(null)
  const [profile, setProfile] = useState<OfficialProfile | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [openId, setOpenId] = useState<string | null>(null)
  const [sort, setSort] = useState<'score' | 'cinema'>('score')
  const [qr, setQr] = useState<Awaited<ReturnType<typeof api.loginQr>> | null>(null)
  const [qrStatus, setQrStatus] = useState('Created')
  const [manual, setManual] = useState(false)

  const getRolesWith = async (value: string) => {
    if (!value.trim()) { setError('请先登录'); return }
    setBusy('roles'); setError(''); setProfile(null)
    try {
      const r = await api.officialRoles(value)
      setRoles(r.roles)
      setRole(r.roles[0] ?? null)
      if (!r.roles.length) setError('这个账号下没有绑定绝区零角色')
    } catch (e) { setError(e instanceof Error ? e.message : '获取账号失败') }
    finally { setBusy('') }
  }

  const getRoles = async () => getRolesWith(cookie)

  const startQr = async () => {
    setBusy('qr'); setError(''); setQrStatus('Created')
    try {
      setQr(await api.loginQr())
    } catch (e) { setError(e instanceof Error ? e.message : '生成二维码失败') }
    finally { setBusy('') }
  }

  // Poll every 2s while a QR session is open. Cleanup on unmount or when the
  // session is replaced, so no timer survives a completed login.
  useEffect(() => {
    if (!qr) return
    let stopped = false
    const timer = window.setInterval(async () => {
      if (stopped || !qr) return
      try {
        const result = await api.loginQrStatus(qr.ticket)
        if (stopped) return
        if (result.status === 'Confirmed' && result.cookie) {
          stopped = true
          window.clearInterval(timer)
          setQr(null)
          setCookie(result.cookie)
          void getRolesWith(result.cookie)
          return
        }
        if (result.status === 'Expired' || result.status === 'Cancelled') {
          stopped = true
          window.clearInterval(timer)
          setQr(null)
          setError(result.status === 'Expired' ? '二维码已过期，请重新生成' : '已取消登录')
          return
        }
        setQrStatus(result.status)
      } catch (e) {
        setQrStatus(e instanceof Error ? e.message : '轮询失败')
      }
    }, 2000)
    return () => { stopped = true; window.clearInterval(timer) }
  }, [qr?.ticket])

  const load = async () => {
    if (!role) { setError('请先选择账号'); return }
    setBusy('profile'); setError('')
    try {
      const p = await api.officialProfile(cookie, role.uid, role.region ?? '')
      setProfile(p)
      const worst = [...p.agents].sort((a, b) => a.graduation.score - b.graduation.score)[0]
      setOpenId(worst?.id ?? null)
    } catch (e) { setError(e instanceof Error ? e.message : '读取角色失败') }
    finally { setBusy('') }
  }

  const agents = profile ? [...profile.agents].sort((a, b) =>
    sort === 'score'
      ? a.graduation.score - b.graduation.score
      : b.graduation.investment.cinema - a.graduation.investment.cinema
  ) : []

  return (
    <div className="space-y-6">
      <PageHead title="账号体检" sub="读取米游社全部角色，按官方推荐配装逐项算毕业差距" />

      <Card className="border-amber/25 bg-amber/[0.04] p-4">
        <div className="flex items-start gap-2 text-xs leading-relaxed text-ink-200">
          <ShieldAlert size={16} className="mt-0.5 shrink-0 text-amber" />
          <div>
            <span className="font-semibold text-amber">Cookie 只在本地使用。</span>
            扫码登录后 Cookie 只留在当前页面内存里，不写磁盘、不进浏览器存储、不过第三方中转。
            本功能依赖米游社网页接口，米哈游改版可能失效；请自行评估账号风险。
          </div>
        </div>
      </Card>

      <Card className="p-4">
        {!qr && !cookie && (
          <div className="flex flex-wrap items-center gap-4">
            <Button variant="primary" onClick={() => void startQr()} disabled={busy !== ''}>
              {busy === 'qr' ? <Spinner /> : <QrCode size={16} />}米游社扫码登录
            </Button>
            <span className="text-xs text-ink-400">用米游社 App 扫一扫，确认后自动读取账号，不用按 F12。</span>
            <button type="button" onClick={() => setManual(true)} className="ml-auto text-[11px] text-ink-400 underline-offset-2 hover:text-amber hover:underline">
              改用手动输入 Cookie
            </button>
          </div>
        )}

        {qr && (
          <div className="flex flex-wrap items-start gap-5">
            <img src={qr.qr} alt="米游社登录二维码" className="h-40 w-40 rounded-xl border border-white/10 bg-white p-1" />
            <div>
              <div className="flex items-center gap-2 text-sm font-semibold text-ink-50">
                <Smartphone size={15} className="text-amber" /> 请用米游社 App 扫码
              </div>
              <div className="mt-2 text-xs text-ink-300">状态：{qrStatus === 'Created' ? '等待扫描' : qrStatus === 'Scanned' ? '已扫描，请在手机上确认' : qrStatus}</div>
              <div className="mt-2 text-[11px] text-ink-500">二维码 {Math.floor(qr.expires_in / 60)} 分钟有效，确认后自动继续。</div>
              <Button size="sm" variant="ghost" className="mt-3" onClick={() => setQr(null)}>取消</Button>
            </div>
          </div>
        )}

        {(manual || cookie) && !qr && (
          <div className="flex flex-wrap items-end gap-3">
            <label className="min-w-[280px] flex-1">
              <span className="mb-1.5 flex items-center gap-1 text-[11px] font-medium text-ink-300">
                <KeyRound size={12} /> 米游社 Cookie（手动）
              </span>
              <input type="password" value={cookie} onChange={(e) => setCookie(e.target.value)}
                     placeholder="从浏览器复制完整 Cookie"
                     className="w-full rounded-xl border border-white/[0.09] bg-ink-950 px-3 py-2.5 text-sm text-ink-50 outline-none placeholder:text-ink-500 focus:border-amber/50" />
            </label>
            <Button variant="primary" onClick={() => void getRoles()} disabled={busy !== ''}>
              {busy === 'roles' ? <Spinner /> : <KeyRound size={15} />}读取账号
            </Button>
          </div>
        )}

        {cookie && !qr && (
          <div className="mt-3 flex items-center gap-2 text-[11px] text-emerald-300">
            <CheckCircle2 size={13} /> 已登录，Cookie 仅保存在当前页面
            <button type="button" onClick={() => { setCookie(''); setRoles([]); setRole(null); setProfile(null); setManual(false) }}
                    className="ml-2 text-ink-400 underline-offset-2 hover:underline">退出</button>
          </div>
        )}

        {roles.length > 0 && (
          <div className="mt-4 flex flex-wrap items-end gap-3 border-t border-white/[0.06] pt-4">
            <label className="min-w-[240px]">
              <span className="mb-1.5 block text-[11px] text-ink-300">选择角色</span>
              <select value={role?.uid ?? ''} onChange={(e) => setRole(roles.find((r) => r.uid === e.target.value) ?? null)}
                      className="w-full rounded-xl border border-white/[0.09] bg-ink-950 px-3 py-2.5 text-sm text-ink-50 outline-none">
                {roles.map((r) => <option key={r.uid} value={r.uid}>{r.nickname} · {r.uid} · Lv.{r.level}</option>)}
              </select>
            </label>
            <Button onClick={() => void load()} disabled={busy !== '' || !role}>
              {busy === 'profile' ? <Spinner /> : <RefreshCw size={14} />}读取全部角色并体检
            </Button>
          </div>
        )}
        {error && <div className="mt-3 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">{error}</div>}
      </Card>

      {!profile && !error && (
        <Empty icon={<Swords size={22} />} title="从账号开始"
               sub="拉取你拥有的全部代理人，逐项对照官方推荐配装，给出专武 / 影画 / 套装 / 词条的真实差距。" />
      )}

      {profile && (
        <>
          <Card className="p-4">
            <div className="flex flex-wrap items-center gap-5">
              <Stat label="拥有角色" value={profile.counts.owned} size="sm" />
              <Stat label="读取详情" value={profile.counts.detailed} size="sm" />
              <Stat label="UID" value={profile.uid} size="sm" />
              <div className="ml-auto flex gap-2">
                <Chip on={sort === 'score'} onClick={() => setSort('score')}>差距最大优先</Chip>
                <Chip on={sort === 'cinema'} onClick={() => setSort('cinema')}>影画最高优先</Chip>
              </div>
            </div>
          </Card>

          <SectionTitle>养成与抽取诊断</SectionTitle>
          <div className="space-y-3">
            {agents.map((a) => (
              <AgentRow key={a.id} agent={a} open={openId === a.id}
                        onToggle={() => setOpenId(openId === a.id ? null : a.id)} />
            ))}
          </div>
          <p className="text-[11px] leading-relaxed text-ink-500">
            毕业基准来自游戏内推荐配装（Fairy），包含首选与备选套装、4/5/6 号位主词条和副词条优先级。
            它是官方推荐，不是数学最优解；评分规则在每一项旁边都写明了，方便你自己判断权重是否认同。
          </p>
        </>
      )}
    </div>
  )
}
