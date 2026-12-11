import { Component, type ErrorInfo, type ReactNode, useEffect, useRef, useState } from 'react'
import { loadCharacter } from './api'
import { FoxScene } from './FoxScene'
import type { CharacterProfile, MoodState } from './types'
import { AppIcon } from '../../shared/AppIcon'
import type { AppIconName } from '../../shared/AppIcon'

const moods: Array<{ key: MoodState; label: string; icon: AppIconName }> = [
  { key: 'joy', label: 'Радость', icon: 'joy' },
  { key: 'surprise', label: 'Удивление', icon: 'surprise' },
  { key: 'sleepy', label: 'Сонный', icon: 'sleepy' },
  { key: 'calm', label: 'Спокойствие', icon: 'calm' },
]

class SceneBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {}

  render() {
    if (!this.state.failed) return this.props.children
    return <svg className="fox-fallback" role="img" aria-label="Иллюстрация лисёнка Луми" viewBox="0 0 320 260">
      <ellipse cx="160" cy="223" rx="103" ry="15" fill="#d5c4a4" />
      <path d="M205 167c55-3 72 35 47 49-20 11-43-4-55-27" fill="#c97742" />
      <path d="M237 195c15-1 22 9 13 15-10 6-20-1-26-8" fill="#f1dfbf" />
      <ellipse cx="158" cy="177" rx="61" ry="54" fill="#cc7842" />
      <ellipse cx="153" cy="190" rx="39" ry="37" fill="#f4dfbc" />
      <circle cx="160" cy="102" r="58" fill="#cf7d43" />
      <path d="M111 62 100 8q-2-9 10-1l43 42m16 0 43-42q12-8 10 1l-11 54" fill="#cf7d43" />
      <path d="m112 45-5-23 27 25m60 0 27-25-5 23" fill="#e9b18a" />
      <ellipse cx="160" cy="125" rx="39" ry="24" fill="#f4dfbc" />
      <circle cx="145" cy="98" r="6" fill="#45352f" /><circle cx="177" cy="98" r="6" fill="#45352f" />
      <ellipse cx="160" cy="119" rx="5" ry="4" fill="#45352f" />
    </svg>
  }
}

export function CharacterPanel({ moodValue }: { moodValue?: number }) {
  const [character, setCharacter] = useState<CharacterProfile | null>(null)
  const [animation, setAnimation] = useState<MoodState>('calm')
  const [autoPlay, setAutoPlay] = useState(true)
  const manualTimer = useRef<number | null>(null)

  useEffect(() => {
    loadCharacter().then(setCharacter).catch(() => undefined)
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Moscow'
    fetch('/api/proactive/timezone', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ timezone }),
    }).catch(() => undefined)
  }, [])

  const currentMood = moodValue ?? character?.mood ?? 60
  const moodExpression: MoodState = currentMood >= 80 ? 'joy' : currentMood <= 24 ? 'sleepy' : currentMood <= 39 ? 'surprise' : 'calm'
  const currentLabel = currentMood >= 80 ? 'Радостное' : currentMood >= 60 ? 'Спокойное' : currentMood >= 40 ? 'Нейтральное' : currentMood >= 25 ? 'Задумчивое' : 'Грустное'
  const moodText = moods.find((item) => item.key === animation)?.label ?? currentLabel

  useEffect(() => {
    setAnimation(moodExpression)
    setAutoPlay(true)
  }, [moodExpression])

  useEffect(() => {
    if (!autoPlay) return
    const timer = window.setInterval(() => {
      setAnimation((current) => moods[(moods.findIndex((item) => item.key === current) + 1) % moods.length].key)
    }, 11000)
    return () => window.clearInterval(timer)
  }, [autoPlay])

  useEffect(() => () => { if (manualTimer.current !== null) window.clearTimeout(manualTimer.current) }, [])

  function playMood(key: MoodState) {
    setAutoPlay(false)
    setAnimation(key)
    if (manualTimer.current !== null) window.clearTimeout(manualTimer.current)
    manualTimer.current = window.setTimeout(() => setAutoPlay(true), 6000)
  }

  function resumeAutoPlay() {
    if (manualTimer.current !== null) window.clearTimeout(manualTimer.current)
    setAnimation((current) => moods[(moods.findIndex((item) => item.key === current) + 1) % moods.length].key)
    setAutoPlay(true)
  }

  return (
    <section className="character-panel" aria-label="Персонаж Луми">
      <div className="scene-wrap"><SceneBoundary><FoxScene mood={moodExpression} animation={animation} /></SceneBoundary></div>
      <div className="character-caption">
        <div>
          <div className="character-title">{character?.name ?? 'Луми'} <span className="sparkle"><AppIcon name="joy" /></span></div>
          <div className="character-place">Лисёнок из Петрозаводска</div>
        </div>
        <div className="mood-pill"><span className="mood-dot" />{currentLabel.toLowerCase()}</div>
      </div>
      <div className="activity-note"><strong>Сегодня:</strong> {character?.activity ?? 'гуляет по лесным тропам'}</div>
      <div className="animation-heading">Эмоции Луми <span>Нажми, чтобы увидеть реакцию</span></div>
      <div className="animation-row" aria-label="Анимации Луми">
        {moods.map((item) => (
          <button key={item.key} type="button" className={`animation-button ${animation === item.key ? 'active' : ''}`}
            aria-pressed={animation === item.key} onClick={() => playMood(item.key)}>
            <span><AppIcon name={item.icon} /></span><small>{item.label}</small>
          </button>
        ))}
        <button type="button" className={`animation-button auto-button ${autoPlay ? 'active' : ''}`} onClick={resumeAutoPlay} aria-label="Включить автоматическую смену эмоций" aria-pressed={autoPlay}>
          <span><AppIcon name="auto" /></span><small>Авто</small>
        </button>
      </div>
      <p className="mood-reason">{character?.mood_reason ?? 'Настроение меняется во время общения'}</p>
      <span className="scene-mood-name" aria-live="polite">Луми: {moodText}</span>
    </section>
  )
}
