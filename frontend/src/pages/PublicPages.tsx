import { motion } from 'framer-motion'
import { ArrowRight, Camera, Clock3, HeartHandshake, Mic, ShieldCheck, Smile, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import LanguageSelect from '../components/LanguageSelect'
import { get, post, put } from '../lib/api'
import { Button, Card, ErrorBox, Field, Logo, inputClass } from '../components/ui'

export function LandingPage() {
  const features = [
    { icon: Smile, title: 'Aaj Ka Mood', body: 'See how everyone is feeling today, in a gentle row of familiar faces - not a noisy status feed.' },
    { icon: Mic, title: 'My Day', body: 'Share a voice note, a photo, a few words. Ordinary moments are enough.' },
    { icon: Sparkles, title: 'AI story reels', body: 'डोर turns approved moments into a quiet, vertical 15-30 second story reel.' },
    { icon: Clock3, title: 'Time Machine', body: 'A private family archive with monthly recaps, birthdays and little stories.' },
  ]
  return (
    <div className="min-h-screen overflow-hidden bg-ivory text-cocoa">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-6">
        <Logo />
        <div className="flex items-center gap-2">
          <Link to="/login"><Button variant="ghost">Sign in</Button></Link>
          <Link to="/register"><Button>Begin your thread</Button></Link>
        </div>
      </header>
      <section className="relative mx-auto max-w-6xl px-5 pb-16 pt-8 sm:pt-16">
        <div className="pointer-events-none absolute -right-24 top-0 h-80 w-80 rounded-full bg-peach/70 blur-3xl" />
        <div className="pointer-events-none absolute -left-20 top-52 h-64 w-64 rounded-full bg-[#DDE8D7] blur-3xl" />
        <div className="relative grid items-center gap-10 lg:grid-cols-[1.05fr_0.95fr]">
          <motion.div initial={false} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            <div className="inline-flex items-center gap-2 rounded-full border border-terracotta/20 bg-white/60 px-4 py-2 text-xs font-semibold text-clay">
              <HeartHandshake className="h-3.5 w-3.5" /> A private place for your family
            </div>
            <h1 className="mt-5 font-display text-5xl font-bold leading-[1.02] tracking-tight sm:text-7xl">
              Connected by the <span className="text-terracotta">little things.</span>
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-mocha sm:text-lg">
              डोर is the invisible thread that keeps families close. Share an ordinary moment, see how someone is feeling, and keep the little memories before they slip away.
            </p>
            <div className="mt-4 font-display text-xl italic text-clay">Har doori se pare, ek dor.</div>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link to="/register"><Button className="px-7 py-3.5 text-base">Create your family circle <ArrowRight className="h-4 w-4" /></Button></Link>
              <Link to="/login"><Button variant="secondary" className="px-6 py-3.5">I already have a डोर</Button></Link>
            </div>
            <div className="mt-6 flex flex-wrap gap-4 text-xs text-mocha/75">
              <span className="inline-flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5" /> Private circles only</span>
              <span className="inline-flex items-center gap-1.5"><Camera className="h-3.5 w-3.5" /> Your memories stay yours</span>
              <span className="inline-flex items-center gap-1.5"><Sparkles className="h-3.5 w-3.5" /> Powered by Sarvam AI</span>
            </div>
          </motion.div>
          <motion.div initial={false} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.6 }} className="relative">
            <div className="rounded-[2.5rem] border border-[#E7D3BF] bg-[#FFF9F1] p-4 shadow-warm sm:p-6">
              <div className="rounded-[2rem] bg-gradient-to-br from-[#F8E7D8] to-[#EEC7AE] p-5">
                <div className="flex items-center justify-between">
                  <div><div className="text-[10px] font-bold uppercase tracking-[0.2em] text-clay">Aaj ka mood</div><div className="font-display text-2xl font-bold">Sunday, at home</div></div>
                  <div className="rounded-full bg-white/60 px-3 py-1 text-[11px] font-semibold">12 Dec</div>
                </div>
                <div className="mt-5 flex justify-between gap-2">
                  {[['Maa', '😊', 'Happy'], ['Papa', '😌', 'Relaxed'], ['Priyansha', '🥱', 'Tired'], ['Bhai', '🤩', 'Excited']].map(([name, emoji, mood]) => (
                    <div key={name} className="flex flex-1 flex-col items-center gap-1.5 rounded-2xl bg-white/45 px-1 py-3">
                      <div className="grid h-12 w-12 place-items-center rounded-full bg-ivory text-2xl shadow-soft">{emoji}</div>
                      <div className="text-[11px] font-bold">{name}</div>
                      <div className="text-[10px] text-mocha">{mood}</div>
                    </div>
                  ))}
                </div>
                <div className="mt-5 rounded-2xl bg-ivory/90 p-4 shadow-soft">
                  <div className="text-[10px] font-bold uppercase tracking-[0.18em] text-terracotta">Today's little moment</div>
                  <p className="mt-1 font-display text-xl font-bold leading-snug">"Chai in the morning, then some time with the plants."</p>
                  <div className="mt-3 flex items-center gap-2 text-[11px] text-mocha"><span className="h-1.5 w-1.5 rounded-full bg-sage" /> Shared with your family circle</div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-5 py-10">
        <div className="mb-7 max-w-xl"><div className="text-[11px] font-bold uppercase tracking-[0.22em] text-terracotta">Not another feed</div><h2 className="mt-2 font-display text-3xl font-bold sm:text-4xl">A quieter way to stay close.</h2></div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {features.map((feature) => (
            <Card key={feature.title} className="h-full">
              <div className="mb-4 grid h-11 w-11 place-items-center rounded-2xl bg-peach/70 text-clay"><feature.icon className="h-5 w-5" /></div>
              <h3 className="font-display text-2xl font-bold">{feature.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-mocha">{feature.body}</p>
            </Card>
          ))}
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-5 py-12">
        <div className="rounded-[2.5rem] bg-gradient-to-br from-[#3D2A1E] to-[#6B3F2A] px-6 py-10 text-ivory sm:px-12 sm:py-14">
          <div className="max-w-2xl">
            <div className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#E9B36C]">Built for real families</div>
            <h2 className="mt-3 font-display text-3xl font-bold leading-tight sm:text-5xl">You don't need a big conversation to feel close.</h2>
            <p className="mt-4 text-sm leading-relaxed text-ivory/75 sm:text-base">A daughter in another city shares her mood. Her mother sends a little heart. In the evening, a voice note and two photographs become a quiet memory film. Everyone is still part of the day.</p>
            <Link to="/register" className="mt-7 inline-flex"><Button className="bg-ivory px-7 py-3.5 text-base text-cocoa hover:bg-peach">Start your family's डोर <ArrowRight className="h-4 w-4" /></Button></Link>
          </div>
        </div>
      </section>
      <footer className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-8 text-xs text-mocha/70">
        <Logo compact /><span>डोर - Connected by the little things.</span><span>Made with care for Indian families.</span>
      </footer>
    </div>
  )
}

