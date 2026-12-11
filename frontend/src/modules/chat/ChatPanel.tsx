import { FormEvent, useEffect, useRef, useState } from 'react'
import { loadMessages, loadNewMessages, sendMessage } from './api'
import { mergeChatMessages } from './messages'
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
  const polling = useRef(false)
  const pendingSubmission = useRef<{ id: number; content: string } | null>(null)

  useEffect(() => {
    loadMessages().then((items) => {
      setMessages((current) => mergeChatMessages(current, items))
      lastId.current = Math.max(lastId.current, items.at(-1)?.id ?? 0)
    }).catch(() => setError('Не удалось загрузить переписку. Убедитесь, что backend запущен.'))
    const poll = window.setInterval(async () => {
      if (polling.current) return
      polling.current = true
      try {
        const items = await loadNewMessages(lastId.current)
        if (items.length) {
          const pending = pendingSubmission.current
          const visibleItems = pending
            ? items.filter((item) => item.role !== 'user' || item.content !== pending.content)
            : items
          setMessages((current) => mergeChatMessages(current, visibleItems))
          lastId.current = Math.max(lastId.current, ...items.map((item) => item.id))
        }
      } catch {
        // A temporary network error should not interrupt the conversation.
      } finally {
        polling.current = false
      }
    }, 5000)
    return () => window.clearInterval(poll)
  }, [])

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  async function submit(event: FormEvent) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || busy) return
    const optimisticId = -Date.now()
    pendingSubmission.current = { id: optimisticId, content }
    const optimisticMessage: ChatMessage = {
      id: optimisticId,
      role: 'user',
      content,
      kind: 'chat',
      status: 'pending',
      created_at: new Date().toISOString(),
    }
    setMessages((current) => mergeChatMessages(current, [optimisticMessage]))
    setDraft('')
    setError('')
    setBusy(true)
    try {
      const result = await sendMessage(content, newsContext?.id)
      const sentMessages = [result.user_message, result.reply]
      pendingSubmission.current = null
      setMessages((current) => mergeChatMessages(current.filter((message) => message.id !== optimisticId), sentMessages))
      lastId.current = Math.max(lastId.current, result.reply.id)
      onMoodChange(result.mood)
      onNewsContextUsed()
    } catch (reason) {
      pendingSubmission.current = null
      setMessages((current) => current.filter((message) => message.id !== optimisticId))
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
        <button type="submit" disabled={!draft.trim() || busy} aria-label="Отправить сообщение">↑</button>
      </form>
      <div className="composer-hint">Enter — отправить · Shift + Enter — новая строка</div>
    </section>
  )
}
