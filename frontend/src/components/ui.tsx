import { motion } from 'framer-motion'
import { Loader2, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { avatarColor, initials, mediaUrl } from '../lib/api'
import { useLanguage } from '../context/LanguageContext'

export function cx(...parts: Array<string | false | null | undefined>) {
  return parts.filter(Boolean).join(' ')
}

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <div className="relative h-10 w-10 overflow-hidden rounded-2xl shadow-soft">
        <img src="/favicon.png" alt="डोर" className="h-full w-full object-cover" />
      </div>
      {!compact && (
        <div className="leading-none">
          <div className="font-display text-2xl font-bold tracking-tight text-cocoa">डोर</div>
          <div className="text-[10px] uppercase tracking-[0.22em] text-mocha/70">little things</div>
        </div>
      )}
    </div>
  )
}

export function Button({
  children,
  variant = 'primary',
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' | 'soft' }) {
  const { t } = useLanguage()
  const translatedChildren = Array.isArray(children)
    ? children.map((child) => typeof child === 'string' && child.trim() ? child.replace(child.trim(), t(child.trim())) : child)
    : typeof children === 'string' ? t(children) : children
  const styles = {
    primary: 'bg-terracotta text-ivory hover:bg-clay shadow-soft disabled:opacity-50',
    secondary: 'border border-terracotta/30 bg-ivory text-cocoa hover:bg-cream',
    soft: 'bg-peach/60 text-cocoa hover:bg-peach',
    ghost: 'text-mocha hover:bg-cream',
  }
  return (
    <button
      className={cx(
        'inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold transition active:scale-[0.98] disabled:cursor-not-allowed',
        styles[variant],
        className,
      )}
      {...props}
    >
      {translatedChildren}
    </button>
  )
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cx('rounded-3xl border border-[#EAD9C8] bg-white/70 p-5 shadow-soft backdrop-blur', className)}>{children}</div>
}

export function Avatar({ name, url, size = 'md', moodEmoji }: { name?: string; url?: string | null; size?: 'sm' | 'md' | 'lg' | 'xl'; moodEmoji?: string }) {
  const sizes = { sm: 'h-9 w-9 text-xs', md: 'h-12 w-12 text-sm', lg: 'h-16 w-16 text-lg', xl: 'h-24 w-24 text-2xl' }
  return (
    <div className="relative inline-flex shrink-0">
      {url ? (
        <img src={mediaUrl(url)} alt={name || 'Family member'} className={cx(sizes[size], 'rounded-full object-cover ring-2 ring-white shadow-soft')} />
      ) : (
        <div
          className={cx(sizes[size], 'grid place-items-center rounded-full font-bold text-white ring-2 ring-white shadow-soft')}
          style={{ backgroundColor: avatarColor(name) }}
        >
          {initials(name)}
        </div>
      )}
      {moodEmoji && (
        <span className="absolute -bottom-1 -right-1 grid h-7 w-7 place-items-center rounded-full bg-ivory text-base shadow-soft ring-1 ring-[#EAD9C8]">
          {moodEmoji}
        </span>
      )}
    </div>
  )
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-mocha">
      <Loader2 className="h-4 w-4 animate-spin" /> {label || 'Loading...'}
    </div>
  )
}

export function ErrorBox({ message }: { message?: string | null }) {
  if (!message) return null
  return <div className="rounded-2xl border border-[#E7B4A5] bg-[#FBEAE5] px-4 py-3 text-sm text-[#8A3D2B]">{message}</div>
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  const { t } = useLanguage()
  return (
    <label className="block space-y-1.5">
      <span className="text-sm font-semibold text-cocoa">{t(label)}</span>
      {children}
      {hint && <span className="block text-xs text-mocha/70">{t(hint)}</span>}
    </label>
  )
}

export const inputClass =
  'w-full rounded-2xl border border-[#E2CEBC] bg-ivory/80 px-4 py-3 text-sm text-cocoa outline-none transition placeholder:text-mocha/45 focus:border-terracotta focus:ring-4 focus:ring-terracotta/10'

export function PageTitle({ eyebrow, title, subtitle, action }: { eyebrow?: string; title: string; subtitle?: string; action?: ReactNode }) {
  const { t } = useLanguage()
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        {eyebrow && <div className="mb-1 text-[11px] font-bold uppercase tracking-[0.22em] text-terracotta">{eyebrow}</div>}
        <h1 className="font-display text-3xl font-bold tracking-tight text-cocoa sm:text-4xl">{title}</h1>
        {subtitle && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-mocha">{t(subtitle)}</p>}
      </div>
      {action}
    </div>
  )
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title?: string; children: ReactNode }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-[#2A1A12]/45 p-3 backdrop-blur-sm sm:items-center" onClick={onClose}>
      <motion.div
        initial={{ opacity: 0, y: 20, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        className="max-h-[88vh] w-full max-w-lg overflow-y-auto rounded-4xl border border-[#EAD9C8] bg-ivory p-5 shadow-warm"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-display text-2xl font-bold text-cocoa">{title}</h2>
          <button onClick={onClose} className="rounded-full p-2 text-mocha hover:bg-cream" aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </motion.div>
    </div>
  )
}

export function Empty({ title, body, action }: { title: string; body?: string; action?: ReactNode }) {
  return (
    <div className="rounded-3xl border border-dashed border-[#DCC5B1] bg-white/40 px-6 py-10 text-center">
      <div className="font-display text-xl font-bold text-cocoa">{title}</div>
      {body && <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-mocha">{body}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  )
}
