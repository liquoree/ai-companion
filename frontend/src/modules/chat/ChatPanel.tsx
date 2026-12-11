import { FormEvent, TouchEvent, useEffect, useMemo, useRef, useState } from 'react'
import {
  createConversation,
  loadConversationDates,
  loadConversationsForDay,
  loadCurrentConversation,
  loadMessages,
  loadNewMessages,
  loadOlderMessages,
  sendMessage,
} from './api'
import { mergeChatMessages } from './messages'
import type { ChatDateEntry, ChatMessage, ConversationSummary } from './types'
import type { NewsItem } from '../news/api'
import { AppIcon } from '../../shared/AppIcon'

interface Props {
  onMoodChange: (mood: number) => void
  demoMode: boolean
  newsContext: NewsItem | null
  onNewsContextUsed: () => void
}

type ArchiveView = 'chat' | 'calendar' | 'day'

function dateKey(year: number, month: number, day: number) {
  return `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`
}

function formatDay(value: string) {
  const [year, month, day] = value.split('-').map(Number)
  return new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })
    .format(new Date(year, month - 1, day))
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}

function PlusIcon() {
  return <svg aria-hidden="true" viewBox="0 0 20 20"><path d="M10 4v12M4 10h12" /></svg>
}

function BackIcon() {
  return <svg aria-hidden="true" viewBox="0 0 20 20"><path d="m12.5 4.5-5.5 5.5 5.5 5.5M7.5 10H17" /></svg>
}

