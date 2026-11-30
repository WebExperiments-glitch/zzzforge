import { useEffect, useMemo, useState } from 'react'
import { ClipboardPaste, Download, Trash2, Upload, ShieldCheck, TrendingDown, Star, Info } from 'lucide-react'
import { Button, Card, CardHeader, Chip, Empty, Tabs, Stat } from '@/components/ui'
import { PageHead } from '@/pages/CalcPage'
import { useApp } from '@/lib/appContext'
import { api } from '@/lib/api'
import { STORAGE_KEYS, copyText, download, usePersistentState } from '@/lib/store'
import { fmt, shortDate } from '@/lib/format'
import type { GachaItem } from '@/lib/types'
import { cn } from '@/lib/cn'

type Store = { banners: Record<string, GachaItem[]>; fetchedAt: string | null; endpoint: string | null }
const EMPTY: Store = { banners: {}, fetchedAt: null, endpoint: null }

interface Pity { name: string; pity: number; time: string; item_type: string }
function analyse(items: GachaItem[]) {
  const asc = [...items].sort((a, b) => a.time.localeCompare(b.time) || a.id.localeCompare(b.id))
  let counter = 0
  const pities: Pity[] = []
  let four = 0
  for (const it of asc) {
    counter++
    if (it.rarity === '5' || it.rarity === '5★') { pities.push({ name: it.name, pity: counter, time: it.time, item_type: it.item_type }); counter = 0 }
    else if (it.rarity === '4' || it.rarity === '4★') four++
  }
  const avg = pities.length ? pities.reduce((s, p) => s + p.pity, 0) / pities.length : 0
  return { total: asc.length, five: pities.length, four, pities, current: counter, avg, max: pities.length ? Math.max(...pities.map((p) => p.pity)) : 0, min: pities.length ? Math.min(...pities.map((p) => p.pity)) : 0 }
}

