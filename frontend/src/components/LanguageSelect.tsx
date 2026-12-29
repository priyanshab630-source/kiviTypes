import { useLanguage } from '../context/LanguageContext'
import { LANGUAGES } from '../lib/api'
import { inputClass, cx } from './ui'

export default function LanguageSelect({ compact = false }: { compact?: boolean }) {
  const { language, setLanguage } = useLanguage()
  return (
    <select
      aria-label="Language"
      value={language}
      onChange={(event) => { void setLanguage(event.target.value) }}
      className={cx(inputClass, compact ? 'w-auto max-w-[150px] py-1.5 text-xs' : 'w-full')}
    >
      {LANGUAGES.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
    </select>
  )
}
