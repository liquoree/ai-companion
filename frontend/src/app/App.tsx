import { lazy, Suspense, useEffect, useState } from 'react'
import { api } from '../shared/api'
import { loadLifeEvents } from '../modules/character/api'
import type { CharacterProfile, LifeEvent } from '../modules/character/types'
import { ChatPanel } from '../modules/chat/ChatPanel'
import { loadNews, refreshNews } from '../modules/news/api'
import type { NewsItem } from '../modules/news/api'
import { loadAdaptation, resetAdaptation, updateAdaptation } from '../modules/adaptation/api'
import type { AdaptationKey, AdaptationState } from '../modules/adaptation/api'
import { AppIcon } from '../shared/AppIcon'
import type { AppIconName } from '../shared/AppIcon'

type Section = 'chat' | 'profile' | 'diary' | 'news' | 'memory' | 'settings'
type Overview = { model: string; mood: number; memory_count: number; message_count: number; estimated_spend_rub: number; budget_rub: number }
const CharacterPanel = lazy(() => import('../modules/character/CharacterPanel').then((module) => ({ default: module.CharacterPanel })))

const nav: Array<{ key: Section; label: string; icon: AppIconName }> = [
  { key: 'chat', label: 'Болталка', icon: 'chat' },
  { key: 'profile', label: 'О Луми', icon: 'fox' },
  { key: 'diary', label: 'Истории', icon: 'book' },
  { key: 'news', label: 'Новости', icon: 'sparkles' },
  { key: 'memory', label: 'Память', icon: 'heart' },
  { key: 'settings', label: 'Настройки', icon: 'settings' },
]

