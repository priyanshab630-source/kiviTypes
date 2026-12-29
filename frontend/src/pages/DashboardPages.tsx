import { AnimatePresence } from 'framer-motion'
import { Bell, ChevronRight, Clock3, Heart, Mic, MicOff, Plus, Send, Sparkles, Users } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { del, get, post, put, timeAgo } from '../lib/api'
import { useRecorder } from '../lib/recorder'
import UpdateCard from '../components/UpdateCard'
import { MoodDetail, MoodRing } from '../components/MoodStatus'
import { Button, Card, Empty, ErrorBox, Modal, PageTitle, Spinner, cx, inputClass } from '../components/ui'

const FALLBACK_MOODS = [
  { code: 'happy', label: 'Happy', emoji: '😊', color: '#F2C66D' }, { code: 'excited', label: 'Excited', emoji: '🤩', color: '#FFB45E' },
  { code: 'relaxed', label: 'Relaxed', emoji: '😌', color: '#A9C5A0' }, { code: 'loved', label: 'Loved', emoji: '🥰', color: '#F3A6A6' },
  { code: 'grateful', label: 'Grateful', emoji: '🥹', color: '#E7B56F' }, { code: 'okay', label: 'Okay', emoji: '🙂', color: '#C9C3B8' },
  { code: 'tired', label: 'Tired', emoji: '🥱', color: '#B7A9CB' }, { code: 'stressed', label: 'Stressed', emoji: '😣', color: '#D98D7C' },
  { code: 'sad', label: 'Sad', emoji: '😔', color: '#8FA8C7' }, { code: 'anxious', label: 'Anxious', emoji: '😟', color: '#C5A585' },
  { code: 'angry', label: 'Angry', emoji: '😠', color: '#D97C6E' }, { code: 'lonely', label: 'Lonely', emoji: '🥺', color: '#AA9CC2' },
]