function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  const { t } = useLanguage()
  return (
    <div className="min-h-screen bg-ivory px-4 py-8 text-cocoa">
      <div className="mx-auto max-w-md">
        <div className="flex items-center justify-between"><Link to="/" className="inline-block"><Logo /></Link><LanguageSelect compact /></div>
        <Card className="mt-8 p-6 sm:p-8">
          <h1 className="font-display text-3xl font-bold">{t(title)}</h1>
          <p className="mt-2 text-sm leading-relaxed text-mocha">{t(subtitle)}</p>
          <div className="mt-6">{children}</div>
        </Card>
      </div>
    </div>
  )
}

export function LoginPage() {
  const { login } = useAuth()
  const { language, setLanguage } = useLanguage()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true); setError('')
    try {
      await login(email, password)
      if (localStorage.getItem('dor_language_chosen')) await setLanguage(language)
      navigate(params.get('next') || '/app')
    } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <AuthShell title="Welcome back" subtitle="Your family thread is right where you left it.">
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={error} />
        <Field label="Email"><input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" /></Field>
        <Field label="Password"><input className={inputClass} type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" /></Field>
        <Button className="w-full py-3" disabled={busy}>{busy ? 'Signing in...' : 'Sign in'}</Button>
      </form>
      <div className="mt-5 flex items-center justify-between text-xs text-mocha"><Link to="/forgot-password" className="font-semibold text-terracotta">Forgot password?</Link><Link to={`/register${params.get('next') ? `?next=${encodeURIComponent(params.get('next') || '')}` : ''}`} className="font-semibold text-terracotta">Create an account</Link></div>
    </AuthShell>
  )
}