export function GachaPage() {
  const { t, meta } = useApp()
  const [store, setStore] = usePersistentState<Store>(STORAGE_KEYS.gacha, EMPTY)
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [tab, setTab] = useState('2001')
  const [showHelp, setShowHelp] = useState(false)
  const types = meta?.gacha.types ?? [{ type: 2001, name: '独家频段', key: 'exclusive' }, { type: 3001, name: '音擎频段', key: 'wengine' }, { type: 5001, name: '邦布频段', key: 'bangboo' }, { type: 1001, name: '常驻频段', key: 'standard' }]
  const items = store.banners[tab] ?? []
  const a = useMemo(() => analyse(items), [items])
  const totalAll = Object.values(store.banners).reduce((s, x) => s + x.length, 0)

  useEffect(() => { if (!store.banners[tab] && Object.keys(store.banners).length) setTab(Object.keys(store.banners)[0]) }, [store.banners, tab])

  const fetchAll = async () => {
    setLoading(true); setError(null); setNotice(null)
    try {
      const res = await api.gacha(url.trim())
      const merged: Record<string, GachaItem[]> = { ...store.banners }
      let added = 0
      for (const b of res.banners) {
        const key = String(b.gacha_type)
        const prev = new Map((merged[key] ?? []).map((x) => [x.id, x]))
        for (const it of b.items) if (!prev.has(it.id)) { prev.set(it.id, it); added++ }
        merged[key] = [...prev.values()].sort((x, y) => y.time.localeCompare(x.time) || y.id.localeCompare(x.id))
      }
      setStore({ banners: merged, fetchedAt: new Date().toISOString(), endpoint: res.endpoint })
      setNotice(`已合并 ${added} 条新记录`)
      setUrl('')
    } catch (e) { setError((e as Error).message) } finally { setLoading(false) }
  }
  const exportJson = () => download(`zzzforge-gacha-${new Date().toISOString().slice(0, 10)}.json`, JSON.stringify(store, null, 2))

  return (
    <div className="space-y-5">
      <PageHead title={t('抽卡记录')} sub="实验性 · 记录保存在本机浏览器，合并去重后永久可查" right={<Chip color="#4CC9F0"><ShieldCheck size={12} />本地存储</Chip>} />

      <Card className="p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-end">
          <div className="flex-1">
            <div className="label flex items-center gap-1.5"><ClipboardPaste size={12} />{t('输入链接')}</div>
            <textarea value={url} onChange={(e) => setUrl(e.target.value)} rows={2} placeholder="粘贴包含 authkey 的抽卡记录链接…" className="input resize-none font-mono text-xs" />
          </div>
          <div className="flex gap-2">
            <Button variant="primary" loading={loading} disabled={!url.trim()} onClick={fetchAll}>{t('获取记录')}</Button>
            <Button variant="ghost" onClick={() => setShowHelp((s) => !s)}><Info size={14} />{t('如何获取')}</Button>
          </div>
        </div>
        {showHelp && (
          <div className="mt-3 animate-fade-in rounded-xl border border-white/[0.06] bg-ink-950/50 p-4 text-xs leading-relaxed text-ink-200">
            <p><b className="text-ink-50">PC：</b>游戏内打开「设置 → 其他 → 复制抽卡链接」（部分版本位于「反馈」页），粘贴到上方。</p>
            <p className="mt-1"><b className="text-ink-50">iOS / 安卓：</b>打开米游社 App → 绝区零 → 工具箱 → 抽卡记录 → 复制链接。</p>
            <p className="mt-1"><b className="text-ink-50">说明：</b>链接只用于向官方接口拉取记录，服务端不保存 authkey；记录合并去重后保存在本地浏览器，清理浏览器数据会丢失，建议定期导出备份。链接有效期较短，失效后请重新复制。</p>
          </div>
        )}
        {error && <div className="mt-3 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">{error}</div>}
        {notice && <div className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">{notice}</div>}
        {store.fetchedAt && <div className="mt-3 flex flex-wrap items-center gap-3 text-[11px] text-ink-400"><span>上次同步 {shortDate(store.fetchedAt)} · 共 {totalAll} 条</span><Button size="sm" variant="ghost" onClick={exportJson}><Download size={13} />{t('导出')}</Button><label className="btn btn-sm cursor-pointer"><Upload size={13} />{t('导入')}<input type="file" accept="application/json" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (!f) return; f.text().then((x) => { const s = JSON.parse(x); if (s && s.banners) setStore(s) }).catch(() => setError('导入文件格式不正确')); e.target.value = '' }} /></label><Button size="sm" variant="ghost" onClick={() => { if (confirm(t('确认清空全部抽卡记录？'))) setStore(EMPTY) }}><Trash2 size={13} />{t('清空')}</Button></div>}
      </Card>

      {totalAll === 0 ? (
        <Card><Empty icon={<Star size={28} />} title={t('暂无记录')} sub="粘贴抽卡链接后点击「获取记录」，记录会按频段分类并自动合并。" /></Card>
      ) : (
        <>
          <Tabs value={tab} onChange={setTab} items={types.filter((x) => store.banners[String(x.type)]?.length).map((x) => ({ value: String(x.type), label: x.name, count: store.banners[String(x.type)].length }))} />
          <div className="grid gap-4 md:grid-cols-4">
            <Stat label={t('总抽数')} value={fmt(a.total)} size="lg" />
            <Stat label={t('五星')} value={a.five} sub={t('四星') + ' ' + a.four} size="lg" color="#FFB524" />
            <Stat label="平均五星抽数" value={a.avg ? a.avg.toFixed(1) : '—'} sub={`最少 ${a.min || '—'} · 最多 ${a.max || '—'}`} size="lg" color="#5CC8FF" />
            <Stat label="当前已垫" value={a.current} sub="距保底 90" size="lg" color="#FF7A1A" />
          </div>
          <div className="grid gap-4 lg:grid-cols-5">
            <Card className="lg:col-span-3">
              <CardHeader title="五星保底分布" sub={`每个柱代表一次五星出货所用抽数 · 平均 ${a.avg.toFixed(1)}`} />
              <div className="p-4 pt-3">
                {a.pities.length === 0 ? <Empty title="尚无五星" /> : (
                  <div className="flex h-44 items-end gap-1">
                    {a.pities.slice(-40).map((p, i) => (
                      <div key={i} className="group relative flex-1 rounded-t-sm transition-all hover:opacity-100" style={{ height: `${(p.pity / 90) * 100}%`, background: p.pity < 10 ? '#5EE6A8' : p.pity < 74 ? '#5CC8FF' : '#FFB524', opacity: 0.85 }} title={`${p.name} · ${p.pity} 抽`}>
                        <div className="pointer-events-none absolute -top-14 left-1/2 z-10 hidden -translate-x-1/2 whitespace-nowrap rounded-md border border-white/10 bg-ink-800 px-2 py-1 text-[10px] text-ink-50 group-hover:block">{p.name}<br />{p.pity} 抽 · {shortDate(p.time)}</div>
                      </div>
                    ))}
                    <div className="absolute inset-x-4 bottom-[calc(176px*0.0)]" />
                  </div>
                )}
                <div className="mt-2 flex justify-between text-[10px] text-ink-400"><span>0</span><span>软保底 74</span><span>保底 90</span></div>
              </div>
            </Card>
            <Card className="lg:col-span-2">
              <CardHeader title={t('最近五星')} right={<TrendingDown size={14} className="text-ink-400" />} />
              <div className="divide-y divide-white/[0.06]">
                {[...a.pities].reverse().slice(0, 12).map((p, i) => (
                  <div key={i} className="flex items-center gap-3 px-4 py-2.5">
                    <span className={cn('grid h-7 w-7 place-items-center rounded-md text-[10px] font-bold', p.item_type === '代理人' ? 'bg-amber/15 text-amber' : 'bg-purple-500/15 text-purple-300')}>{p.item_type.slice(0, 1)}</span>
                    <div className="min-w-0 flex-1"><div className="truncate text-sm text-ink-50">{p.name}</div><div className="text-[10px] text-ink-400">{p.item_type} · {shortDate(p.time)}</div></div>
                    <span className="font-mono text-xs text-ink-100">{p.pity} 抽</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>
          <Card>
            <CardHeader title="最近记录" sub={`${t('总抽数')} ${a.total}`} />
            <div className="grid grid-cols-4 gap-1.5 p-4 pt-3 sm:grid-cols-6 md:grid-cols-8 lg:grid-cols-10">
              {items.slice(0, 60).map((it) => (
                <div key={it.id} className={cn('rounded-lg border px-1.5 py-2 text-center', it.rarity === '5' || it.rarity === '5★' ? 'border-amber/50 bg-amber/10' : it.rarity === '4' || it.rarity === '4★' ? 'border-purple-400/40 bg-purple-500/10' : 'border-white/[0.06] bg-ink-950/40')}>
                  <div className={cn('text-[11px] font-semibold leading-tight', it.rarity === '5' || it.rarity === '5★' ? 'text-amber' : it.rarity === '4' || it.rarity === '4★' ? 'text-purple-300' : 'text-ink-200')}>{it.name}</div>
                  <div className="mt-0.5 text-[9px] text-ink-400">{it.item_type}</div>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
