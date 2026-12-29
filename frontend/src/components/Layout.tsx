import { Bell, BookOpen, Bookmark, Clock3, Home, PlusCircle, Settings, Smile, Users, type LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { get } from '../lib/api'
import { Avatar, Logo, cx } from './ui'
import LanguageSelect from './LanguageSelect'
import { useLanguage } from '../context/LanguageContext'

type NavItem = { to: string; label: string; icon: LucideIcon; center?: boolean }

const nav: NavItem[] = [
  { to: '/app', label: 'Home', icon: Home },
  { to: '/mood', label: 'Mood', icon: Smile },
  { to: '/share', label: 'My Day', icon: PlusCircle, center: true },
  { to: '/feed', label: 'Stories', icon: BookOpen },
  { to: '/my-stories', label: 'My Stories', icon: Bookmark },
]

const moreNav: NavItem[] = [
  { to: '/family', label: 'Family', icon: Users },
  { to: '/memories', label: 'Time Machine', icon: Clock3 },
  { to: '/questions', label: 'One question', icon: Users },
  { to: '/birthdays', label: 'Birthdays', icon: Bell },
]

// Five simple destinations on a phone: Home, Mood, My Day, Stories, Family.
const bottomNav: NavItem[] = [...nav, { to: '/family', label: 'Family', icon: Users }]

export default function Layout() {
  const { user, family, families, familyId, selectFamily } = useAuth()
  const { t } = useLanguage()
  const [unread, setUnread] = useState(0)
  const navigate = useNavigate()

  useEffect(() => {
    let alive = true
    const load = async () => {
      try {
        const result = await get('/api/notifications?unread_only=true&limit=1')
        if (alive) setUnread(result.unread_count || 0)
      } catch {
        // A quiet badge is fine when notifications cannot be loaded.
      }
    }
    load()
    const timer = window.setInterval(load, 60000)
    window.addEventListener('dor-notifications-changed', load)
    return () => {
      alive = false
      window.clearInterval(timer)
      window.removeEventListener('dor-notifications-changed', load)
    }
  }, [familyId])

  return (
    <div className="min-h-screen bg-ivory text-cocoa">
      <div className="mx-auto flex max-w-[1480px]">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col overflow-y-auto overscroll-contain border-r border-[#EAD9C8] bg-[#FFF9F1]/80 px-5 py-6 pb-8 backdrop-blur lg:flex">
          <button onClick={() => navigate('/app')} className="text-left">
            <Logo />
          </button>
          <div className="mt-8 space-y-1">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cx(
                    'flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition',
                    isActive ? 'bg-terracotta text-ivory shadow-soft' : 'text-mocha hover:bg-cream hover:text-cocoa',
                  )
                }
              >
                <item.icon className="h-[18px] w-[18px]" /> {t(item.label)}
              </NavLink>
            ))}
            <div className="px-4 pb-1 pt-5 text-[10px] font-bold uppercase tracking-[0.2em] text-mocha/45">More</div>
            {moreNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cx(
                    'flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition',
                    isActive ? 'bg-peach text-cocoa' : 'text-mocha hover:bg-cream hover:text-cocoa',
                  )
                }
              >
                <item.icon className="h-[18px] w-[18px]" /> {t(item.label)}
              </NavLink>
            ))}
          </div>
          <div className="mt-auto rounded-3xl bg-peach/50 p-4">
            <p className="font-display text-lg font-bold">Har doori se pare, ek dor.</p>
            <p className="mt-1 text-xs leading-relaxed text-mocha">A private thread of little moments, shared only with your family circles.</p>
          </div>
          <div className="mt-4 flex items-center gap-3 rounded-2xl px-2 py-2">
            <Avatar name={user?.display_name} url={user?.avatar_url} size="sm" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold">{user?.display_name}</div>
              <div className="truncate text-xs text-mocha/70">{family?.name || 'Your family'}</div>
            </div>
            <button onClick={() => navigate('/settings')} className="rounded-full p-2 text-mocha hover:bg-cream" aria-label="Settings">
              <Settings className="h-4 w-4" />
            </button>
          </div>
        </aside>

        <div className="min-w-0 flex-1 pb-24 lg:pb-0">
          <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-[#EAD9C8]/70 bg-ivory/85 px-4 py-3 backdrop-blur lg:px-8">
            <button onClick={() => navigate('/app')} className="lg:hidden">
              <Logo compact />
            </button>
            <div className="hidden items-center gap-2 text-sm text-mocha lg:flex">
              <span className="font-semibold text-cocoa">{family?.name || 'डोर'}</span>
              <span className="text-mocha/40">/</span>
              <span>Connected by the little things</span>
            </div>
            {families.length > 1 && (
              <select
                value={familyId || ''}
                onChange={(event) => selectFamily(event.target.value)}
                className="max-w-[46vw] rounded-full border border-[#E2CEBC] bg-ivory px-3 py-2 text-xs font-semibold text-cocoa outline-none lg:hidden"
              >
                {families.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            )}
            <div className="ml-auto flex items-center gap-1">
              <LanguageSelect compact />
              <button onClick={() => navigate('/notifications')} className="relative rounded-full p-2.5 text-mocha hover:bg-cream" aria-label="Notifications">
                <Bell className="h-5 w-5" />
                {unread > 0 && <span className="absolute right-1.5 top-1.5 grid h-4 min-w-4 place-items-center rounded-full bg-terracotta px-1 text-[9px] font-bold text-white">{unread > 9 ? '9+' : unread}</span>}
              </button>
              <button onClick={() => navigate('/settings')} className="rounded-full p-1.5 hover:bg-cream" aria-label="Profile and settings">
                <Avatar name={user?.display_name} url={user?.avatar_url} size="sm" />
              </button>
            </div>
          </header>
          <main className="px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
            <Outlet />
          </main>
        </div>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-[#EAD9C8] bg-ivory/95 px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-2 backdrop-blur lg:hidden">
        <div className="mx-auto flex max-w-md items-end justify-between">
          {bottomNav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                cx('flex flex-1 flex-col items-center gap-1 rounded-2xl py-1.5 text-[10px] font-semibold', isActive ? 'text-terracotta' : 'text-mocha/65')
              }
            >
              <span className={cx('grid h-9 w-9 place-items-center rounded-full', item.center && '-mt-5 h-12 w-12 bg-terracotta text-ivory shadow-warm')}>
                <item.icon className={cx(item.center ? 'h-6 w-6' : 'h-[19px] w-[19px]')} />
              </span>
              {item.label === 'Time Machine' ? 'Memories' : item.label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  )
}
