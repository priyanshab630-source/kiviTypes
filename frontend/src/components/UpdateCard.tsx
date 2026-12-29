import { Bookmark, BookmarkCheck, Headphones, Languages, MessageCircleHeart, Sparkles, WandSparkles } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { api, mediaUrl, post, REACTION_EMOJIS, timeAgo } from '../lib/api'
import { Avatar, Button, Card, cx } from './ui'

export default function UpdateCard({ update, onChange, compact = false }: { update: any; onChange?: () => void; compact?: boolean }) {
  const { user } = useAuth()
  const [reactions, setReactions] = useState<any[]>(update.reactions || [])
  const [translated, setTranslated] = useState('')
  const [audioUrl, setAudioUrl] = useState('')
  const [busy, setBusy] = useState('')
  const [saved, setSaved] = useState(!!update.is_saved)
  const [error, setError] = useState('')
  const targetLanguage = user?.preferred_language === 'en-IN' ? 'hi-IN' : 'en-IN'

  const toggleSave = async () => {
    setBusy('save')
    setError('')
    try {
      const result = await post(`/api/updates/${update.id}/save`)
      setSaved(!!result.saved)
      onChange?.()
    } catch (err: any) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  const react = async (emoji: string) => {
    setError('')
    try {
      const result = await post(`/api/updates/${update.id}/react`, { emoji })
      setReactions(result.reactions)
    } catch (err: any) {
      setError(err.message)
    }
  }

  const translate = async () => {
    setBusy('translate')
    setError('')
    try {
      const text = [update.title, update.text].filter(Boolean).join('\n\n')
      const result = await post('/api/ai/translate', { text, target_language: targetLanguage, source_language: 'auto', source_type: 'update', source_id: update.id })
      setTranslated(result.translated_text)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  const listen = async () => {
    setBusy('listen')
    setError('')
    try {
      const text = [update.title, update.text, update.video?.narrative].filter(Boolean).join('. ')
      const result = await post('/api/ai/speak', { text: text || 'A little moment from today.', language_code: user?.preferred_language || 'en-IN' })
      setAudioUrl(result.audio_url)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  const video = update.video
  const media = update.media || []

  return (
    <Card className={cx('overflow-hidden p-0', compact && 'rounded-3xl')}>
      <div className="p-5 pb-4">
        <div className="flex items-start gap-3">
          <Avatar name={update.author?.display_name} url={update.author?.avatar_url} size="md" />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <span className="font-semibold text-cocoa">{update.author?.display_name}</span>
              <span className="text-xs text-mocha/60">{timeAgo(update.published_at || update.created_at)}</span>
              {update.category && update.category !== 'everyday' && (
                <span className="rounded-full bg-peach/60 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-clay">{update.category}</span>
              )}
            </div>
            {update.title && <h3 className="mt-1 font-display text-2xl font-bold leading-tight text-cocoa">{update.title}</h3>}
          </div>
          <button type="button" onClick={toggleSave} disabled={busy === 'save'} className={cx('inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition', saved ? 'bg-terracotta text-ivory' : 'bg-cream text-clay hover:bg-peach')}>
            {saved ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />} {saved ? 'Saved' : 'Save'}
          </button>
          {update.is_mine && (
            <Link to={`/studio/${update.id}`} className="hidden shrink-0 rounded-full bg-cream px-3 py-1.5 text-xs font-semibold text-clay hover:bg-peach sm:inline-flex">
              Studio
            </Link>
          )}
        </div>
        {update.text && <p className="mt-3 whitespace-pre-wrap text-[15px] leading-relaxed text-cocoa/85">{update.text}</p>}
        {translated && (
          <div className="mt-3 rounded-2xl bg-cream/80 p-3 text-sm leading-relaxed text-cocoa">
            <div className="mb-1 text-[10px] font-bold uppercase tracking-[0.16em] text-terracotta">Translated</div>
            {translated}
          </div>
        )}
      </div>

      {media.length > 0 && (
        <div className={cx('grid gap-1.5 px-5 pb-4', media.length === 1 ? 'grid-cols-1' : media.length === 2 ? 'grid-cols-2' : 'grid-cols-2 sm:grid-cols-3')}>
          {media.map((item: any) => (
            <div key={item.id} className="group relative overflow-hidden rounded-2xl bg-cream">
              {item.kind === 'image' && <img src={mediaUrl(item.url)} alt={item.caption || 'Family photo'} className="h-44 w-full object-cover transition duration-500 group-hover:scale-[1.03] sm:h-52" loading="lazy" />}
              {item.kind === 'video' && <video src={mediaUrl(item.url)} controls playsInline className="h-52 w-full bg-black object-cover" />}
              {item.kind === 'audio' && (
                <div className="p-3">
                  <audio src={mediaUrl(item.url)} controls className="w-full" />
                  {item.transcript?.transcript && <p className="mt-2 line-clamp-2 text-xs italic text-mocha">"{item.transcript.transcript}"</p>}
                </div>
              )}
              {item.caption && item.kind !== 'audio' && <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/65 to-transparent p-3 pt-8 text-xs font-medium text-white">{item.caption}</div>}
            </div>
          ))}
        </div>
      )}

      {video && (
        <div className="px-5 pb-4">
          {video.status === 'ready' && video.video_url ? (
            <div className="overflow-hidden rounded-3xl bg-[#24160F] shadow-warm">
              <video src={mediaUrl(video.video_url)} controls playsInline className="mx-auto max-h-[560px] w-full object-contain" />
              <div className="flex flex-wrap items-center justify-between gap-2 bg-[#2F1D14] px-4 py-3 text-xs text-[#F6E8DB]">
                <span className="inline-flex items-center gap-1.5"><Sparkles className="h-3.5 w-3.5 text-[#E9B36C]" /> {video.is_approved || !update.is_mine ? 'Shared family memory' : 'Private preview - only you can see it'}</span>
                {video.can_edit && <Link to={`/studio/${update.id}`} className="font-semibold text-[#E9B36C] hover:underline">Open studio</Link>}
              </div>
            </div>
          ) : (
            <div className="flex items-center justify-between gap-3 rounded-2xl bg-cream px-4 py-3 text-xs text-mocha">
              <span>{video.status === 'failed' ? 'The memory reel could not be made. Try again in Studio.' : 'A memory reel is being made...'}</span>
              {video.can_edit && <Link to={`/studio/${update.id}`} className="font-semibold text-terracotta">Open studio</Link>}
            </div>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 border-t border-[#EAD9C8]/70 px-5 py-3">
        <div className="flex flex-wrap items-center gap-1">
          {REACTION_EMOJIS.map((emoji) => {
            const entry = reactions.find((r: any) => r.emoji === emoji)
            return (
              <button
                key={emoji}
                onClick={() => react(emoji)}
                className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-1.5 text-sm transition', entry?.reacted_by_me ? 'bg-peach text-cocoa' : 'hover:bg-cream')}
                aria-label={`React ${emoji}`}
              >
                <span>{emoji}</span>
                {entry?.count > 0 && <span className="text-[11px] font-bold text-mocha">{entry.count}</span>}
              </button>
            )
          })}
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-1">
          <Button variant="ghost" className="px-3 py-1.5 text-xs" onClick={translate} disabled={busy === 'translate'}>
            <Languages className="h-3.5 w-3.5" /> {busy === 'translate' ? 'Translating...' : 'Translate'}
          </Button>
          <Button variant="ghost" className="px-3 py-1.5 text-xs" onClick={listen} disabled={busy === 'listen'}>
            <Headphones className="h-3.5 w-3.5" /> {busy === 'listen' ? 'Preparing...' : 'Listen'}
          </Button>
        </div>
      </div>
      {audioUrl && <div className="px-5 pb-4"><audio src={mediaUrl(audioUrl)} controls autoPlay className="w-full" /></div>}
      {error && <div className="px-5 pb-4 text-xs text-[#9A3F2B]">{error}</div>}
      {onChange && null}
    </Card>
  )
}