export function DashboardPage() {
  const { user, familyId, family } = useAuth()
  const navigate = useNavigate()
  const [moods, setMoods] = useState<any>(null)
  const [questions, setQuestions] = useState<any[]>([])
  const [feed, setFeed] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<any>(null)
  const [support, setSupport] = useState('')
  const [busy, setBusy] = useState('')

  const load = useCallback(async () => {
    if (!familyId) return
    setError('')
    try {
      const [moodResult, questionResult, feedResult] = await Promise.all([
        get(`/api/moods/family/${familyId}`), get('/api/moods/questions'), get(`/api/updates?family_id=${familyId}&limit=3`),
      ])
      setMoods(moodResult); setQuestions(questionResult.items || []); setFeed(feedResult.items || [])
    } catch (err: any) { setError(err.message) } finally { setLoading(false) }
  }, [familyId])

  useEffect(() => { if (!familyId) { setLoading(false); return } load() }, [familyId, load])
  useEffect(() => { const timer = window.setInterval(() => { if (familyId) load() }, 45000); return () => window.clearInterval(timer) }, [familyId, load])

  const activeQuestion = useMemo(() => questions.find((q) => q.is_active) || questions.find((q) => !q.answered) || questions[0], [questions])
  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'

  const react = async (checkinId: string, emoji: string, message?: string) => {
    setBusy(checkinId)
    try { await post(`/api/moods/${checkinId}/react`, { emoji, message: message || undefined }); await load(); if (message) setSupport('') } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }

  if (loading) return <Spinner label="Opening your family circle..." />
  if (!familyId) return <Empty title="Your family circle starts here" body="Create a circle or accept an invitation to see everyone's little moments." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><div className="text-[11px] font-bold uppercase tracking-[0.22em] text-terracotta">{family?.name || 'Your family'}</div><h1 className="mt-1 font-display text-4xl font-bold tracking-tight sm:text-5xl">{greeting}, {user?.display_name?.split(' ')[0]}.</h1><p className="mt-2 text-sm text-mocha">A small look at how everyone is doing today.</p></div>
        <div className="flex gap-2"><Link to="/mood/history"><Button variant="secondary"><Clock3 className="h-4 w-4" /> My mood history</Button></Link></div>
      </div>
      <ErrorBox message={error} />

      {family && family.member_count < 2 && (
        <Link to="/family" className="flex items-center gap-3 rounded-3xl border border-[#D8B9A4] bg-gradient-to-r from-[#FFF3E4] to-[#F7DCC7] p-4 shadow-soft transition hover:-translate-y-0.5">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-white/70 text-terracotta"><Users className="h-5 w-5" /></span>
          <span className="min-w-0 flex-1"><span className="block font-display text-xl font-bold">Invite your family to डोर</span><span className="mt-0.5 block text-xs text-mocha">They need the invite link once. After that, everyone's moods and little moments appear here.</span></span>
          <ChevronRight className="h-4 w-4 shrink-0 text-terracotta" />
        </Link>
      )}

      <section>
        <div className="mb-3 flex items-center justify-between"><div><div className="text-[11px] font-bold uppercase tracking-[0.22em] text-terracotta">Aaj ka mood</div><h2 className="font-display text-2xl font-bold">How is everyone today?</h2></div><Link to="/mood" className="inline-flex items-center gap-1 text-xs font-bold text-terracotta">Share your mood <ChevronRight className="h-3.5 w-3.5" /></Link></div>
        <div className="flex gap-3 overflow-x-auto pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {(moods?.members || []).map((card: any) => {
            const mood = card.mood
            return (
              <button key={card.user.id} onClick={() => setSelected(card)} className="group flex w-[84px] shrink-0 flex-col items-center gap-1.5 text-center" aria-label={`${card.user.display_name}'s mood`}>
                <MoodRing name={card.user.display_name} url={card.user.avatar_url} size="lg" mood={mood} />
                <div className="w-full truncate text-xs font-bold text-cocoa">{card.user.display_name}</div>
                {mood ? <div className="text-[10px] font-semibold" style={{ color: mood.mood.color }}>{mood.mood.label}</div> : <div className="text-[10px] text-mocha/50">No mood</div>}
              </button>
            )
          })}
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-[1.15fr_0.85fr]">
        <Card className="relative overflow-hidden bg-gradient-to-br from-[#F8E8D8] to-[#F0CFB8] p-6">
          <div className="pointer-events-none absolute -right-8 -top-10 h-40 w-40 rounded-full bg-white/35 blur-2xl" />
          <div className="relative">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/55 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.18em] text-clay"><Sparkles className="h-3.5 w-3.5" /> Today's question for you</div>
            <h2 className="mt-4 max-w-xl font-display text-3xl font-bold leading-tight">{activeQuestion?.question || 'How are you feeling as you start your day?'}</h2>
            <div className="mt-5 flex flex-wrap gap-2"><Link to={`/mood?period=${activeQuestion?.period || 'manual'}`}><Button><SmileIcon /> Answer with my mood</Button></Link><Button variant="secondary" onClick={() => navigate('/share')}>Share my day instead</Button></div>
          </div>
        </Card>
        <Card className="flex flex-col justify-between bg-[#3D2A1E] text-ivory">
          <div><div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#E9B36C]">My Day</div><h2 className="mt-2 font-display text-3xl font-bold leading-tight">What was one little moment from today?</h2><p className="mt-2 text-sm leading-relaxed text-ivory/70">A photo, a voice note, or a single line. डोर can turn it into a quiet story reel.</p></div>
          <Link to="/share" className="mt-6 inline-flex"><Button className="bg-ivory text-cocoa hover:bg-peach"><Plus className="h-4 w-4" /> Share a little moment</Button></Link>
        </Card>
      </div>

      <section>
        <div className="mb-3 flex items-center justify-between"><div><div className="text-[11px] font-bold uppercase tracking-[0.22em] text-terracotta">Family stories</div><h2 className="font-display text-2xl font-bold">Today's little moments</h2></div><Link to="/feed" className="inline-flex items-center gap-1 text-xs font-bold text-terracotta">See all <ChevronRight className="h-3.5 w-3.5" /></Link></div>
        {feed.length === 0 ? <Empty title="The first story is waiting" body="Share a small moment today. It doesn't have to be special - ordinary is welcome here." action={<Link to="/share"><Button>Share my day</Button></Link>} /> : <div className="space-y-4">{feed.map((item) => <UpdateCard key={item.id} update={item} />)}</div>}
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Link to="/memories" className="rounded-3xl border border-[#EAD9C8] bg-white/60 p-4 shadow-soft transition hover:-translate-y-0.5"><Clock3 className="h-5 w-5 text-terracotta" /><div className="mt-3 font-display text-xl font-bold">Time Machine</div><div className="mt-1 text-xs text-mocha">Revisit the moments you kept.</div></Link>
        <Link to="/questions" className="rounded-3xl border border-[#EAD9C8] bg-white/60 p-4 shadow-soft transition hover:-translate-y-0.5"><Heart className="h-5 w-5 text-terracotta" /><div className="mt-3 font-display text-xl font-bold">One question</div><div className="mt-1 text-xs text-mocha">A weekly family conversation.</div></Link>
        <Link to="/birthdays" className="rounded-3xl border border-[#EAD9C8] bg-white/60 p-4 shadow-soft transition hover:-translate-y-0.5"><Bell className="h-5 w-5 text-terracotta" /><div className="mt-3 font-display text-xl font-bold">Birthdays</div><div className="mt-1 text-xs text-mocha">Remember and celebrate together.</div></Link>
        <Link to="/family" className="rounded-3xl border border-[#EAD9C8] bg-white/60 p-4 shadow-soft transition hover:-translate-y-0.5"><Users className="h-5 w-5 text-terracotta" /><div className="mt-3 font-display text-xl font-bold">Family circle</div><div className="mt-1 text-xs text-mocha">Invite and manage your people.</div></Link>
      </section>

      <AnimatePresence>
        {selected && (
          <Modal open onClose={() => setSelected(null)} title={`${selected.user.display_name}'s mood`}>
            <MoodDetail mood={selected.mood} />
            <div className="mt-5 space-y-3">
              {(selected.today || []).filter((item: any) => item.id !== selected.mood?.id).length === 0 && <p className="rounded-2xl bg-cream p-3 text-sm text-mocha">No other check-ins shared today yet.</p>}
              {(selected.today || []).filter((item: any) => item.id !== selected.mood?.id).map((item: any) => (
                <div key={item.id} className="rounded-2xl border border-[#EAD9C8] bg-white/70 p-4">
                  <div className="flex items-center gap-2"><span className="text-2xl">{item.mood.emoji}</span><div><div className="text-sm font-bold">{item.mood.label} · {item.period}</div><div className="text-[11px] text-mocha/65">{timeAgo(item.updated_at)}</div></div></div>
                  {item.caption && <p className="mt-2 text-sm text-cocoa/85">"{item.caption}"</p>}
                  <div className="mt-3 flex flex-wrap gap-1">{(item.reactions || []).map((r: any) => <span key={r.emoji} className="rounded-full bg-cream px-2 py-1 text-xs">{r.emoji} {r.count}</span>)}</div>
                  {item.is_mine ? (item.reactions || []).flatMap((r: any) => r.messages || []).map((m: any, index: number) => <div key={index} className="mt-2 rounded-xl bg-peach/40 p-2 text-xs"><strong>{m.from}:</strong> {m.message}</div>) : (
                    <div className="mt-3 flex flex-wrap gap-1">{(['❤️', '🤗', '🫂', '🌸', '😊'] as string[]).map((emoji) => <button key={emoji} disabled={busy === item.id} onClick={() => react(item.id, emoji)} className="rounded-full px-2 py-1 text-lg hover:bg-cream">{emoji}</button>)}</div>
                  )}
                </div>
              ))}
            </div>
            {!(selected.today || []).some((item: any) => item.is_mine) && (selected.today || []).length > 0 && (
              <div className="mt-4 flex gap-2"><input className={inputClass} value={support} onChange={(e) => setSupport(e.target.value)} placeholder="A few kind words (optional)" maxLength={280} /><Button onClick={() => { const latest = selected.today[selected.today.length - 1]; react(latest.id, '🫂', support || 'Sending you a little hug.') }} disabled={!support.trim()}><Send className="h-4 w-4" /></Button></div>
            )}
          </Modal>
        )}
      </AnimatePresence>
    </div>
  )
}