export function RegisterPage() {
  const { register } = useAuth()
  const { language } = useLanguage()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [form, setForm] = useState({ display_name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError('')
    try { await register(form.email, form.password, form.display_name, language); navigate(params.get('next') || '/onboarding') } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <AuthShell title="Begin your thread" subtitle="Create your private space, then invite the people who make home feel like home.">
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={error} />
        <Field label="Your name"><input className={inputClass} value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} required maxLength={80} /></Field>
        <Field label="Email"><input className={inputClass} type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required autoComplete="email" /></Field>
        <Field label="Password" hint="At least 8 characters."><input className={inputClass} type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={8} autoComplete="new-password" /></Field>
        <Button className="w-full py-3" disabled={busy}>{busy ? 'Creating...' : 'Create my account'}</Button>
      </form>
      <p className="mt-5 text-center text-xs text-mocha">Already here? <Link to={`/login${params.get('next') ? `?next=${encodeURIComponent(params.get('next') || '')}` : ''}`} className="font-semibold text-terracotta">Sign in</Link></p>
    </AuthShell>
  )
}

export function ForgotPage() {
  const [email, setEmail] = useState(''); const [result, setResult] = useState<any>(null); const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  const submit = async (event: React.FormEvent) => { event.preventDefault(); setBusy(true); setError(''); try { setResult(await post('/api/auth/forgot-password', { email })) } catch (err: any) { setError(err.message) } finally { setBusy(false) } }
  return (
    <AuthShell title="Reset your password" subtitle="We'll prepare a secure link so you can get back to your family.">
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={error} />
        <Field label="Email"><input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
        <Button className="w-full py-3" disabled={busy}>{busy ? 'Preparing...' : 'Send reset link'}</Button>
      </form>
      {result && <div className="mt-4 rounded-2xl bg-cream p-4 text-sm text-cocoa"><p>{result.message}</p>{result.reset_token && <Link to={`/reset-password?token=${result.reset_token}`} className="mt-2 block font-semibold text-terracotta">Open reset link</Link>}</div>}
      <p className="mt-5 text-center text-xs text-mocha"><Link to="/login" className="font-semibold text-terracotta">Back to sign in</Link></p>
    </AuthShell>
  )
}

export function ResetPage() {
  const [params] = useSearchParams(); const navigate = useNavigate(); const [password, setPassword] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false); const [done, setDone] = useState(false)
  const submit = async (event: React.FormEvent) => { event.preventDefault(); setBusy(true); setError(''); try { await post('/api/auth/reset-password', { token: params.get('token') || '', new_password: password }); setDone(true) } catch (err: any) { setError(err.message) } finally { setBusy(false) } }
  return (
    <AuthShell title="Choose a new password" subtitle="A fresh start for your डोर account.">
      {done ? <div className="space-y-4"><p className="text-sm text-mocha">Your password has been updated.</p><Button className="w-full py-3" onClick={() => navigate('/login')}>Sign in</Button></div> : <form onSubmit={submit} className="space-y-4"><ErrorBox message={error} /><Field label="New password"><input className={inputClass} type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} required /></Field><Button className="w-full py-3" disabled={busy}>{busy ? 'Updating...' : 'Update password'}</Button></form>}
    </AuthShell>
  )
}

