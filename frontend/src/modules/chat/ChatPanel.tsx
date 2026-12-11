import { FormEvent, useEffect, useRef, useState } from 'react'
import { loadMessages, loadNewMessages, sendMessage } from './api'
import type { ChatMessage } from './types'
import type { NewsItem } from '../news/api'

interface Props {
  onMoodChange: (mood: number) => void
  demoMode: boolean
  newsContext: NewsItem | null
  onNewsContextUsed: () => void
}

export function ChatPanel({ onMoodChange, demoMode, newsContext, onNewsContextUsed }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const bottom = useRef<HTMLDivElement>(null)
  const lastId = useRef(0)

  useEffect(() => {
    loadMessages().then((items) => {
      setMessages(items)
      lastId.current = items.at(-1)?.id ?? 0
    }).catch(() => setError('Не удалось загрузить переписку. Убедитесь, что backend запущен.'))
    const poll = window.setInterval(() => {
      loadNewMessages(lastId.current).then((items) => {
        if (items.length) {
          setMessages((current) => [...current, ...items])
          lastId.current = Math.max(lastId.current, ...items.map((item) => item.id))
        }
      }).catch(() => undefined)
    }, 5000)
    return () => window.clearInterval(poll)
  }, [])

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  async function submit(event: FormEvent) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || busy) return
    setDraft('')
    setError('')
    setBusy(true)
    try {
      const result = await sendMessage(content, newsContext?.id)
      setMessages((current) => [...current, result.user_message, result.reply])
      lastId.current = result.reply.id
      onMoodChange(result.mood)
      onNewsContextUsed()
    } catch (reason) {
      setDraft(content)
      setError(reason instanceof Error ? reason.message : 'Ответ не пришёл. Попробуйте ещё раз.')
    } finally { setBusy(false) }
  }

  return (
    <section className="chat-panel" aria-label="Переписка с Луми">
      <header className="chat-header">
        <div className="chat-avatar">Л</div>
        <div><h1>Поболтаем?</h1><p>Луми рядом и с удовольствием тебя слушает</p></div>
        <span className="online-dot" title="Луми на связи" />
      </header>
      {demoMode && <div className="demo-banner">Демо-режим · ответы без подключения AI-модели</div>}
      {newsContext && <div className="news-context-pill">Обсуждаем новость: {newsContext.title}<button type="button" onClick={onNewsContextUsed} aria-label="Убрать новость из контекста">×</button></div>}
      <div className="messages" aria-live="polite">
        {messages.length === 0 && !error && (
          <div className="welcome-card"><span className="welcome-icon">☀</span><p>Привет! Я Луми. Сегодня я нашёл кое-что интересное на лесной тропинке…</p><small>Личные истории Луми вымышлены</small></div>
        )}
        {messages.map((message) => (
          <article key={message.id} className={`message ${message.role === 'user' ? 'from-user' : 'from-lumi'}`}>
            {message.role === 'assistant' && <span className="message-avatar">Л</span>}
            <div className="message-bubble">
              {message.kind === 'proactive' && <span className="message-kind">Луми написал сам</span>}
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
        <button type="submit" disabled={!draft.trim() || busy} aria-label="Отправить сообщение">↑</button>
      </form>
      <div className="composer-hint">Enter — отправить · Shift + Enter — новая строка</div>
    </section>
  )
}