function SmileIcon() { return <span aria-hidden>🙂</span> }

export function MoodPage() {
  const { user, familyId, families } = useAuth(); const navigate = useNavigate(); const [params] = useSearchParams()
  const [categories, setCategories] = useState<any[]>(FALLBACK_MOODS); const [questions, setQuestions] = useState<any[]>([])
  const [selected, setSelected] = useState(''); const [text, setText] = useState(''); const [caption, setCaption] = useState('')
  const [interpretation, setInterpretation] = useState<any>(null); const [busy, setBusy] = useState(''); const [error, setError] = useState(''); const [transcriptId, setTranscriptId] = useState('')
  const period = params.get('period') || 'manual'
  const recorder = useRecorder()
  useEffect(() => { get('/api/moods/categories').then((r) => setCategories(r.items || [])).catch(() => {}); get('/api/moods/questions').then((r) => setQuestions(r.items || [])).catch(() => {}) }, [])
  const question = questions.find((q) => q.period === period)
  const choose = (code: string) => { setSelected(code); setInterpretation(null); setError('') }
  const interpret = async () => {
    if (!familyId || !text.trim()) return
    setBusy('interpret'); setError('')
    try { const result = await post('/api/moods/interpret', { text: text.trim(), family_id: familyId, period }); setInterpretation(result); if (!result.ambiguous) { setSelected(result.mood_code); setCaption(result.caption || '') } } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  const confirm = async () => {
    if (!familyId || !selected) return
    setBusy('confirm'); setError('')
    try { await post('/api/moods/check-in', { family_ids: [familyId], mood_code: selected, original_response: text.trim() || null, caption: caption.trim() || null, period }); navigate('/app') } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  const finishVoice = async () => {
    setBusy('voice'); setError('')
    try {
      const blob = await recorder.finish(); if (!blob) throw new Error('No recording was captured.')
      const asset = await post('/api/media/upload', (() => { const form = new FormData(); form.append('file', blob, 'voice-note.webm'); if (familyId) form.append('family_id', familyId); return form })())
      const form = new FormData(); form.append('media_id', asset.id); form.append('language_code', user?.preferred_language || 'hi-IN')
      const result = await post('/api/ai/transcribe', form); const tr = result.transcript
      setTranscriptId(tr.id); setText(tr.transcript || ''); await put(`/api/ai/transcripts/${tr.id}`, { transcript: tr.transcript, approve: true })
    } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  if (!familyId) return <Empty title="Join a family circle first" body="A mood is shared with your family circle, so you need one before checking in." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  return (
    <div className="mx-auto max-w-4xl">
      <PageTitle eyebrow="Aaj ka mood" title="How are you feeling right now?" subtitle="You can answer with a tap, a few words, or a voice note. Nothing is shared until you confirm it." />
      <div className="grid gap-5 lg:grid-cols-[1.05fr_0.95fr]">
        <Card>
          {question && <div className="mb-5 rounded-2xl bg-gradient-to-br from-[#F8E8D8] to-[#F0CFB8] p-4"><div className="text-[10px] font-bold uppercase tracking-[0.18em] text-clay">{period} check-in</div><div className="mt-1 font-display text-2xl font-bold">{question.question}</div></div>}
          <div className="mb-2 text-xs font-bold uppercase tracking-[0.16em] text-mocha/65">Pick a mood</div>
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
            {categories.map((mood) => <button key={mood.code} onClick={() => choose(mood.code)} className={cx('rounded-2xl border px-2 py-3 text-center transition', selected === mood.code ? 'border-terracotta bg-peach/60 shadow-soft' : 'border-[#EAD9C8] bg-ivory/60 hover:bg-cream')}><div className="text-2xl">{mood.emoji}</div><div className="mt-1 text-[11px] font-semibold">{mood.label}</div></button>)}
          </div>
          <div className="mt-5 space-y-2"><label className="text-sm font-semibold">A few words (optional)</label><textarea className={cx(inputClass, 'min-h-[90px] resize-y')} value={text} onChange={(e) => setText(e.target.value)} placeholder="Had a lovely morning with my plants..." maxLength={4000} /></div>
          <div className="mt-3 flex flex-wrap gap-2"><Button variant="secondary" onClick={interpret} disabled={!text.trim() || busy === 'interpret'}><Sparkles className="h-4 w-4" /> {busy === 'interpret' ? 'Understanding...' : 'Understand my words'}</Button>{!recorder.recording ? <Button variant="soft" onClick={recorder.start} disabled={busy === 'voice'}><Mic className="h-4 w-4" /> Record a voice note</Button> : <Button variant="secondary" onClick={finishVoice}><MicOff className="h-4 w-4" /> Stop ({recorder.seconds}s)</Button>}</div>
          <ErrorBox message={error || recorder.error} />
          {interpretation && <div className={cx('mt-4 rounded-2xl p-4 text-sm', interpretation.ambiguous ? 'bg-[#FBEAE5] text-[#8A3D2B]' : 'bg-[#EAF2E5] text-[#3F5B39]')}><strong>{interpretation.ambiguous ? 'Let us choose it together.' : 'Does this feel right?'}</strong><div className="mt-1">{interpretation.ambiguous ? interpretation.reason : `${interpretation.reason} Mood: ${interpretation.mood_code}.`}</div></div>}
        </Card>
        <div className="space-y-4">
          <Card><div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">Your check-in</div><div className="mt-4 flex items-center gap-3">{selected ? <span className="text-4xl">{categories.find((m) => m.code === selected)?.emoji}</span> : <span className="grid h-14 w-14 place-items-center rounded-full bg-cream text-2xl">?</span>}<div><div className="font-display text-2xl font-bold">{selected ? categories.find((m) => m.code === selected)?.label : 'Choose a mood'}</div><div className="text-xs text-mocha">{families.length} family circle{families.length === 1 ? '' : 's'} available · sharing with {families.find((f) => f.id === familyId)?.name}</div></div></div><div className="mt-4"><label className="text-sm font-semibold">A short caption (optional)</label><input className={inputClass + ' mt-1'} value={caption} onChange={(e) => setCaption(e.target.value)} placeholder="One line your family will understand." maxLength={280} /></div><Button className="mt-4 w-full py-3" disabled={!selected || busy === 'confirm'} onClick={confirm}>{busy === 'confirm' ? 'Sharing...' : 'Confirm and share my mood'}</Button><p className="mt-2 text-center text-[11px] text-mocha/65">Only your accepted family circle will see this. You can remove it anytime.</p></Card>
          <Card className="bg-cream/70"><div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">A gentle note</div><p className="mt-2 text-sm leading-relaxed text-mocha">डोर does not diagnose or guess feelings. If your words are unclear, it will ask you to pick your own mood. Skipping a check-in is always okay.</p></Card>
        </div>
      </div>
    </div>
  )
}

export function MoodHistoryPage() {
  const [items, setItems] = useState<any[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState('')
  const load = useCallback(async () => { try { setItems((await get('/api/moods/history')).items || []) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [])
  useEffect(() => { load() }, [load])
  const remove = async (id: string) => { if (!window.confirm('Remove this mood from your history?')) return; try { await del(`/api/moods/${id}`); await load() } catch (err: any) { setError(err.message) } }
  return <div className="mx-auto max-w-3xl"><PageTitle eyebrow="Private to you" title="Your mood history" subtitle="Only you can see this personal history. Previous moods are kept here even when a new mood replaces your current status." /><ErrorBox message={error} />{loading ? <Spinner /> : items.length === 0 ? <Empty title="No moods yet" body="Your check-ins will appear here after you confirm them." action={<Link to="/mood"><Button>Share a mood</Button></Link>} /> : <div className="space-y-3">{items.map((item) => <Card key={item.id} className="flex items-start gap-4"><span className="text-3xl">{item.mood?.emoji}</span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className="font-bold">{item.mood?.label}</span><span className="text-xs text-mocha/60">{item.period} · {timeAgo(item.created_at)}</span>{item.is_current && <span className="rounded-full bg-[#EAF2E5] px-2 py-0.5 text-[10px] font-bold text-[#3F5B39]">current</span>}</div>{item.caption && <p className="mt-1 text-sm text-cocoa/85">"{item.caption}"</p>}{item.original_response && <p className="mt-1 text-xs italic text-mocha/70">You said: {item.original_response}</p>}<div className="mt-1 text-[11px] text-mocha/60">{item.family_name}</div></div><button onClick={() => remove(item.id)} className="rounded-full px-2 py-1 text-xs text-mocha/60 hover:bg-cream hover:text-terracotta">Remove</button></Card>)}</div>}</div>
}

export function NotificationsPage() {
  const [items, setItems] = useState<any[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState('')
  const load = useCallback(async () => { try { setItems((await get('/api/notifications')).items || []) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [])
  useEffect(() => { load() }, [load])
  const read = async (id: string) => { try { await put(`/api/notifications/${id}/read`, {}); window.dispatchEvent(new Event('dor-notifications-changed')); await load() } catch (err: any) { setError(err.message) } }
  const all = async () => { try { await post('/api/notifications/read-all'); window.dispatchEvent(new Event('dor-notifications-changed')); await load() } catch (err: any) { setError(err.message) } }
  return <div className="mx-auto max-w-3xl"><PageTitle eyebrow="Little hellos" title="Notifications" subtitle="Gentle reminders about what your family shared. No guilt, no pressure." action={<Button variant="secondary" onClick={all}>Mark all as read</Button>} /><ErrorBox message={error} />{loading ? <Spinner /> : items.length === 0 ? <Empty title="Nothing new right now" body="When someone shares a moment or updates their mood, a small hello will appear here." /> : <div className="space-y-3">{items.map((item) => <button key={item.id} onClick={() => { if (!item.is_read) read(item.id) }} className={cx('w-full rounded-3xl border p-4 text-left transition', item.is_read ? 'border-[#EAD9C8] bg-white/45' : 'border-[#D8B9A4] bg-white/80 shadow-soft')}><div className="flex items-start gap-3"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-peach/60">{item.kind === 'birthday' ? '🎂' : item.kind === 'mood_reminder' ? '☀️' : item.kind === 'reaction' ? '💌' : '🌱'}</span><div><div className="font-semibold">{item.title}</div><p className="mt-1 text-sm leading-relaxed text-mocha">{item.body}</p><div className="mt-1 text-[11px] text-mocha/55">{timeAgo(item.created_at)}</div></div>{!item.is_read && <span className="ml-auto mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-terracotta" />}</div></button>)}</div>}</div>
}
