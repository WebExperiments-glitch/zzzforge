import { useState } from 'react'
import { Database, Globe, Monitor, Moon, Trash2, Upload, Download, Server, Info } from 'lucide-react'
import { Button, Card, CardHeader, Segmented, Toggle, Field } from '@/components/ui'
import { PageHead } from '@/pages/CalcPage'
import { useApp } from '@/lib/appContext'
import { api, clearCache } from '@/lib/api'
import { STORAGE_KEYS, download, readJSON, removeKey } from '@/lib/store'
import { fmt } from '@/lib/format'

export function SettingsPage() {
  const { settings, updateSettings, t, L, meta, online, reload } = useApp()
  const [status, setStatus] = useState<string | null>(null)
  const [url, setUrl] = useState(settings.apiBase)
  const [autoCalc, setAutoCalc] = useState(settings.autoCalc)

  const test = async () => {
    setStatus(t('连接中'))
    updateSettings({ apiBase: url })
    try {
      const h = await api.health()
      setStatus(`${t('在线')} · v${h.version} · ${t('数据版本')} ${h.data_version}`)
    } catch (e) { setStatus(`${t('离线')} · ${(e as Error).message}`) }
    reload()
  }
  const exportAll = () => download('zzzforge-backup.json', JSON.stringify({ settings, build: readJSON(STORAGE_KEYS.build, null), inventory: readJSON(STORAGE_KEYS.inventory, []), gacha: readJSON(STORAGE_KEYS.gacha, null), team: readJSON(STORAGE_KEYS.team, null), optimizer: readJSON(STORAGE_KEYS.optimizer, null) }, null, 2))
  const importAll = (text: string) => { try { const o = JSON.parse(text); for (const k of ['build', 'inventory', 'gacha', 'team', 'optimizer'] as const) if (o[k] !== undefined && o[k] !== null) localStorage.setItem(STORAGE_KEYS[k], JSON.stringify(o[k])); location.reload() } catch { alert('导入失败：文件格式不正确') } }
  const counts = meta?.counts ?? {}
  return (
    <div className="space-y-5">
      <PageHead title={t('设置')} sub={L('偏好、外观与数据管理', 'Preferences, appearance and data')} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title={t('外观')} />
          <div className="space-y-5 p-5 pt-3">
            <Field label={t('语言')}>
              <Segmented value={settings.lang} onChange={(v) => updateSettings({ lang: v })} options={[{ value: 'zh', label: '简体中文' }, { value: 'en', label: 'English' }]} />
            </Field>
            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-ink-950/40 px-4 py-3">
              <div className="flex items-center gap-3"><Moon size={16} className="text-amber" /><div><div className="text-sm text-ink-50">{t('纯黑模式')}</div><div className="text-[11px] text-ink-400">OLED 屏幕下使用纯黑背景，更省电</div></div></div>
              <Toggle checked={settings.oled} onChange={(v) => updateSettings({ oled: v })} />
            </div>
            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-ink-950/40 px-4 py-3">
              <div className="flex items-center gap-3"><Monitor size={16} className="text-amber" /><div><div className="text-sm text-ink-50">{t('自动计算')}</div><div className="text-[11px] text-ink-400">修改配装后立即重新计算伤害</div></div></div>
              <Toggle checked={autoCalc} onChange={(v) => { setAutoCalc(v); updateSettings({ autoCalc: v }) }} />
            </div>
          </div>
        </Card>
        <Card>
          <CardHeader title={t('服务地址')} sub="网页版留空即可；手机 / 原生壳访问电脑上的服务时填写 http://电脑IP:8000" />
          <div className="space-y-4 p-5 pt-3">
            <div className="flex gap-2">
              <div className="relative flex-1"><Server size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-400" /><input className="input pl-9 font-mono" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://192.168.1.10:8000" /></div>
              <Button onClick={test}>{t('测试连接')}</Button>
            </div>
            {status && <div className="rounded-lg border border-white/[0.06] bg-ink-950/50 px-3 py-2 text-xs text-ink-200">{status}</div>}
            <div className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3 text-[11px] leading-relaxed text-ink-300">
              <div className="mb-1 flex items-center gap-1.5 font-semibold text-ink-100"><Globe size={12} />{t('如何连接')}</div>
              PC 端运行 <code className="kbd">start.bat</code> 后，服务默认监听 <code className="kbd">http://127.0.0.1:8000</code>。手机与电脑连接同一 Wi‑Fi，运行 <code className="kbd">start.ps1 --host 0.0.0.0</code>，再在此处填写电脑局域网 IP。安装为 PWA 后可像原生 App 一样全屏使用。
            </div>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title={t('数据')} sub={L(`数据版本 ${meta?.data_version ?? '—'} · 引擎 ${meta?.version ?? '—'}`, `data ${meta?.data_version ?? '—'} · engine ${meta?.version ?? '—'}`)} />
        <div className="grid gap-3 p-5 pt-3 sm:grid-cols-3">
          {Object.entries(counts).map(([k, v]) => <div key={k} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><div className="text-[11px] uppercase tracking-wider text-ink-400">{({ character: '代理人', weapon: '音擎', equipment: '驱动盘', bangboo: '邦布', monster: '敌人' } as Record<string, string>)[k] ?? k}</div><div className="display-num text-xl font-bold text-ink-50">{fmt(v)}</div></div>)}
        </div>
        <div className="flex flex-wrap gap-2 border-t border-white/[0.06] p-5 pt-4">
          <Button size="sm" onClick={exportAll}><Download size={13} />{t('导出')}全部本地数据</Button>
          <label className="btn btn-sm cursor-pointer"><Upload size={13} />{t('导入')}备份<input type="file" accept="application/json" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) f.text().then(importAll); e.target.value = '' }} /></label>
          <Button size="sm" variant="ghost" onClick={() => { if (confirm(t('确认清空本地数据？'))) { Object.values(STORAGE_KEYS).forEach(removeKey); clearCache(); location.reload() } }}><Trash2 size={13} />{t('清空')}</Button>
        </div>
      </Card>

      <Card>
        <CardHeader title={t('关于')} />
        <div className="space-y-3 p-5 pt-3 text-xs leading-relaxed text-ink-200">
          <p className="flex items-start gap-2"><Info size={14} className="mt-0.5 shrink-0 text-amber" /><span><b className="text-ink-50">ZZZ FORGE</b> 是基于开源引擎 zzzforge 的绝区零配装工具：伤害计算采用八乘区模型，支持主副词条、套装条件与层数、面板阈值不动点；驱动盘优化在服务端枚举套装分配并剪枝。</span></p>
          <p className="flex items-start gap-2"><Database size={14} className="mt-0.5 shrink-0 text-amber" /><span>角色、音擎、驱动盘、邦布与怪物数据来自 nanoka 数据集（{meta?.data_version ?? '—'}），图片经服务端代理缓存。所有计算与记录均保存在本机，不上传任何账号信息。</span></p>
          <p className="flex items-start gap-2"><Monitor size={14} className="mt-0.5 shrink-0 text-amber" /><span>跨端：网页 / PWA（Android · iOS · PC）开箱即用；Capacitor 配置位于 <code className="kbd">native/</code>，可打包为原生 App。</span></p>
        </div>
      </Card>
    </div>
  )
}