export function ChatPanel({ onMoodChange, demoMode, newsContext, onNewsContextUsed }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [loadingChat, setLoadingChat] = useState(true)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [hasOlderMessages, setHasOlderMessages] = useState(false)
  const [error, setError] = useState('')
  const [conversation, setConversation] = useState<ConversationSummary | null>(null)
  const [archiveView, setArchiveView] = useState<ArchiveView>('chat')
  const [calendarMonth, setCalendarMonth] = useState(() => {
    const now = new Date()
    return new Date(now.getFullYear(), now.getMonth(), 1)
  })
  const [calendarDays, setCalendarDays] = useState<ChatDateEntry[]>([])
  const [selectedDay, setSelectedDay] = useState<string | null>(null)
  const [dayConversations, setDayConversations] = useState<ConversationSummary[]>([])
  const [loadingDay, setLoadingDay] = useState(false)
  const bottom = useRef<HTMLDivElement>(null)
  const lastId = useRef(0)
  const polling = useRef(false)
  const pendingSubmission = useRef<{ id: number; content: string } | null>(null)
  const touchStartX = useRef<number | null>(null)

  useEffect(() => {
    let active = true
    loadCurrentConversation().then((item) => {
      if (active) setConversation(item)
    }).catch(() => {
      if (active) setError('Не удалось открыть переписку. Убедитесь, что backend запущен.')
    }).finally(() => { if (active) setLoadingChat(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!conversation || archiveView !== 'chat') return
    let active = true
    lastId.current = 0
    polling.current = false
    setMessages([])
    setHasOlderMessages(false)
    setLoadingChat(true)
    loadMessages(conversation.id).then((page) => {
      if (!active) return
      setMessages((current) => mergeChatMessages(current, page.items))
      lastId.current = page.items.at(-1)?.id ?? 0
      setHasOlderMessages(page.has_more)
    }).catch(() => {
      if (active) setError('Не удалось загрузить сообщения этого чата.')
    }).finally(() => { if (active) setLoadingChat(false) })

    const poll = window.setInterval(async () => {
      if (polling.current) return
      polling.current = true
      try {
        const page = await loadNewMessages(conversation.id, lastId.current)
        if (active && page.items.length) {
          const pending = pendingSubmission.current
          const visibleItems = pending
            ? page.items.filter((item) => item.role !== 'user' || item.content !== pending.content)
            : page.items
          setMessages((current) => mergeChatMessages(current, visibleItems))
          lastId.current = Math.max(lastId.current, ...page.items.map((item) => item.id))
        }
      } catch {
        // A temporary connection error should not interrupt the conversation.
      } finally {
        if (active) polling.current = false
      }
    }, 5000)
    return () => { active = false; window.clearInterval(poll) }
  }, [archiveView, conversation?.id])

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  useEffect(() => {
    if (archiveView !== 'calendar') return
    loadConversationDates(calendarMonth.getFullYear(), calendarMonth.getMonth() + 1)
      .then((result) => setCalendarDays(result.days))
      .catch(() => setError('Не удалось загрузить календарь чатов.'))
  }, [archiveView, calendarMonth])

  const chatCountByDay = useMemo(() => new Map(calendarDays.map((item) => [item.day, item.chat_count])), [calendarDays])

  async function openDay(day: string) {
    setSelectedDay(day)
    setLoadingDay(true)
    setArchiveView('day')
    try { setDayConversations(await loadConversationsForDay(day)) }
    catch { setError('Не удалось открыть чаты за этот день.') }
    finally { setLoadingDay(false) }
  }

  async function startNewChat() {
    if (busy) return
    setError('')
    try {
      const item = await createConversation()
      setMessages([])
      setConversation(item)
      setArchiveView('chat')
      setDraft('')
      setSelectedDay(null)
      onNewsContextUsed()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Не удалось создать новый чат.')
    }
  }

  async function openConversation(item: ConversationSummary) {
    setMessages([])
    setConversation(item)
    setArchiveView('chat')
    setDraft('')
    setError('')
  }

  async function loadOlder() {
    if (!conversation || !messages.length || loadingOlder) return
    setLoadingOlder(true)
    try {
      const page = await loadOlderMessages(conversation.id, messages[0].id)
      setMessages((current) => mergeChatMessages(page.items, current))
      setHasOlderMessages(page.has_more)
    } catch { setError('Не удалось загрузить предыдущие сообщения.') }
    finally { setLoadingOlder(false) }
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || busy || !conversation) return
    const optimisticId = -Date.now()
    pendingSubmission.current = { id: optimisticId, content }
    const optimisticMessage: ChatMessage = {
      id: optimisticId, role: 'user', content, kind: 'chat', status: 'pending', created_at: new Date().toISOString(),
    }
    setMessages((current) => mergeChatMessages(current, [optimisticMessage]))
    setDraft('')
    setError('')
    setBusy(true)
    try {
      const result = await sendMessage(conversation.id, content, newsContext?.id)
      const sentMessages = [result.user_message, result.reply]
      pendingSubmission.current = null
      setMessages((current) => mergeChatMessages(current.filter((message) => message.id !== optimisticId), sentMessages))
      lastId.current = Math.max(lastId.current, result.reply.id)
      setConversation((current) => current && current.id === conversation.id
        ? { ...current, updated_at: result.reply.created_at ?? current.updated_at, message_count: current.message_count + 2 }
        : current)
      onMoodChange(result.mood)
      onNewsContextUsed()
    } catch (reason) {
      pendingSubmission.current = null
      setMessages((current) => current.filter((message) => message.id !== optimisticId))
      setDraft(content)
      setError(reason instanceof Error ? reason.message : 'Ответ не пришёл. Попробуйте ещё раз.')
    } finally { setBusy(false) }
  }

  function onTouchStart(event: TouchEvent<HTMLDivElement>) {
    touchStartX.current = event.touches[0]?.clientX ?? null
  }

  function onTouchEnd(event: TouchEvent<HTMLDivElement>) {
    if (touchStartX.current === null) return
    const distance = event.changedTouches[0].clientX - touchStartX.current
    touchStartX.current = null
    if (archiveView === 'day' && distance > 70) setArchiveView('calendar')
    if (archiveView === 'calendar' && distance < -70) {
      const latestDay = [...calendarDays].sort((a, b) => b.day.localeCompare(a.day))[0]
      if (latestDay) void openDay(latestDay.day)
    }
  }

  const firstWeekday = (calendarMonth.getDay() + 6) % 7
  const daysInMonth = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth() + 1, 0).getDate()
  const today = new Date()
  const todayKey = dateKey(today.getFullYear(), today.getMonth(), today.getDate())
  const weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

  return (
    <section className="chat-panel" aria-label="Переписка с Луми">
      <header className="chat-header">
        <div className="chat-heading">
          <div className="chat-avatar">Л</div>
          <div>
            <h1>{archiveView === 'chat' ? 'Поболтаем?' : archiveView === 'calendar' ? 'Прошлые чаты' : selectedDay ? formatDay(selectedDay) : 'Прошлые чаты'}</h1>
            <p>{archiveView === 'chat' ? 'Луми рядом и с удовольствием тебя слушает' : 'Все разговоры остаются в архиве'}</p>
          </div>
          <span className="online-dot" title="Луми на связи" />
        </div>
        <div className="chat-controls">
          <div className="chat-tabs" role="tablist" aria-label="Раздел переписки">
            <button type="button" role="tab" aria-selected={archiveView === 'chat'} className={archiveView === 'chat' ? 'active' : ''}
              onClick={() => setArchiveView('chat')}>Общение</button>
            <button type="button" role="tab" aria-selected={archiveView !== 'chat'} className={archiveView !== 'chat' ? 'active' : ''}
              onClick={() => setArchiveView('calendar')}>Прошлые дни</button>
          </div>
          <button type="button" className="new-chat-button" onClick={() => void startNewChat()} disabled={busy}>
            <PlusIcon />Новый чат
          </button>
        </div>
      </header>

      {archiveView === 'chat' ? <>
        {demoMode && <div className="demo-banner">Демо-режим · ответы без подключения AI-модели</div>}
        {newsContext && <div className="news-context-pill">Обсуждаем новость: {newsContext.title}<button type="button" onClick={onNewsContextUsed} aria-label="Убрать новость из контекста"><AppIcon name="close" /></button></div>}
        <div className="messages" aria-live="polite">
          {hasOlderMessages && <button className="load-older-button" type="button" onClick={() => void loadOlder()} disabled={loadingOlder}>
            {loadingOlder ? 'Загружаю…' : 'Показать предыдущие сообщения'}
          </button>}
          {loadingChat && messages.length === 0 && <p className="empty-state">Открываю переписку…</p>}
          {!loadingChat && messages.length === 0 && !error && (
            <div className="welcome-card"><span className="welcome-icon">☀</span><p>Привет! Я Луми. Сегодня я нашёл кое-что интересное на лесной тропинке…</p><small>Личные истории Луми вымышлены</small></div>
          )}
          {messages.map((message) => (
            <article key={message.id} className={`message ${message.role === 'user' ? 'from-user' : 'from-lumi'}`}>
              {message.role === 'assistant' && <span className="message-avatar">Л</span>}
              <div className="message-bubble">
                {message.kind === 'proactive' && <span className="message-kind">Луми написал тебе</span>}
                <p>{message.content}</p>
              </div>
              {message.role === 'user' && <span className="message-avatar user-avatar">Я</span>}
            </article>
          ))}
          {busy && <div className="typing"><span /><span /><span /> Луми подбирает слова</div>}
          {error && <div className="error-note" role="alert">{error}</div>}
          <div ref={bottom} />
        </div>
        <form className="composer" onSubmit={submit}>
          <textarea value={draft} maxLength={2000} rows={1} aria-label="Сообщение Луми"
            placeholder="Напиши Луми что-нибудь…" onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} />
          <button type="submit" disabled={!draft.trim() || busy || !conversation} aria-label="Отправить сообщение"><AppIcon name="send" /></button>
        </form>
        <div className="composer-hint">Enter — отправить · Shift + Enter — новая строка</div>
      </> : <div className={`chat-archive-view ${archiveView === 'day' ? 'show-day' : ''}`} onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
        {archiveView === 'calendar' ? <div className="calendar-screen">
          <div className="calendar-heading">
            <div><h2>Прошедшие дни</h2><p>Выбери дату, чтобы открыть разговоры</p></div>
            <div className="calendar-month-controls">
              <button type="button" aria-label="Предыдущий месяц" onClick={() => setCalendarMonth((month) => new Date(month.getFullYear(), month.getMonth() - 1, 1))}><BackIcon /></button>
              <button type="button" aria-label="Следующий месяц" onClick={() => setCalendarMonth((month) => new Date(month.getFullYear(), month.getMonth() + 1, 1))}><BackIcon /></button>
            </div>
          </div>
          <h3 className="calendar-month-title">{new Intl.DateTimeFormat('ru-RU', { month: 'long', year: 'numeric' }).format(calendarMonth)}</h3>
          <div className="calendar-grid" role="grid" aria-label="Календарь прошлых чатов">
            {weekdays.map((weekday) => <span className="calendar-weekday" key={weekday} role="columnheader">{weekday}</span>)}
            {Array.from({ length: firstWeekday }, (_, index) => <span aria-hidden="true" className="calendar-empty" key={`empty-${index}`} />)}
            {Array.from({ length: daysInMonth }, (_, index) => {
              const day = index + 1
              const key = dateKey(calendarMonth.getFullYear(), calendarMonth.getMonth(), day)
              const count = chatCountByDay.get(key) ?? 0
              const isFuture = key > todayKey
              return <button key={key} type="button" role="gridcell" className={`calendar-day ${count ? 'has-chats' : ''} ${selectedDay === key ? 'selected' : ''} ${key === todayKey ? 'today' : ''}`}
                disabled={!count || isFuture} aria-label={`${formatDay(key)}${count ? `, чатов: ${count}` : ', чатов нет'}`} onClick={() => void openDay(key)}>
                <span>{day}</span>{count > 0 && <i aria-hidden="true" />}
              </button>
            })}
          </div>
          <p className="calendar-note"><span /> День, в котором есть чаты</p>
          {calendarDays.length === 0 && <p className="empty-state">В этом месяце пока нет сохранённых чатов.</p>}
        </div> : <div className="day-chat-list">
          <button className="archive-back-button" type="button" onClick={() => setArchiveView('calendar')}><BackIcon />К календарю</button>
          <h2>{selectedDay ? formatDay(selectedDay) : 'Прошлые чаты'}</h2>
          <p>Выбери переписку, чтобы продолжить её</p>
          {loadingDay && <p className="empty-state">Загружаю чаты…</p>}
          {!loadingDay && dayConversations.map((item, index) => (
            <button type="button" className="archived-chat-card" key={item.id} onClick={() => void openConversation(item)}>
              <span className="archived-chat-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 5.5v15M8 7h8M8 10h7" /></svg></span>
              <span className="archived-chat-copy"><strong>Чат {dayConversations.length - index}</strong><small>{item.message_count} сообщений</small></span>
              <time>{formatTime(item.created_at)}</time>
              <span className="archived-chat-chevron" aria-hidden="true">›</span>
            </button>
          ))}
          {!loadingDay && dayConversations.length === 0 && <p className="empty-state">На этот день чатов нет.</p>}
          <div className="swipe-tip">На телефоне можно провести вправо, чтобы вернуться к календарю</div>
        </div>}
      </div>}
    </section>
  )
}
