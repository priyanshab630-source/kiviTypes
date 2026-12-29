import { Clock3, Gift, Send, Sparkles, Users } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { CATEGORIES, formatDate, get, post, put, timeAgo } from '../lib/api'
import UpdateCard from '../components/UpdateCard'
import { Avatar, Button, Card, Empty, ErrorBox, Field, PageTitle, Spinner, cx, inputClass } from '../components/ui'

export function FeedPage() {
  const { familyId } = useAuth(); const [items, setItems] = useState<any[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState('')
  const load = useCallback(async () => { if (!familyId) { setLoading(false); return } try { setItems((await get(`/api/updates?family_id=${familyId}&limit=50`)).items || []) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [familyId])
  useEffect(() => { load() }, [load])
  if (!familyId) return <Empty title="No family circle yet" body="Join or create a circle to see your family stories." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  return <div className="mx-auto max-w-3xl"><PageTitle eyebrow="Family stories" title="The little things, kept together." subtitle="Daily moments, voice memories and approved films from your family circle, newest first." action={<Link to="/share"><Button>Share my day</Button></Link>} /><ErrorBox message={error} />{loading ? <Spinner /> : items.length === 0 ? <Empty title="No stories yet" body="The first little moment is waiting. Share something ordinary from today." action={<Link to="/share"><Button>Share my day</Button></Link>} /> : <div className="space-y-5">{items.map((item) => <UpdateCard key={item.id} update={item} />)}</div>}</div>
}

export function QuestionsPage() {
  const { familyId } = useAuth(); const [question, setQuestion] = useState<any>(null); const [answer, setAnswer] = useState(''); const [loading, setLoading] = useState(true); const [busy, setBusy] = useState(false); const [error, setError] = useState('')
  const load = useCallback(async () => { if (!familyId) { setLoading(false); return } try { setQuestion(await get(`/api/questions?family_id=${familyId}`)) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [familyId])
  useEffect(() => { load() }, [load])
  const submit = async (event: React.FormEvent) => { event.preventDefault(); if (!question || !answer.trim()) return; setBusy(true); setError(''); try { setQuestion(await post(`/api/questions/${question.id}/answer`, { text: answer.trim() })); setAnswer('') } catch (err: any) { setError(err.message) } finally { setBusy(false) } }
  if (!familyId) return <Empty title="No family circle yet" body="A weekly question belongs to one family circle." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  return <div className="mx-auto max-w-3xl"><PageTitle eyebrow="One question for everyone" title="A small conversation, once a week." subtitle="Everyone answers in their own words and their own language. There is no right answer." /><ErrorBox message={error} />{loading ? <Spinner /> : !question ? <Empty title="The question is on its way" body="Refresh in a moment." /> : <><Card className="bg-gradient-to-br from-[#F8E8D8] to-[#F0CFB8] p-6"><div className="text-[10px] font-bold uppercase tracking-[0.2em] text-clay">Week of {formatDate(question.week_start)}</div><h2 className="mt-3 font-display text-3xl font-bold leading-tight sm:text-4xl">{question.question}</h2></Card><form onSubmit={submit} className="mt-4 space-y-3"><textarea className={cx(inputClass, 'min-h-[110px] resize-y')} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Write your answer in the language that feels like home..." maxLength={4000} /><Button type="submit" disabled={busy || !answer.trim()}><Send className="h-4 w-4" /> {busy ? 'Sending...' : 'Add my answer'}</Button></form><div className="mt-7 space-y-4"><div className="text-[11px] font-bold uppercase tracking-[0.2em] text-terracotta">Everyone's answers</div>{(question.answers || []).length === 0 ? <Empty title="No answers yet" body="Be the first to start this week's conversation." /> : question.answers.map((item: any) => <Card key={item.id} className="flex items-start gap-3"><Avatar name={item.user.display_name} url={item.user.avatar_url} size="md" /><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className="font-semibold">{item.user.display_name}</span>{item.is_mine && <span className="rounded-full bg-peach px-2 py-0.5 text-[10px] font-bold">you</span>}<span className="text-[11px] text-mocha/55">{timeAgo(item.created_at)}</span></div><p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-cocoa/85">{item.text}</p></div></Card>)}</div></>}</div>
}

export function MyStoriesPage() {
  const { familyId } = useAuth(); const [items, setItems] = useState<any[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState('')
  const load = useCallback(async () => { if (!familyId) { setLoading(false); return } try { setItems((await get(`/api/updates?family_id=${familyId}&limit=60&saved_only=true&saved_scope=me`)).items || []) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [familyId])
  useEffect(() => { load() }, [load])
  if (!familyId) return <Empty title="No family circle yet" body="Join or create a circle to see your saved stories." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  return <div className="mx-auto max-w-3xl"><PageTitle eyebrow="My Stories" title="The moments you kept." subtitle="Stories and reels you saved for yourself, newest first." /><ErrorBox message={error} />{loading ? <Spinner /> : items.length === 0 ? <Empty title="Nothing saved yet" body="Tap Save on any family story or reel and it will appear here." action={<Link to="/feed"><Button>Open family stories</Button></Link>} /> : <div className="space-y-5">{items.map((item) => <UpdateCard key={item.id} update={item} onChange={load} />)}</div>}</div>
}

export function TimeMachinePage() {
  const { familyId } = useAuth(); const [items, setItems] = useState<any[]>([]); const [members, setMembers] = useState<any[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState('')
  const [filters, setFilters] = useState({ member_id: '', category: '', year: '', month: '' })
  const load = useCallback(async () => { if (!familyId) { setLoading(false); return } const params = new URLSearchParams({ family_id: familyId, limit: '60', saved_only: 'true', saved_scope: 'me_or_author' }); Object.entries(filters).forEach(([key, value]) => { if (value) params.set(key, value) }); try { setItems((await get(`/api/memories?${params}`)).items || []) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [familyId, filters])
  useEffect(() => { if (!familyId) return; get(`/api/families/${familyId}/members`).then((r) => setMembers(r.items || [])).catch(() => {}) }, [familyId])
  useEffect(() => { load() }, [load])
  if (!familyId) return <Empty title="No family circle yet" body="Your family Time Machine starts when you join a circle." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  return <div className="mx-auto max-w-4xl"><PageTitle eyebrow="Family Time Machine" title="The moments you kept." subtitle="Stories and reels saved by you or by the family member who shared them." action={<Link to="/memories/monthly"><Button variant="secondary"><Sparkles className="h-4 w-4" /> Monthly recaps</Button></Link>} /><Card className="mb-5 grid gap-3 sm:grid-cols-4"><select className={inputClass} value={filters.member_id} onChange={(e) => setFilters({ ...filters, member_id: e.target.value })}><option value="">Everyone</option>{members.map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}</select><select className={inputClass} value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })}><option value="">All categories</option>{CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}</select><input className={inputClass} type="number" placeholder="Year" value={filters.year} onChange={(e) => setFilters({ ...filters, year: e.target.value })} /><select className={inputClass} value={filters.month} onChange={(e) => setFilters({ ...filters, month: e.target.value })}><option value="">Any month</option>{Array.from({ length: 12 }, (_, i) => <option key={i + 1} value={i + 1}>{new Date(2024, i, 1).toLocaleString('en-IN', { month: 'long' })}</option>)}</select></Card><ErrorBox message={error} />{loading ? <Spinner /> : items.length === 0 ? <Empty title="No memories match these filters" body="Try a wider month or a different family member." /> : <div className="space-y-5">{items.map((item) => <UpdateCard key={item.id} update={item} />)}</div>}</div>
}

export function MonthlyPage() {
  const { familyId } = useAuth(); const now = new Date(); const [year, setYear] = useState(now.getFullYear()); const [month, setMonth] = useState(now.getMonth() + 1); const [data, setData] = useState<any>(null); const [loading, setLoading] = useState(true); const [error, setError] = useState('')
  const load = useCallback(async () => { if (!familyId) { setLoading(false); return } setLoading(true); setError(''); try { setData(await get(`/api/memories/monthly?family_id=${familyId}&year=${year}&month=${month}`)) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [familyId, year, month])
  useEffect(() => { load() }, [load])
  if (!familyId) return <Empty title="No family circle yet" body="Monthly recaps belong to a family circle." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  const stats = data?.stats || {}
  const labels: [string, string][] = [['moments', 'moments shared'], ['participating_members', 'family members'], ['photographs', 'photographs'], ['voice_stories', 'voice stories'], ['memory_videos', 'memory films'], ['celebrations', 'celebrations'], ['birthdays', 'birthdays']]
  return <div className="mx-auto max-w-4xl"><PageTitle eyebrow="Monthly memory" title="Our month, together." subtitle="A gentle recap built only from what your family actually shared." action={<Link to="/memories"><Button variant="secondary">Back to Time Machine</Button></Link>} /><Card className="mb-5 flex flex-wrap items-center gap-3"><select className={inputClass + ' max-w-[150px]'} value={year} onChange={(e) => setYear(Number(e.target.value))}>{[now.getFullYear(), now.getFullYear() - 1, now.getFullYear() - 2].map((y) => <option key={y} value={y}>{y}</option>)}</select><select className={inputClass + ' max-w-[180px]'} value={month} onChange={(e) => setMonth(Number(e.target.value))}>{Array.from({ length: 12 }, (_, i) => <option key={i + 1} value={i + 1}>{new Date(2024, i, 1).toLocaleString('en-IN', { month: 'long' })}</option>)}</select></Card><ErrorBox message={error} />{loading ? <Spinner label="Writing your monthly recap..." /> : data && <><Card className="bg-gradient-to-br from-[#3D2A1E] to-[#6B3F2A] p-6 text-ivory sm:p-8"><div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#E9B36C]">{new Date(year, month - 1, 1).toLocaleString('en-IN', { month: 'long', year: 'numeric' })}</div><h2 className="mt-2 font-display text-4xl font-bold leading-tight sm:text-5xl">{data.title}</h2><p className="mt-5 whitespace-pre-wrap text-sm leading-relaxed text-ivory/80 sm:text-base">{data.summary}</p></Card><div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">{labels.map(([key, label]) => <Card key={key} className="text-center"><div className="font-display text-4xl font-bold text-terracotta">{stats[key] ?? 0}</div><div className="mt-1 text-xs text-mocha">{label}</div></Card>)}</div><p className="mt-3 text-center text-[11px] text-mocha/55">{data.generated_by === 'sarvam' ? 'Narrative written by Sarvam 105B from your real records.' : 'Counts are from your family records. Add a little moment to bring the next recap to life.'}</p></>}</div>
}

export function BirthdaysPage() {
  const { user, familyId } = useAuth()
  const [items, setItems] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [birthday, setBirthday] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState('')
  const [month, setMonth] = useState(() => { const now = new Date(); return new Date(now.getFullYear(), now.getMonth(), 1) })

  const load = useCallback(async () => {
    if (!familyId) { setLoading(false); return }
    try { setItems((await get(`/api/birthdays?family_id=${familyId}`)).items || []) } catch (err: any) { setError(err.message) } finally { setLoading(false) }
  }, [familyId])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    const own = items.find((item) => item.user.id === user?.id)
    if (own) { setBirthday(own.birthday || ''); setNote(own.note || '') }
  }, [items, user?.id])

  const saveOwn = async (event: React.FormEvent) => {
    event.preventDefault(); if (!familyId || !birthday) return
    setBusy('own'); setError('')
    try { await put(`/api/birthdays/${familyId}`, { birthday, note }); await load() } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }

  if (!familyId) return <Empty title="No family circle yet" body="Birthday memories are shared inside a family circle." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  const year = month.getFullYear(); const monthIndex = month.getMonth()
  const daysInMonth = new Date(year, monthIndex + 1, 0).getDate()
  const firstDay = new Date(year, monthIndex, 1).getDay()
  const today = new Date()
  const birthdaysByDay: Record<number, any[]> = {}
  for (const item of items) {
    const date = new Date(`${item.birthday}T00:00:00`)
    if (date.getMonth() === monthIndex) {
      const day = date.getDate()
      birthdaysByDay[day] = [...(birthdaysByDay[day] || []), item]
    }
  }
  const monthItems = items.filter((item) => new Date(`${item.birthday}T00:00:00`).getMonth() === monthIndex)
  const birthdayForYear = (item: any, targetYear: number) => {
    const date = new Date(`${item.birthday}T00:00:00`)
    return new Date(targetYear, date.getMonth(), date.getDate())
  }
  const ageInYear = (item: any, targetYear: number) => targetYear - new Date(`${item.birthday}T00:00:00`).getFullYear()
  const isBirthdayToday = (item: any) => {
    const date = birthdayForYear(item, year)
    return date.getFullYear() === today.getFullYear() && date.getMonth() === today.getMonth() && date.getDate() === today.getDate()
  }
  const moveMonth = (delta: number) => setMonth(new Date(year, monthIndex + delta, 1))
  const isToday = (day: number) => today.getFullYear() === year && today.getMonth() === monthIndex && today.getDate() === day

  return (
    <div className="mx-auto max-w-5xl">
      <PageTitle eyebrow="Birthdays" title="A calendar of the people you love." subtitle="Save your birthday once; everyone in your family circle can see it and remember the day." />
      <ErrorBox message={error} />
      <Card className="mb-5">
        <form onSubmit={saveOwn} className="grid gap-3 sm:grid-cols-[1fr_1.3fr_auto] sm:items-end">
          <Field label="Your birthday"><input className={inputClass} type="date" value={birthday} onChange={(e) => setBirthday(e.target.value)} required /></Field>
          <Field label="A little note (optional)"><input className={inputClass} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Loves chai and old photographs" /></Field>
          <Button type="submit" disabled={busy === 'own'}>{busy === 'own' ? 'Saving...' : birthday ? 'Update birthday' : 'Save birthday'}</Button>
        </form>
      </Card>
      <div className="grid gap-5 lg:grid-cols-[1.15fr_0.85fr]">
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <Button variant="ghost" onClick={() => moveMonth(-1)} aria-label="Previous month">‹</Button>
            <div className="font-display text-2xl font-bold">{month.toLocaleString('en-IN', { month: 'long', year: 'numeric' })}</div>
            <Button variant="ghost" onClick={() => moveMonth(1)} aria-label="Next month">›</Button>
          </div>
          <div className="grid grid-cols-7 gap-1 text-center text-[10px] font-bold uppercase tracking-wide text-mocha/55">
            {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((day) => <div key={day} className="py-1">{day}</div>)}
          </div>
          <div className="mt-1 grid grid-cols-7 gap-1">
            {Array.from({ length: firstDay }).map((_, index) => <div key={`blank-${index}`} />)}
            {Array.from({ length: daysInMonth }, (_, index) => index + 1).map((day) => (
              <div key={day} className={cx('min-h-[86px] rounded-xl border p-1.5 text-left', isToday(day) ? 'border-[#6F8F72] bg-[#EAF2E5]' : birthdaysByDay[day]?.length ? 'border-[#E7B4A5] bg-[#FBEAE5]' : 'border-[#EAD9C8] bg-white/35')}>
                <div className="flex items-center justify-between gap-1">
                  <span className={cx('text-xs font-semibold', isToday(day) ? 'text-[#3F5B39]' : 'text-mocha/70')}>{day}</span>
                  {isToday(day) && <span className="text-[9px] font-bold uppercase tracking-wide text-[#3F5B39]">Today</span>}
                </div>
                {birthdaysByDay[day]?.length ? <div className="mt-1 flex items-center gap-1 text-[#B03A2E]"><Gift className="h-3 w-3" /><span className="text-[9px] font-bold">Birthday</span></div> : null}
                {(birthdaysByDay[day] || []).map((item) => <div key={item.id} className="mt-1 truncate rounded-md bg-white/70 px-1 py-0.5 text-[9px] font-semibold text-[#8A3D2B]">{item.user.display_name}</div>)}
              </div>
            ))}
          </div>
        </Card>
        <div className="space-y-4">
          <Card>
            <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">Birthdays in {month.toLocaleString('en-IN', { month: 'long', year: 'numeric' })}</div>
            {loading ? <Spinner /> : monthItems.length === 0 ? <p className="mt-3 text-sm text-mocha">No birthdays in this month. Use the arrows to look around.</p> : <div className="mt-3 space-y-2">{monthItems.map((item) => <div key={item.id} className={cx('rounded-2xl border p-3', isBirthdayToday(item) ? 'border-terracotta bg-peach/40' : 'border-[#EAD9C8] bg-cream/50')}><div className="flex items-center gap-3"><Avatar name={item.user.display_name} url={item.user.avatar_url} size="sm" /><div className="min-w-0 flex-1"><div className="flex items-center gap-1.5"><Gift className="h-3.5 w-3.5 shrink-0 text-[#B03A2E]" /><div className="truncate font-semibold">{item.user.display_name}{item.user.id === user?.id ? ' (you)' : ''}</div></div><div className="text-xs text-mocha">{isBirthdayToday(item) ? 'Today' : birthdayForYear(item, year).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })} · turning {ageInYear(item, year)}</div>{item.note && <div className="mt-1 text-xs italic text-mocha/70">"{item.note}"</div>}</div></div></div>)}</div>}
          </Card>
          <Card className="bg-cream/70"><p className="text-sm leading-relaxed text-mocha">Birthdays are visible to everyone in this family circle. डोर will also send a notification on the day.</p></Card>
        </div>
      </div>
    </div>
  )
}