export function App() {
  const [section, setSection] = useState<Section>('chat')
  const [mobileView, setMobileView] = useState<'chat' | 'lumi'>('chat')
  const [overview, setOverview] = useState<Overview | null>(null)
  const [events, setEvents] = useState<LifeEvent[]>([])
  const [profile, setProfile] = useState<CharacterProfile | null>(null)
  const [moodHistory, setMoodHistory] = useState<Array<{ value: number; reason: string; created_at: string | null }>>([])
  const [news, setNews] = useState<NewsItem[]>([])
  const [newsContext, setNewsContext] = useState<NewsItem | null>(null)
  const [memories, setMemories] = useState<Array<{ id: number; fact: string; category: string }>>([])
  const [adaptation, setAdaptation] = useState<AdaptationState | null>(null)
  const [panelError, setPanelError] = useState('')
  const [refreshing, setRefreshing] = useState(false)
  const [newsStatus, setNewsStatus] = useState('')

  useEffect(() => {
    api<Overview>('/overview').then(setOverview).catch(() => undefined)
  }, [])

  useEffect(() => {
    setPanelError('')
    if (section === 'diary') loadLifeEvents().then(setEvents).catch((error) => setPanelError(String(error)))
    if (section === 'profile') {
      api<CharacterProfile>('/character').then(setProfile).catch((error) => setPanelError(String(error)))
      api<Array<{ value: number; reason: string; created_at: string | null }>>('/character/mood-history')
        .then(setMoodHistory).catch(() => undefined)
    }
    if (section === 'news') loadNews().then((result) => setNews(result.items)).catch((error) => setPanelError(String(error)))
    if (section === 'memory') api<typeof memories>('/memories').then(setMemories).catch((error) => setPanelError(String(error)))
    if (section === 'settings') loadAdaptation().then(setAdaptation).catch((error) => setPanelError(String(error)))
  }, [section])

  function changeMood(mood: number) {
    setOverview((current) => current ? { ...current, mood } : current)
  }

  async function doRefreshNews() {
    setRefreshing(true)
    setPanelError('')
    setNewsStatus('')
    try {
      const result = await refreshNews()
      setNews(result.items)
      setNewsStatus(result.message)
    } catch (error) {
      setPanelError(error instanceof Error ? error.message : 'Источник новостей недоступен')
    }
    finally { setRefreshing(false) }
  }

  async function removeMemory(id: number) {
    await api(`/memories/${id}`, { method: 'DELETE' })
    setMemories((current) => current.filter((item) => item.id !== id))
  }

  async function clearMemories() {
    if (!memories.length || !window.confirm('Полностью очистить память Луми? Переписка останется, но сохранённые факты будут удалены.')) return
    setPanelError('')
    try {
      await api('/memories', { method: 'DELETE' })
      setMemories([])
    } catch (error) {
      setPanelError(error instanceof Error ? error.message : 'Не удалось очистить память')
    }
  }

  async function setPreference(key: AdaptationKey, value: number) {
    if (!adaptation) return
    const reason = value > adaptation[key].value ? 'Пользователь попросил изменить стиль общения' : 'Изменение по обратной связи пользователя'
    await updateAdaptation(key, value, reason)
    setAdaptation((current) => current ? { ...current, [key]: { value, reason } } : current)
  }

  async function resetPreferences() {
    await resetAdaptation()
    setAdaptation(await loadAdaptation())
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home" onClick={(event) => { event.preventDefault(); setSection('chat') }}>
          <span className="brand-mark"><AppIcon name="flower" /></span><span>AI companion<small>ТВОЙ ДРУГ ИЗ КАРЕЛИИ</small></span>
        </a>
        <div className="topbar-right"><span className="fiction-pill">Персонаж на базе ИИ</span><span className="profile-chip"><AppIcon name="sparkles" /></span></div>
      </header>

      <main className="app-main">
        <nav className="side-nav" aria-label="Разделы">
          {nav.map((item) => <button key={item.key} className={section === item.key ? 'selected' : ''}
            onClick={() => setSection(item.key)}><span className="nav-icon"><AppIcon name={item.icon} /></span>{item.label}</button>)}
        </nav>

        <div className={`content-area ${section === 'chat' ? 'chat-content-area' : ''}`}>
          {section === 'chat' ? <>
            <div className="mobile-switch" role="tablist" aria-label="Показать">
              <button role="tab" aria-selected={mobileView === 'chat'} className={mobileView === 'chat' ? 'active' : ''} onClick={() => setMobileView('chat')}>Переписка</button>
              <button role="tab" aria-selected={mobileView === 'lumi'} className={mobileView === 'lumi' ? 'active' : ''} onClick={() => setMobileView('lumi')}>Луми</button>
            </div>
            <div className={`main-grid mobile-${mobileView}`}>
              <ChatPanel onMoodChange={changeMood}
                newsContext={newsContext} onNewsContextUsed={() => setNewsContext(null)} />
              <div className="character-column">
                <Suspense fallback={<div className="character-loading">Луми готовится выйти на сцену…</div>}>
                  <CharacterPanel moodValue={overview?.mood} />
                </Suspense>
                <div className="diary-teaser"><span>Из жизни Луми</span><p>«Сойка Ийри показала мне тихую тропу у ручья. Там так приятно журчит вода!»</p><button onClick={() => setSection('diary')}>Читать истории <AppIcon name="external" /></button></div>
              </div>
            </div>
          </> : <section className="info-panel">
            <button className="back-link" onClick={() => setSection('chat')}>
              <svg aria-hidden="true" viewBox="0 0 20 20"><path d="M12.5 4.5 7 10l5.5 5.5M7.5 10H17" /></svg>
              Вернуться в чат
            </button>
            {section === 'diary' && <>
              <div className="section-heading"><span><AppIcon name="book" /></span><div><h1>Что нового у Луми?</h1><p>Луми делится тем, как проходят его дни в Карелии</p></div></div>
              {events.map((event) => <article className="story-card" key={event.id}><time>{event.event_date}</time><h2>{event.title}</h2><p>{event.detail}</p></article>)}
              {!events.length && !panelError && <p className="empty-state">Новая история появится сегодня.</p>}
            </>}
            {section === 'profile' && profile && <>
              <div className="section-heading"><span><AppIcon name="fox" /></span><div><h1>Знакомься, {profile.name}!</h1><p>{profile.species} из {profile.city}, {profile.region}</p></div></div>
              <article className="story-card"><h2>О Луми</h2><p>{profile.bio}</p></article>
              <article className="story-card"><h2>Характер и интересы</h2><p>{profile.traits}. Любит {profile.interests}.</p></article>
              <article className="story-card"><h2>Друзья</h2><p>{profile.friends}</p></article>
              <article className="story-card"><h2>Настроение и почему оно меняется</h2><p>Сейчас {profile.mood}/100 — {profile.mood_label}. {profile.mood_reason}. Настроение временное и со временем возвращается к спокойному.</p></article>
              <h2 className="subheading">Последние перемены настроения</h2>
              {moodHistory.slice(0, 8).map((item, index) => <div className="history-row" key={`${item.created_at}-${index}`}><span>{item.value}/100</span><p>{item.reason}</p></div>)}
            </>}
            {section === 'news' && <>
              <div className="section-heading"><span><AppIcon name="sun" /></span><div><h1>Интересное вокруг</h1><p>Новости науки и природы из настоящих источников</p></div></div>
              <button className="soft-action" onClick={() => void doRefreshNews()} disabled={refreshing}>{refreshing ? 'Проверяю…' : 'Обновить ленту'}</button>
              {newsStatus && <p className="news-status" role="status">{newsStatus}</p>}
              {news.map((item) => <article className="news-card" key={item.id}><div className="news-source">{item.source} · {item.published_at ? new Date(item.published_at).toLocaleDateString('ru-RU') : 'дата не указана'}</div><h2>{item.title}</h2><p>{item.summary || 'Откройте источник, чтобы прочитать материал.'}</p><a href={item.url} target="_blank" rel="noreferrer">Перейти к источнику <AppIcon name="external" /></a><button className="discuss-button" onClick={() => { setNewsContext(item); setSection('chat') }}>Обсудить с Луми</button></article>)}
              {!news.length && !panelError && !newsStatus && <p className="empty-state">Пока нет загруженных новостей. Нажмите «Обновить ленту».</p>}
            </>}
            {section === 'memory' && <>
              <div className="section-heading"><span><AppIcon name="heart" /></span><div><h1>Что Луми запомнил</h1><p>Важные факты, которые помогают продолжить разговор</p></div></div>
              <button className="clear-data-button memory-clear-button" onClick={() => void clearMemories()} disabled={!memories.length}>Очистить память полностью</button>
              {memories.map((item) => <article className="memory-card" key={item.id}><span className="memory-category">{item.category === 'event' ? 'Событие' : item.category === 'interest' ? 'Интерес' : 'Факт'}</span><p>{item.fact}</p><button onClick={() => void removeMemory(item.id)} aria-label="Удалить воспоминание"><AppIcon name="close" /></button></article>)}
              {!memories.length && !panelError && <p className="empty-state">Пока нет воспоминаний. Расскажи Луми о своих интересах.</p>}
            </>}
            {section === 'settings' && <>
              <div className="section-heading"><span><AppIcon name="settings" /></span><div><h1>Как общается Луми</h1><p>Настройки меняются только в заданных пределах</p></div></div>
              {adaptation && (Object.entries(adaptation) as Array<[AdaptationKey, { value: number; reason: string }]>).map(([key, item]) => {
                const labels: Record<AdaptationKey, string> = { brevity: 'Краткость ответов', initiative: 'Инициативность', curiosity: 'Любопытство к темам' }
                return <label className="setting-card" key={key}><span>{labels[key]}</span><output>{Math.round(item.value * 100)}%</output><input type="range" min="0" max="100" value={Math.round(item.value * 100)} onChange={(event) => void setPreference(key, Number(event.target.value) / 100)} /><small>{item.reason}</small></label>
              })}
              <button className="soft-action" onClick={() => void resetPreferences()}>Сбросить настройки общения</button>
              {overview && <div className="diagnostic-card"><h2>Подключение и расход AI</h2><p>Ответы создаёт модель {overview.model}.</p><p>Сообщения: {overview.message_count ?? '—'} · Воспоминания: {overview.memory_count}</p><p>Расход AI: {overview.estimated_spend_rub} ₽ из лимита {overview.budget_rub} ₽</p><p>Настроение Луми: {overview.mood}/100</p></div>}
              <p className="safety-note">Луми — вымышленный ИИ-персонаж, а не психологический помощник. Не делись секретами и личными данными.</p>
              <button className="clear-data-button" onClick={async () => {
                if (!window.confirm('Удалить историю переписки, память, события и настройки общения?')) return
                await api('/data', { method: 'DELETE' })
                setMemories([])
                setEvents([])
                setPanelError('Личные данные очищены. История расхода AI сохранена для контроля бюджета.')
              }}>Очистить мои данные</button>
            </>}
            {panelError && <p className="error-note" role="alert">{panelError}</p>}
          </section>}
        </div>
      </main>
      <footer className="app-footer"><span>Луми — вымышленный ИИ-персонаж из Петрозаводска, Карелия</span><span>Сделано с теплом <b><AppIcon name="flower" /></b></span></footer>
    </div>
  )
}
