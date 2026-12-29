import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { getToken, post, put } from '../lib/api'
import { useAuth } from './AuthContext'

type LanguageContextValue = {
  language: string
  setLanguage: (language: string) => Promise<void>
  t: (text: string) => string
}

const LanguageContext = createContext<LanguageContextValue | null>(null)

const CORE_KEYS = [
  'Home', 'Mood', 'My Day', 'Stories', 'My Stories', 'Family', 'Time Machine',
  'One question', 'Birthdays', 'Notifications', 'Settings', 'Sign in',
  'Create an account', 'Email', 'Password', 'Language', 'Save', 'Saved',
  'Today', 'Birthday', 'Loading...', 'Welcome back', 'Begin your thread',
  'Signing in...', 'Creating...', 'Create my account', 'Already here?',
  'Forgot password?', 'Share my day', 'Back', 'Save settings', 'Save changes',
]

function readCache(): Record<string, Record<string, string>> {
  try { return JSON.parse(localStorage.getItem('dor_ui_translations') || '{}') } catch { return {} }
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const { user, refreshUser } = useAuth()
  const [language, setLanguageState] = useState(() => localStorage.getItem('dor_language') || 'en-IN')
  const [cache, setCache] = useState<Record<string, Record<string, string>>>(readCache)
  const pending = useRef<Set<string>>(new Set())
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    document.documentElement.lang = language
    localStorage.setItem('dor_language', language)
  }, [language])

  useEffect(() => {
    if (!localStorage.getItem('dor_language_chosen') && user?.preferred_language) {
      setLanguageState(user.preferred_language)
      localStorage.setItem('dor_language', user.preferred_language)
    }
  }, [user?.id, user?.preferred_language])

  const translateBatch = useCallback(async (texts: string[], target: string) => {
    if (!getToken() || target === 'en-IN' || texts.length === 0) return
    const response = await post('/api/ai/translate', { text: texts.join('\n'), target_language: target, source_language: 'en-IN', source_type: 'ui' })
    const lines = String(response.translated_text || '').split('\n')
    if (lines.length !== texts.length) return
    setCache((current) => {
      const next = { ...current, [target]: { ...(current[target] || {}) } }
      texts.forEach((key, index) => { if (lines[index]?.trim()) next[target][key] = lines[index].trim() })
      try { localStorage.setItem('dor_ui_translations', JSON.stringify(next)) } catch { /* cache is optional */ }
      return next
    })
  }, [])

  const flushPending = useCallback(async (target: string) => {
    const keys = Array.from(pending.current).filter((key) => key && !cache[target]?.[key])
    pending.current.clear()
    if (!keys.length || !getToken()) return
    try {
      const batch: string[] = []
      let chars = 0
      for (const key of keys) {
        if (chars + key.length > 2800 && batch.length) {
          await translateBatch(batch, target)
          batch.length = 0; chars = 0
        }
        batch.push(key); chars += key.length + 1
      }
      if (batch.length) await translateBatch(batch, target)
    } catch {
      // Translation is an enhancement; keep the English text if the provider is unavailable.
    }
  }, [cache, translateBatch])

  const t = useCallback((text: string) => {
    if (!text || language === 'en-IN') return text
    const translated = cache[language]?.[text]
    if (translated) return translated
    if (text.length > 1 && text.length < 600 && !pending.current.has(text)) {
      pending.current.add(text)
      if (!timer.current) {
        timer.current = window.setTimeout(() => { timer.current = undefined; void flushPending(language) }, 180)
      }
    }
    return text
  }, [cache, flushPending, language])

  useEffect(() => {
    if (language === 'en-IN' || !getToken()) return
    const missing = CORE_KEYS.filter((key) => !cache[language]?.[key])
    if (missing.length) void translateBatch(missing, language).catch(() => {})
  }, [language, user?.id, cache, translateBatch])

  const setLanguage = useCallback(async (next: string) => {
    setLanguageState(next)
    localStorage.setItem('dor_language', next)
    localStorage.setItem('dor_language_chosen', '1')
    if (getToken()) {
      try {
        await put('/api/users/me', { preferred_language: next })
        await refreshUser()
      } catch {
        // The local UI language still changes; the next save can retry the profile update.
      }
    }
  }, [refreshUser])

  const value = useMemo<LanguageContextValue>(() => ({ language, setLanguage, t }), [language, setLanguage, t])
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  const context = useContext(LanguageContext)
  if (!context) throw new Error('useLanguage must be used inside LanguageProvider')
  return context
}