function inviteToken(value: string) {
  const match = value.trim().match(/\/join\/([^/?#\s]+)/)
  return match ? decodeURIComponent(match[1]) : value.trim()
}

export function OnboardingPage() {
  const { refreshFamilies, selectFamily, refreshUser } = useAuth(); const navigate = useNavigate()
  const [name, setName] = useState(''); const [description, setDescription] = useState(''); const [code, setCode] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  const create = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError('')
    try { const family = await post('/api/families', { name, description }); await refreshFamilies(); selectFamily(family.id); await put('/api/users/me', { onboarded: true }); await refreshUser(); navigate('/app') } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <div className="min-h-screen bg-ivory px-4 py-8 text-cocoa"><div className="mx-auto max-w-3xl"><Logo /><div className="mt-8 grid gap-5 md:grid-cols-2">
      <Card><div className="text-[11px] font-bold uppercase tracking-[0.2em] text-terracotta">A new circle</div><h1 className="mt-2 font-display text-3xl font-bold">Create your family circle</h1><p className="mt-2 text-sm leading-relaxed text-mocha">Give it a name only your people would understand. You can invite everyone next.</p><form onSubmit={create} className="mt-5 space-y-4"><ErrorBox message={error} /><Field label="Family name"><input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} placeholder="Our little world" required /></Field><Field label="A small note (optional)"><input className={inputClass} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="The people who make home, home." /></Field><Button className="w-full py-3" disabled={busy}>{busy ? 'Creating...' : 'Create circle'}</Button></form></Card>
      <Card><div className="text-[11px] font-bold uppercase tracking-[0.2em] text-terracotta">Already invited</div><h2 className="mt-2 font-display text-3xl font-bold">Join Family</h2><p className="mt-2 text-sm leading-relaxed text-mocha">Paste the invitation code you received. You will be able to accept it explicitly.</p><div className="mt-5 space-y-4"><Field label="Invitation link or code" hint="Paste the full link or type the 8-character join code."><input className={inputClass} value={code} onChange={(e) => setCode(e.target.value)} placeholder="ABCD-2345 or https://.../join/..." /></Field><Button variant="secondary" className="w-full py-3" disabled={!code.trim()} onClick={() => navigate(`/join/${encodeURIComponent(inviteToken(code))}`)}>Review invitation</Button></div></Card>
    </div></div></div>
  )
}

export function JoinPage() {
  const { code } = useParams()
  const { user, loading, refreshFamilies, selectFamily, refreshUser } = useAuth()
  const navigate = useNavigate()
  const [preview, setPreview] = useState<any>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const invitePath = `/join/${encodeURIComponent(code || '')}`
  const loginLink = `/login?next=${encodeURIComponent(invitePath)}`
  const registerLink = `/register?next=${encodeURIComponent(invitePath)}`
  useEffect(() => { if (!code) return; get(`/api/invitations/${encodeURIComponent(code)}`).then(setPreview).catch((err) => setError(err.message)) }, [code])
  const accept = async () => {
    setBusy(true); setError('')
    try {
      const family = await post(`/api/invitations/${encodeURIComponent(code || '')}/accept`)
      await refreshFamilies(); selectFamily(family.id); await refreshUser(); navigate('/app')
    } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }
  const openFamily = async () => {
    if (preview?.family_id) selectFamily(preview.family_id)
    await refreshFamilies()
    navigate('/app')
  }
  const statusText = preview?.status === 'expired'
    ? 'This invitation has expired. Ask for a fresh link or code.'
    : preview?.status === 'revoked'
      ? 'This invitation was revoked.'
      : preview?.status === 'accepted'
        ? 'This invitation has already been used.'
        : ''
  if (loading) return <div className="min-h-screen bg-ivory"><div className="mx-auto max-w-md px-4 py-20 text-center text-mocha">Opening your invitation...</div></div>
  return (
    <div className="min-h-screen bg-ivory px-4 py-10 text-cocoa"><div className="mx-auto max-w-md"><Link to="/"><Logo /></Link><Card className="mt-8">
      <div className="text-[11px] font-bold uppercase tracking-[0.2em] text-terracotta">Family invitation</div>
      <h1 className="mt-2 font-display text-3xl font-bold">An invitation to {preview?.family_name || 'a family circle'}</h1>
      {preview?.inviter_name && <p className="mt-2 text-sm text-mocha">Invited by <strong>{preview.inviter_name}</strong></p>}
      {preview?.description && <p className="mt-2 text-sm text-mocha">{preview.description}</p>}
      <div className="mt-5 space-y-3">
        <ErrorBox message={error} />
        {preview && <div className="rounded-2xl bg-cream px-4 py-3 text-sm">Status: <strong>{preview.already_member ? 'already a member' : preview.status}</strong></div>}
        {statusText && !preview?.already_member && <div className="rounded-2xl bg-[#FBEAE5] px-4 py-3 text-sm text-[#8A3D2B]">{statusText}</div>}
        {preview?.already_member ? <Button className="w-full py-3" onClick={openFamily}>Open family</Button> : !user ? <><Link to={loginLink}><Button className="w-full py-3">Sign in to join</Button></Link><Link to={registerLink}><Button variant="secondary" className="mt-2 w-full py-3">Create an account</Button></Link></> : <Button className="w-full py-3" onClick={accept} disabled={busy || preview?.status !== 'valid'}>{busy ? 'Joining...' : 'Join Family'}</Button>}
        <Link to="/onboarding" className="block text-center text-xs font-semibold text-terracotta">Back to onboarding</Link>
      </div>
    </Card></div></div>
  )
}
