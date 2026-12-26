import { ChevronRight } from 'lucide-react'
import { timeAgo } from '../lib/api'
import { Avatar, cx } from './ui'

// A WhatsApp-status style avatar: the mood colour becomes a ring around the picture.
export function MoodRing({ name, url, size = 'lg', mood }: { name?: string; url?: string | null; size?: 'sm' | 'md' | 'lg' | 'xl'; mood?: any }) {
  const color = mood?.mood?.color
  return (
    <span
      className={cx('inline-flex shrink-0 rounded-full p-[3px]', mood && 'shadow-soft')}
      style={{ background: color ? `conic-gradient(from 200deg, ${color}, #E9B36C, ${color})` : '#EAD9C8' }}
    >
      <span className="inline-flex rounded-full bg-ivory p-[2px]">
        <Avatar name={name} url={url} size={size} moodEmoji={mood?.mood?.emoji} />
      </span>
    </span>
  )
}

// The crisp one-line mood on a profile. Tapping it opens the full description.
export function MoodPill({ mood, onClick }: { mood: any; onClick?: () => void }) {
  if (!mood?.mood) return null
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-center gap-3 rounded-2xl border border-[#EAD9C8] bg-white/70 px-3 py-2 text-left transition hover:bg-white"
      aria-label={`Open the full ${mood.mood.label} mood`}
    >
      <span className="text-2xl" aria-hidden>{mood.mood.emoji}</span>
      <span className="min-w-0 flex-1">
        <span className="flex items-baseline gap-2">
          <span className="text-sm font-bold" style={{ color: mood.mood.color }}>{mood.mood.label}</span>
          <span className="text-[10px] text-mocha/55">{timeAgo(mood.updated_at)}</span>
        </span>
        <span className="block truncate text-xs text-mocha">{mood.caption || 'Shared a mood'}</span>
      </span>
      <ChevronRight className="h-4 w-4 shrink-0 text-mocha/40" />
    </button>
  )
}

// The full mood description shown inside the modal.
export function MoodDetail({ mood }: { mood: any }) {
  if (!mood?.mood) return <p className="rounded-2xl bg-cream p-3 text-sm text-mocha">No mood shared right now.</p>
  return (
    <div className="rounded-3xl border border-[#EAD9C8] bg-white/70 p-4">
      <div className="flex items-center gap-3">
        <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full text-3xl" style={{ backgroundColor: `${mood.mood.color}33` }}>{mood.mood.emoji}</span>
        <div className="min-w-0">
          <div className="font-display text-2xl font-bold" style={{ color: mood.mood.color }}>{mood.mood.label}</div>
          <div className="text-[11px] text-mocha/60">{mood.period} · {timeAgo(mood.updated_at)}</div>
        </div>
      </div>
      {mood.caption ? <p className="mt-3 text-sm leading-relaxed text-cocoa">{mood.caption}</p> : <p className="mt-3 text-sm text-mocha/60">No words were added with this mood.</p>}
      {mood.original_response && (
        <div className="mt-3 rounded-2xl bg-cream/70 p-3 text-sm text-mocha">
          <span className="font-semibold text-cocoa">{mood.is_mine ? 'In your words: ' : 'In their words: '}</span>
          {mood.original_response}
        </div>
      )}
      {(mood.reactions || []).length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          {mood.reactions.map((r: any) => <span key={r.emoji} className="rounded-full bg-cream px-2 py-1 text-xs">{r.emoji} {r.count}</span>)}
        </div>
      )}
    </div>
  )
}
