import { Check, FileText, Film, ImagePlus, Mic, MicOff, RefreshCw, Send, Sparkles, Trash2, WandSparkles } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { CATEGORIES, api, get, mediaUrl, post, put, uploadMedia } from '../lib/api'
import { useRecorder } from '../lib/recorder'
import { Button, Card, Empty, ErrorBox, Field, PageTitle, Spinner, cx, inputClass } from '../components/ui'

const DUB_LANGUAGE_NAMES: Record<string, string> = { 'hi-IN': 'Hindi', 'en-IN': 'English', 'bn-IN': 'Bengali', 'ta-IN': 'Tamil', 'te-IN': 'Telugu', 'mr-IN': 'Marathi', 'gu-IN': 'Gujarati', 'kn-IN': 'Kannada', 'ml-IN': 'Malayalam', 'pa-IN': 'Punjabi', 'or-IN': 'Odia' }

export function SharePage() {
  const { user, familyId } = useAuth(); const navigate = useNavigate(); const [params] = useSearchParams()
  const [title, setTitle] = useState(''); const [text, setText] = useState(''); const [category, setCategory] = useState('everyday')
  const [media, setMedia] = useState<any[]>([]); const [question, setQuestion] = useState(''); const [useQuestion, setUseQuestion] = useState('')
  const [busy, setBusy] = useState(''); const [error, setError] = useState(''); const [publishedId, setPublishedId] = useState(params.get('update') || '')
  const [voiceAsset, setVoiceAsset] = useState<any>(null); const [transcriptText, setTranscriptText] = useState(''); const [transcriptId, setTranscriptId] = useState('')
  const recorder = useRecorder()

  useEffect(() => { if (!familyId) return; get(`/api/ai/daily-question?family_id=${familyId}`).then((r) => setQuestion(r.question || '')).catch(() => {}) }, [familyId])

  const addFiles = async (files: FileList | null) => {
    if (!files || !familyId) return
    const list = Array.from(files)
    const previews = list.map((file, index) => ({
      id: `local-${Date.now()}-${index}`,
      kind: file.type.startsWith('video/') ? 'video' : 'image',
      url: URL.createObjectURL(file),
      filename: file.name,
      caption: '',
      local: true,
    }))
    setMedia((current) => [...current, ...previews])
    setBusy('upload'); setError('')
    try {
      for (let index = 0; index < list.length; index += 1) {
        const file = list[index]
        const preview = previews[index]
        const asset = await uploadMedia(file, file.name, familyId)
        setMedia((current) => current.map((item) => item.id === preview.id ? asset : item))
        URL.revokeObjectURL(preview.url)
      }
    } catch (err: any) {
      setMedia((current) => current.filter((item) => !previews.some((preview) => preview.id === item.id)))
      setError(err.message)
    } finally { setBusy('') }
  }

  const finishVoice = async () => {
    if (!familyId) return; setBusy('voice'); setError('')
    try {
      const blob = await recorder.finish(); if (!blob) throw new Error('No recording was captured.')
      const asset = await uploadMedia(blob, 'voice-note.webm', familyId)
      const form = new FormData(); form.append('media_id', asset.id); form.append('language_code', user?.preferred_language || 'hi-IN')
      const result = await post('/api/ai/transcribe', form); const tr = result.transcript
      setVoiceAsset(asset); setTranscriptId(tr.id); setTranscriptText(tr.transcript || '')
    } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }

  const importDocument = async (file: File | null) => { if (!file) return; setBusy('doc'); setError(''); try { const form = new FormData(); form.append('file', file); form.append('language', user?.preferred_language || 'en-IN'); const result = await post('/api/ai/import-document', form); setText((current) => current.trim() ? `${current}\n\n${result.text}` : result.text); setBusy('') } catch (err: any) { setError(err.message); setBusy('') } }

  const approveTranscript = async () => {
    if (!transcriptId || !voiceAsset) return; setBusy('transcript'); setError('')
    try { const tr = await put(`/api/ai/transcripts/${transcriptId}`, { transcript: transcriptText, approve: true }); setMedia((current) => current.some((item) => item.id === voiceAsset.id) ? current : [...current, { ...voiceAsset, caption: 'Voice note' }]); if (!text.trim()) setText(tr.edited_transcript || tr.transcript || ''); setBusy('') } catch (err: any) { setError(err.message); setBusy('') }
  }

  const publish = async () => {
    if (!familyId) return; setBusy('publish'); setError('')
    try {
      const update = await post('/api/updates', { family_id: familyId, title: title.trim() || null, text: text.trim() || null, category, media: media.map((item) => ({ asset_id: item.id, caption: item.caption || null })), ai_question: useQuestion || null, publish: true })
      setPublishedId(update.id)
    } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }

  if (!familyId) return <Empty title="Join a family circle first" body="My Day is shared with your accepted family circle." action={<Link to="/onboarding"><Button>Set up my circle</Button></Link>} />
  if (publishedId) return <div className="mx-auto max-w-5xl"><PageTitle eyebrow="My Day" title="Your moment is shared." subtitle="Now डोर can turn it into a quiet memory reel. Nothing is shown to your family as a video until you approve it." action={<Link to={`/feed?update=${publishedId}`}><Button variant="secondary">Open family feed</Button></Link>} /><StudioPanel updateId={publishedId} /></div>

  return (
    <div className="mx-auto max-w-5xl">
      <PageTitle eyebrow="My Day" title="Share a little moment." subtitle="A photo, a voice note, a line about your day. It doesn't have to be special - ordinary is welcome here." />
      <div className="grid gap-5 lg:grid-cols-[1.15fr_0.85fr]">
        <Card className="space-y-5">
          <ErrorBox message={error} />
          {question && <div className="rounded-2xl bg-gradient-to-br from-[#F8E8D8] to-[#F0CFB8] p-4"><div className="text-[10px] font-bold uppercase tracking-[0.18em] text-clay">Today's little prompt</div><div className="mt-1 font-display text-xl font-bold">{question}</div><button onClick={() => setUseQuestion(question)} className={cx('mt-2 rounded-full px-3 py-1.5 text-xs font-semibold', useQuestion === question ? 'bg-terracotta text-ivory' : 'bg-white/60 text-clay')}>{useQuestion === question ? 'Using this prompt' : 'Use this prompt'}</button></div>}
          <Field label="A small title (optional)"><input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="A slow, warm day" maxLength={140} /></Field>
          <Field label="What would you like your family to know?"><textarea className={cx(inputClass, 'min-h-[140px] resize-y')} value={text} onChange={(e) => setText(e.target.value)} placeholder="Chai in the morning, then some time with the plants..." maxLength={5000} /></Field>
          <div className="flex flex-wrap items-center gap-2"><label className={cx('flex cursor-pointer items-center gap-2 rounded-2xl border border-dashed border-[#D9BFA9] bg-cream/50 px-4 py-2.5 text-xs font-semibold text-clay hover:bg-cream')}><FileText className="h-4 w-4" /> Import a letter or diary page<input type="file" accept="application/pdf,image/*,.docx" className="hidden" onChange={(e) => importDocument(e.target.files?.[0] || null)} /></label><span className="text-xs text-mocha/60">{busy === 'doc' ? 'Reading your document with Document AI...' : 'PDF, photo or DOCX. डोर extracts the words; you can edit them.'}</span></div>
          <div className="grid gap-3 sm:grid-cols-2"><Field label="Category"><select className={inputClass} value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((item) => <option key={item} value={item}>{item}</option>)}</select></Field><Field label="Add photos or videos"><label className={cx('flex cursor-pointer items-center justify-center gap-2 rounded-2xl border border-dashed border-[#D9BFA9] bg-cream/50 px-4 py-3 text-sm font-semibold text-clay hover:bg-cream')}><ImagePlus className="h-4 w-4" /> Choose files<input type="file" accept="image/*,video/*" multiple className="hidden" onChange={(e) => addFiles(e.target.files)} /></label></Field></div>
          <div className="flex flex-wrap gap-2">{!recorder.recording ? <Button variant="soft" onClick={recorder.start}><Mic className="h-4 w-4" /> Record a voice note</Button> : <Button variant="secondary" onClick={finishVoice}><MicOff className="h-4 w-4" /> Stop ({recorder.seconds}s)</Button>}<span className="self-center text-xs text-mocha/60">{busy === 'upload' ? 'Uploading...' : busy === 'voice' ? 'Listening to your voice note...' : 'Voice notes are transcribed first and used only after you approve them.'}</span></div>
          <ErrorBox message={recorder.error} />
          {transcriptId && <div className="rounded-2xl border border-[#EAD9C8] bg-cream/60 p-4"><div className="mb-2 flex items-center gap-2 text-sm font-bold"><FileText className="h-4 w-4 text-terracotta" /> Your transcript</div><textarea className={cx(inputClass, 'min-h-[90px]')} value={transcriptText} onChange={(e) => setTranscriptText(e.target.value)} /><div className="mt-2 flex items-center gap-2"><Button onClick={approveTranscript} disabled={busy === 'transcript' || !transcriptText.trim()}><Check className="h-4 w-4" /> {busy === 'transcript' ? 'Saving...' : 'Approve transcript'}</Button><span className="text-xs text-mocha/60">You can edit it first.</span></div></div>}
          {media.length > 0 && <div className="space-y-2"><div className="text-sm font-semibold">Attached to this moment</div>{media.map((item) => <div key={item.id} className="flex items-center gap-3 rounded-2xl bg-cream/60 p-3">{item.kind === 'image' ? <img src={mediaUrl(item.url)} className="h-12 w-12 rounded-xl object-cover" /> : item.kind === 'video' ? <video src={mediaUrl(item.url)} muted playsInline className="h-12 w-12 rounded-xl bg-black object-cover" /> : <span className="grid h-12 w-12 place-items-center rounded-xl bg-white/70 text-xl">🎙️</span>}<div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold">{item.caption || item.filename}</div><div className="text-[11px] text-mocha/60">{item.kind}</div></div><button onClick={() => setMedia((current) => current.filter((m) => m.id !== item.id))} className="rounded-full p-2 text-mocha/60 hover:bg-white hover:text-terracotta"><Trash2 className="h-4 w-4" /></button></div>)}</div>}
          <Button className="w-full py-3.5 text-base" onClick={publish} disabled={busy === 'publish' || (!text.trim() && media.length === 0)}><Send className="h-4 w-4" /> {busy === 'publish' ? 'Sharing with your family...' : 'Share with my family'}</Button>
        </Card>
        <div className="space-y-4"><Card className="bg-[#3D2A1E] text-ivory"><div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#E9B36C]">What happens next</div><h2 className="mt-2 font-display text-3xl font-bold leading-tight">Your day, turned into a quiet film.</h2><div className="mt-4 space-y-3 text-sm text-ivory/75"><p className="flex gap-2"><span className="text-[#E9B36C]">01</span> Sarvam reads your words and approved voice note.</p><p className="flex gap-2"><span className="text-[#E9B36C]">02</span> डोर writes a short narrative using only what you shared.</p><p className="flex gap-2"><span className="text-[#E9B36C]">03</span> FFmpeg makes a silent 15-30 second memory reel.</p><p className="flex gap-2"><span className="text-[#E9B36C]">04</span> You preview, edit, and approve before anyone sees it.</p></div></Card><Card className="bg-cream/70"><p className="text-sm leading-relaxed text-mocha">डोर will not invent events, people, or feelings. If you only share words, it will create a beautiful text memory card instead of pretending you shared photos.</p></Card></div>
      </div>
    </div>
  )
}

export function StudioPage() {
  const { updateId } = useParams(); const navigate = useNavigate()
  return <div className="mx-auto max-w-5xl"><PageTitle eyebrow="Reel studio" title="A quiet reel of your day." subtitle="Preview it, change the words, and approve it only when it feels right." action={<Button variant="secondary" onClick={() => navigate(-1)}>Back</Button>} />{updateId ? <StudioPanel updateId={updateId} /> : <Empty title="Choose a memory first" body="Open a story from your feed and choose Studio." />}</div>
}

export function StudioPanel({ updateId }: { updateId: string }) {
  const { familyId } = useAuth(); const [update, setUpdate] = useState<any>(null); const [video, setVideo] = useState<any>(null)
  const [loading, setLoading] = useState(true); const [busy, setBusy] = useState(''); const [error, setError] = useState(''); const [editing, setEditing] = useState(false); const [style, setStyle] = useState<'photo' | 'storybook'>('photo'); const [voiceover, setVoiceover] = useState(false); const [dubLang, setDubLang] = useState('hi-IN'); const [dubbing, setDubbing] = useState<any>(null); const [dubBusy, setDubBusy] = useState(false); const [selectedDubLang, setSelectedDubLang] = useState<string | null>(null)
  const [form, setForm] = useState({ title: '', opening_text: '', closing_text: '', narrative: '', captions: '' })
  const videoRef = useRef<HTMLVideoElement | null>(null)

  const fill = (v: any) => { setVideo(v); if (v) { setStyle(v.reel_style === 'storybook' ? 'storybook' : 'photo'); setVoiceover(!!v.voiceover_enabled); setForm({ title: v.title || '', opening_text: v.opening_text || '', closing_text: v.closing_text || '', narrative: v.narrative || '', captions: (v.captions || []).map((c: any) => c.text).join('\n') }) } }
  const load = useCallback(async () => { try { const u = await get(`/api/updates/${updateId}`); setUpdate(u); if (u.video) fill(u.video) } catch (err: any) { setError(err.message) } finally { setLoading(false) } }, [updateId])
  useEffect(() => { load() }, [load])

  useEffect(() => {
    if (!video || !['queued', 'generating'].includes(video.status)) return
    const timer = window.setInterval(async () => { try { const latest = await get(`/api/ai/video-status/${video.id}`); fill(latest); if (latest.status === 'ready' || latest.status === 'failed') window.clearInterval(timer) } catch { /* keep polling */ } }, 2500)
    return () => window.clearInterval(timer)
  }, [video?.id, video?.status])

  useEffect(() => {
    if (!dubbing) return
    const hasCompletedVideo = (dubbing.exports || []).some((item: any) => item.status === 'completed' && item.export_type === 'video' && item.download_url)
    const waitingForExport = dubbing.status === 'completed' && !hasCompletedVideo
    if (!['queued', 'in_progress'].includes(dubbing.status) && !waitingForExport) return
    const timer = window.setInterval(async () => { try { const latest = await get(`/api/ai/dubbing/${dubbing.id}`); setDubbing(latest); const ready = (latest.exports || []).some((item: any) => item.status === 'completed' && item.export_type === 'video' && item.download_url); if (!['queued', 'in_progress'].includes(latest.status) && (latest.status !== 'completed' || ready)) window.clearInterval(timer) } catch { /* keep polling */ } }, 3000)
    return () => window.clearInterval(timer)
  }, [dubbing?.id, dubbing?.status, dubbing?.exports])

  const addVoiceover = async () => {
    if (!video) return; setBusy('voiceover'); setError('')
    try { const v = await post(`/api/ai/videos/${video.id}/voiceover`, { language_code: null }); fill(v) } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  const startDubbing = async () => {
    if (!video || !dubLang) return; setDubBusy(true); setError('')
    try { const job = await post(`/api/ai/videos/${video.id}/dub`, { target_languages: [dubLang] }); setDubbing(job); setSelectedDubLang(null) } catch (err: any) { setError(err.message) } finally { setDubBusy(false) }
  }
  const selectDubLang = (lang: string) => setDubLang(lang)

  const completedDubExports = (dubbing?.exports || []).filter((item: any) => item.status === 'completed' && item.export_type === 'video' && item.download_url)
  const selectedDubExport = completedDubExports.find((item: any) => item.target_language === selectedDubLang)
  const activeVideoUrl = selectedDubExport?.download_url || video?.video_url
  const activeLanguageLabel = selectedDubExport ? (DUB_LANGUAGE_NAMES[selectedDubExport.target_language] || selectedDubExport.target_language) : null

  useEffect(() => {
    if (completedDubExports.length === 0) return
    const preferred = completedDubExports.find((item: any) => item.target_language === dubLang) || completedDubExports[0]
    if (!selectedDubLang || !completedDubExports.some((item: any) => item.target_language === selectedDubLang)) {
      setSelectedDubLang(preferred.target_language)
    }
  }, [dubbing?.exports, dubLang])

  useEffect(() => {
    if (!selectedDubExport) return
    const element = videoRef.current
    if (!element) return
    element.load()
    element.play().catch(() => { /* browser may require a tap for sound */ })
  }, [activeVideoUrl])

  const generateMemory = async () => {
    setBusy('memory'); setError('')
    try { const v = await post('/api/ai/generate-memory', { update_id: updateId, reel_style: style, voiceover }); fill(v) } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  const makeVideo = async () => {
    setBusy('video'); setError('')
    try { const v = await post('/api/ai/generate-video', { update_id: updateId, reel_style: style, voiceover }); fill(v) } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  const saveEdits = async () => {
    if (!video) return; setBusy('save'); setError('')
    try { const v = await put(`/api/ai/videos/${video.id}`, { ...form, reel_style: style, voiceover, captions: form.captions.split('\n').map((line) => line.trim()).filter(Boolean) }); fill(v); setEditing(false); await makeVideo() } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }
  const approve = async () => {
    if (!video) return; setBusy('approve'); setError('')
    try { const v = await post(`/api/ai/videos/${video.id}/approve`); fill(v); await load() } catch (err: any) { setError(err.message) } finally { setBusy('') }
  }

  if (loading) return <Spinner label="Opening your memory studio..." />
  if (!update) return <Empty title="Memory not found" body="It may have been deleted, or you may not have access." />
  return (
    <div className="space-y-5">
      <ErrorBox message={error} />
      <div className="grid gap-5 lg:grid-cols-[1fr_0.85fr]">
        <Card className="bg-[#2B1B13] p-3 text-ivory sm:p-4">
          {video?.status === 'ready' && video.video_url ? <div className="space-y-2"><div className="flex items-center justify-between px-2 text-xs text-ivory/70"><span>{activeLanguageLabel ? `Now playing: ${activeLanguageLabel} (dubbed)` : 'Original reel'}</span>{activeLanguageLabel && <button type="button" onClick={() => setSelectedDubLang(null)} className="rounded-full bg-white/10 px-3 py-1 font-semibold text-ivory">Play original</button>}</div><video ref={videoRef} key={activeVideoUrl} src={mediaUrl(activeVideoUrl)} controls playsInline autoPlay className="mx-auto max-h-[70vh] w-full rounded-3xl object-contain" /></div> : <div className="grid min-h-[420px] place-items-center rounded-3xl border border-white/10 bg-gradient-to-br from-[#3D2A1E] to-[#6B3F2A] p-8 text-center"><div><div className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-white/10"><Film className="h-7 w-7 text-[#E9B36C]" /></div><h3 className="mt-4 font-display text-3xl font-bold">{video?.status === 'failed' ? 'The film needs another try.' : video?.status ? 'Your memory reel is being made...' : 'Ready to turn this into a memory?'}</h3><p className="mx-auto mt-2 max-w-sm text-sm text-ivory/65">{video?.status === 'failed' ? (video.error_message || 'Something interrupted the render.') : 'डोर will use only the words and media you shared. Nothing is invented.'}</p>{!video && <Button className="mt-5 bg-ivory text-cocoa hover:bg-peach" onClick={generateMemory} disabled={busy === 'memory'}><Sparkles className="h-4 w-4" /> {busy === 'memory' ? 'Writing...' : 'Generate memory narrative'}</Button>}</div></div>}
          {video && video.status !== 'ready' && video.status !== 'failed' && video.status !== 'queued' && video.status !== 'generating' && <div className="mt-4 flex justify-center"><Button className="bg-ivory text-cocoa hover:bg-peach" onClick={makeVideo} disabled={busy === 'video'}><WandSparkles className="h-4 w-4" /> {busy === 'video' ? 'Starting...' : 'Create AI reel'}</Button></div>}
          {video?.status === 'failed' && <div className="mt-4 flex justify-center"><Button className="bg-ivory text-cocoa hover:bg-peach" onClick={makeVideo} disabled={busy === 'video'}><RefreshCw className="h-4 w-4" /> Try again</Button></div>}
        </Card>
        <div className="space-y-4">
          <Card>
            <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">Reel style</div>
            <div className="mt-3 grid grid-cols-2 gap-2">
              <button type="button" onClick={() => setStyle('photo')} className={cx('rounded-2xl border p-3 text-left transition', style === 'photo' ? 'border-terracotta bg-peach/60' : 'border-[#EAD9C8] bg-ivory/60 hover:bg-cream')}><div className="text-lg">Photo reel</div><div className="mt-1 text-[11px] leading-snug text-mocha">Your photos and voice note, with gentle motion and captions.</div></button>
              <button type="button" onClick={() => setStyle('storybook')} className={cx('rounded-2xl border p-3 text-left transition', style === 'storybook' ? 'border-terracotta bg-peach/60' : 'border-[#EAD9C8] bg-ivory/60 hover:bg-cream')}><div className="text-lg">Storybook reel</div><div className="mt-1 text-[11px] leading-snug text-mocha">3-5 hand-painted story scenes written from your day.</div></button>
            </div>
            <label className="mt-3 flex cursor-pointer items-center gap-2 rounded-2xl bg-cream/60 p-3 text-sm font-semibold"><input type="checkbox" checked={voiceover} onChange={(e) => setVoiceover(e.target.checked)} /> Add AI voiceover with Bulbul</label>
            <p className="mt-2 text-[11px] leading-relaxed text-mocha/65">Storybook reels use original illustrated scenes, not real-person likenesses. You still approve before sharing.</p>
          </Card>
          {video && video.status === 'ready' && <Card className="space-y-3"><div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">Voiceover and dubbing</div>{!video.narration_url ? <div><p className="text-sm text-mocha">Add a narration first, then Content Studio can dub the reel into other Indian languages.</p><Button className="mt-3" variant="soft" onClick={addVoiceover} disabled={busy === 'voiceover'}>{busy === 'voiceover' ? 'Adding voiceover...' : 'Add AI voiceover'}</Button></div> : <><div className="flex items-center gap-2 text-sm font-semibold text-[#3F5B39]"><Check className="h-4 w-4" /> Voiceover added</div><audio controls src={mediaUrl(video.narration_url)} className="w-full" /><Button variant="soft" onClick={addVoiceover} disabled={busy === 'voiceover'}>{busy === 'voiceover' ? 'Regenerating voiceover...' : 'Regenerate voiceover in current language'}</Button><div className="text-xs font-semibold text-mocha">Dub into</div><div className="flex flex-wrap gap-1.5">{[['hi-IN','Hindi'],['en-IN','English'],['bn-IN','Bengali'],['ta-IN','Tamil'],['te-IN','Telugu'],['mr-IN','Marathi'],['gu-IN','Gujarati'],['kn-IN','Kannada'],['ml-IN','Malayalam'],['pa-IN','Punjabi'],['or-IN','Odia']].map(([code, label]) => <button type="button" key={code} onClick={() => selectDubLang(code)} className={cx('rounded-full px-3 py-1.5 text-xs font-semibold', dubLang === code ? 'bg-terracotta text-ivory' : 'bg-cream text-clay')}>{label}</button>)}</div><Button variant="soft" onClick={startDubbing} disabled={dubBusy || !dubLang}>{dubBusy ? 'Starting dubbing...' : 'Dub with Content Studio'}</Button>{dubbing && <div className="rounded-2xl bg-cream/70 p-3 text-xs text-mocha"><div className="font-semibold">Dubbing: {dubbing.status} · {dubbing.progress || 0}%</div>{dubbing.error_message && <div className="mt-1 text-[#8A3D2B]">{dubbing.error_message}</div>}{completedDubExports.length > 0 && <div className="mt-3"><div className="text-xs font-semibold">Preview dubbed language</div><div className="mt-1.5 flex flex-wrap gap-1.5">{completedDubExports.map((item: any) => <button type="button" key={item.target_language} onClick={() => setSelectedDubLang(item.target_language)} className={cx('rounded-full px-3 py-1.5 text-xs font-semibold', selectedDubLang === item.target_language ? 'bg-terracotta text-ivory' : 'bg-white text-clay')}>{DUB_LANGUAGE_NAMES[item.target_language] || item.target_language}</button>)}</div></div>}{(dubbing.exports || []).filter((item: any) => item.status === 'completed' && item.download_url).map((item: any) => <a key={item.id || `${item.target_language}-${item.export_type}`} className="mt-2 block font-semibold text-terracotta underline" href={item.download_url} target="_blank" rel="noreferrer">{item.target_language} · {item.export_type} download</a>)}</div>}</>}</Card>}
          <Card><div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">Memory details</div><h2 className="mt-1 font-display text-2xl font-bold">{video?.title || update.title || 'A little moment'}</h2><p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-mocha">{video?.narrative || update.memory_narrative || update.text || 'Add a few words to your memory first.'}</p>{video?.duration_seconds && <div className="mt-3 text-xs text-mocha/60">{video.duration_seconds}s · silent film · 9:16</div>}</Card>
          {video?.reel_style === 'storybook' && (video.scenes || []).length > 0 && (
            <Card><div className="text-[11px] font-bold uppercase tracking-[0.18em] text-terracotta">Story scenes</div><div className="mt-3 space-y-2">{(video.scenes || []).map((scene: any) => <div key={scene.position} className="rounded-2xl bg-cream/60 p-3"><div className="text-[10px] font-bold uppercase tracking-wide text-clay">Scene {scene.position + 1} · {scene.duration}s</div><div className="mt-1 text-sm font-semibold">{scene.caption}</div><div className="mt-1 text-xs leading-relaxed text-mocha">{scene.visual}</div></div>)}</div></Card>
          )}
          {video && !video.is_approved && video.status === 'ready' && <Card className="space-y-3"><div className="text-sm font-semibold">Does this feel like your day?</div><div className="flex flex-wrap gap-2"><Button onClick={approve} disabled={busy === 'approve'}><Check className="h-4 w-4" /> {busy === 'approve' ? 'Sharing...' : 'Approve and share with family'}</Button><Button variant="secondary" onClick={() => setEditing((value) => !value)}>{editing ? 'Close editor' : 'Edit words'}</Button><Button variant="ghost" onClick={makeVideo} disabled={busy === 'video'}><RefreshCw className="h-4 w-4" /> Regenerate</Button></div><p className="text-xs text-mocha/65">Until you approve it, this video stays private to you.</p></Card>}
          {video?.is_approved && <Card className="bg-[#EAF2E5]"><div className="flex items-center gap-2 font-semibold text-[#3F5B39]"><Check className="h-4 w-4" /> Approved and shared with your family.</div></Card>}
          {editing && video && <Card className="space-y-3"><Field label="Title"><input className={inputClass} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field><Field label="Opening line"><input className={inputClass} value={form.opening_text} onChange={(e) => setForm({ ...form, opening_text: e.target.value })} /></Field><Field label="Closing line"><input className={inputClass} value={form.closing_text} onChange={(e) => setForm({ ...form, closing_text: e.target.value })} /></Field><Field label="Narrative"><textarea className={cx(inputClass, 'min-h-[100px]')} value={form.narrative} onChange={(e) => setForm({ ...form, narrative: e.target.value })} /></Field><Field label="Captions, one per line"><textarea className={cx(inputClass, 'min-h-[100px]')} value={form.captions} onChange={(e) => setForm({ ...form, captions: e.target.value })} /></Field><Button onClick={saveEdits} disabled={busy === 'save'}>{busy === 'save' ? 'Saving and re-rendering...' : 'Save and re-render'}</Button></Card>}
        </div>
      </div>
    </div>
  )
}
