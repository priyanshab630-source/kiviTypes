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
  const originalTexts = useRef<WeakMap<Text, string>>(new WeakMap())
  const appliedTexts = useRef<WeakMap<Text, string>>(new WeakMap())
  const applying = useRef(false)

  useEffect(() => {
    localStorage.setItem('dor_language', language)
    if (language === 'en-IN') document.documentElement.lang = 'en'
  }, [language])

  useEffect(() => {
    if (!localStorage.getItem('dor_language_chosen') && user?.preferred_language) {
      setLanguageState(user.preferred_language)
      localStorage.setItem('dor_language', user.preferred_language)
    }
  }, [user?.id, user?.preferred_language])

  const translateBatch = useCallback(async (texts: string[], target: string) => {
    if (target === 'en-IN' || texts.length === 0) return
    const request = async (text: string) => {
      try {
        return await post('/api/ai/translate-ui', { text, target_language: target, source_language: 'en-IN' })
      } catch {
        if (!getToken()) throw new Error('not authenticated')
        return await post('/api/ai/translate', { text, target_language: target, source_language: 'en-IN', source_type: 'ui' })
      }
    }
    const separator = '\n@@@DOR_SEP@@@\n'
    let translated: string[] = []
    try {
      const response = await request(texts.join(separator))
      translated = String(response.translated_text || '').split(separator)
      if (translated.length !== texts.length) {
        translated = String(response.translated_text || '').split('\n')
      }
    } catch {
      translated = []
    }
    if (translated.length !== texts.length) {
      translated = []
      for (const text of texts) {
        try {
          const one = await request(text)
          translated.push(String(one.translated_text || text))
        } catch {
          translated.push(text)
        }
      }
    }
    if (translated.length !== texts.length) return
    setCache((current) => {
      const next = { ...current, [target]: { ...(current[target] || {}) } }
      texts.forEach((key, index) => { if (translated[index]?.trim()) next[target][key] = translated[index].trim() })
      try { localStorage.setItem('dor_ui_translations', JSON.stringify(next)) } catch { /* cache is optional */ }
      return next
    })
  }, [])

  const flushPending = useCallback(async (target: string) => {
    const keys = Array.from(pending.current).filter((key) => key && !cache[target]?.[key])
    pending.current.clear()
    if (!keys.length) return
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
    if (language === 'en-IN') return
    const missing = CORE_KEYS.filter((key) => !cache[language]?.[key])
    if (missing.length) void translateBatch(missing, language).catch(() => {})
  }, [language, user?.id, cache, translateBatch])

  useEffect(() => {
    const root = document.getElementById('root')
    if (!root) return
    let scheduled: number | undefined

    const translateDom = () => {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
      const missing = new Set<string>()
      let appliedCount = 0
      applying.current = true
      let node = walker.nextNode() as Text | null
      while (node) {
        const parent = node.parentElement
        const tag = parent?.tagName?.toLowerCase() || ''
        if (['script', 'style', 'textarea', 'input', 'option', 'code', 'pre', 'noscript'].includes(tag)) {
          node = walker.nextNode() as Text | null
          continue
        }
        let original = originalTexts.current.get(node)
        const applied = appliedTexts.current.get(node)
        if (original === undefined || (applied !== undefined && node.nodeValue !== applied)) {
          original = node.nodeValue || ''
          originalTexts.current.set(node, original)
          appliedTexts.current.delete(node)
        }
        const trimmed = original.trim()
        if (language === 'en-IN') {
          if (applied !== undefined) { node.nodeValue = original; appliedTexts.current.delete(node) }
          node = walker.nextNode() as Text | null
          continue
        }
        if (trimmed.length < 2 || !/[A-Za-z]/.test(trimmed) || /^(https?:\/\/|www\.|\S+@\S+\.\S+$)/i.test(trimmed)) {
          node = walker.nextNode() as Text | null
          continue
        }
        const translated = cache[language]?.[trimmed]
        if (translated) {
          const leading = original.match(/^\s*/)?.[0] || ''
          const trailing = original.match(/\s*$/)?.[0] || ''
          const next = `${leading}${translated}${trailing}`
          if (node.nodeValue !== next) node.nodeValue = next
          appliedTexts.current.set(node, next)
          appliedCount += 1
        } else {
          missing.add(trimmed)
          pending.current.add(trimmed)
        }
        node = walker.nextNode() as Text | null
      }
      applying.current = false
      if (language === 'en-IN') document.documentElement.lang = 'en'
      else if (missing.size === 0 && appliedCount > 0) document.documentElement.lang = language
      else document.documentElement.lang = 'en'
      if (missing.size && !timer.current) {
        timer.current = window.setTimeout(() => { timer.current = undefined; void flushPending(language) }, 180)
      }
    }

    translateDom()
    const observer = new MutationObserver(() => {
      if (applying.current) return
      window.clearTimeout(scheduled)
      scheduled = window.setTimeout(translateDom, 250)
    })
    observer.observe(root, { childList: true, subtree: true })
    return () => {
      observer.disconnect()
      if (scheduled) window.clearTimeout(scheduled)
    }
  }, [language, cache, flushPending])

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
