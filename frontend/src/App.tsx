import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { useAuth } from './context/AuthContext'
import { FamilyPage, MemberProfilePage, SettingsPage } from './pages/AccountPages'
import { DashboardPage, MoodHistoryPage, MoodPage, NotificationsPage } from './pages/DashboardPages'
import { BirthdaysPage, FeedPage, MonthlyPage, MyStoriesPage, QuestionsPage, TimeMachinePage } from './pages/FamilyPages'
import { ForgotPage, JoinPage, LandingPage, LoginPage, OnboardingPage, RegisterPage, ResetPage } from './pages/PublicPages'
import { SharePage, StudioPage } from './pages/SharePages'

function safeNext(value: string | null) {
  if (!value || !value.startsWith('/') || value.startsWith('//')) return '/app'
  return value
}

function Protected() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <div className="min-h-screen bg-ivory"><Spinner label="Opening डोर..." /></div>
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />
  return <Outlet />
}

function PublicOnly({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <div className="min-h-screen bg-ivory"><Spinner label="Opening डोर..." /></div>
  if (user) return <Navigate to={safeNext(new URLSearchParams(location.search).get('next'))} replace />
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<PublicOnly><LoginPage /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><RegisterPage /></PublicOnly>} />
      <Route path="/forgot-password" element={<PublicOnly><ForgotPage /></PublicOnly>} />
      <Route path="/reset-password" element={<PublicOnly><ResetPage /></PublicOnly>} />
      <Route path="/join/:code" element={<JoinPage />} />
      <Route element={<Protected />}>
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route element={<Layout />}>
          <Route path="/app" element={<DashboardPage />} />
          <Route path="/mood" element={<MoodPage />} />
          <Route path="/mood/respond" element={<MoodPage />} />
          <Route path="/mood/history" element={<MoodHistoryPage />} />
          <Route path="/share" element={<SharePage />} />
          <Route path="/feed" element={<FeedPage />} />
          <Route path="/my-stories" element={<MyStoriesPage />} />
          <Route path="/studio/:updateId" element={<StudioPage />} />
          <Route path="/questions" element={<QuestionsPage />} />
          <Route path="/memories" element={<TimeMachinePage />} />
          <Route path="/memories/monthly" element={<MonthlyPage />} />
          <Route path="/birthdays" element={<BirthdaysPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/family" element={<FamilyPage />} />
          <Route path="/family/:familyId" element={<FamilyPage />} />
          <Route path="/members/:memberId" element={<MemberProfilePage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
