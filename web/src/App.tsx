import { Suspense, lazy } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppProvider } from '@/lib/appContext'
import { AppShell } from '@/components/layout/AppShell'
import { Empty, Spinner } from '@/components/ui'
import { CalcPage } from '@/pages/CalcPage'
import { OptimizePage } from '@/pages/OptimizePage'
import { CodexPage, CharacterDetailPage, WeaponDetailPage, DiscDetailPage, BangbooDetailPage, EnemyDetailPage } from '@/pages/CodexPage'
import { HomePage } from '@/pages/HomePage'
import { TeamPage } from '@/pages/TeamPage'
import { GachaPage } from '@/pages/GachaPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { ProfilePage } from '@/pages/ProfilePage'
import { ACCOUNT_CHECKUP } from '@/lib/features'

// Loaded only when the account-checkup feature is compiled in. A plain static
// import would keep the whole page in the public bundle even with the route
// behind a constant.
const OfficialPage = ACCOUNT_CHECKUP
  ? lazy(() => import('@/pages/OfficialPage').then((m) => ({ default: m.OfficialPage })))
  : null

function Fallback() {
  return <div className="grid min-h-[50vh] place-items-center text-ink-300"><Spinner /></div>
}

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/calc" element={<CalcPage />} />
            <Route path="/optimize" element={<OptimizePage />} />
            <Route path="/codex" element={<CodexPage />} />
            <Route path="/codex/agent/:id" element={<CharacterDetailPage />} />
            <Route path="/codex/wengine/:id" element={<WeaponDetailPage />} />
            <Route path="/codex/disc/:key" element={<DiscDetailPage />} />
            <Route path="/codex/bangboo/:id" element={<BangbooDetailPage />} />
            <Route path="/codex/enemy/:id" element={<EnemyDetailPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            {OfficialPage && (
              <Route path="/official" element={<Suspense fallback={<Fallback />}><OfficialPage /></Suspense>} />
            )}
            <Route path="/team" element={<TeamPage />} />
            <Route path="/gacha" element={<GachaPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Suspense fallback={<Fallback />}><Empty title="页面不存在" sub="返回首页继续。" /></Suspense>} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AppProvider>
  )
}
