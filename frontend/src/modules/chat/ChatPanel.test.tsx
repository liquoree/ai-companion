import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ChatPanel } from './ChatPanel'

const firstChat = { id: 1, day: '2026-12-11', created_at: '2026-12-11T09:00:00+03:00', updated_at: '2026-12-11T09:00:00+03:00', message_count: 0 }
const secondChat = { id: 2, day: '2026-12-11', created_at: '2026-12-11T10:00:00+03:00', updated_at: '2026-12-11T10:00:00+03:00', message_count: 2 }

function jsonResponse(body: unknown) {
  return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
}

function emptyMessagePage() { return jsonResponse({ items: [], has_more: false }) }

describe('chat message flow and archive', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it('sends a message into the selected chat and displays the saved reply', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (init?.method === 'POST') return jsonResponse({
        user_message: { id: 1, role: 'user', content: 'Привет!', kind: 'chat', status: 'complete', created_at: null },
        reply: { id: 2, role: 'assistant', content: 'Привет, я Луми!', kind: 'chat', status: 'complete', created_at: null },
        mood: 62, mood_reason: 'Разговор', demo_mode: true, estimated_spend_rub: 0,
      })
      if (url === '/api/chats/current') return jsonResponse(firstChat)
      if (url.includes('/messages')) return emptyMessagePage()
      return jsonResponse({ days: [] })
    })
    vi.stubGlobal('fetch', fetchMock)
    const onMoodChange = vi.fn()
    render(<ChatPanel onMoodChange={onMoodChange} demoMode newsContext={null} onNewsContextUsed={vi.fn()} />)

    fireEvent.change(screen.getByLabelText('Сообщение Луми'), { target: { value: 'Привет!' } })
    await waitFor(() => expect(screen.getByLabelText('Отправить сообщение')).toBeEnabled())
    expect(screen.getByLabelText('Отправить сообщение').querySelector('svg')).toBeInTheDocument()
    fireEvent.click(screen.getByLabelText('Отправить сообщение'))

    await waitFor(() => expect(screen.getByText('Привет, я Луми!')).toBeInTheDocument())
    expect(fetchMock).toHaveBeenCalledWith('/api/chats/1/messages', expect.objectContaining({ method: 'POST' }))
    expect(onMoodChange).toHaveBeenCalledWith(62)
  })

  it('shows the sent message while the assistant response is still generating', async () => {
    let finishPost: ((response: Response) => void) | undefined
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const url = String(input)
      if (init?.method === 'POST') return new Promise((resolve) => { finishPost = resolve })
      if (url === '/api/chats/current') return Promise.resolve(jsonResponse(firstChat))
      if (url.includes('/messages')) return Promise.resolve(emptyMessagePage())
      return Promise.resolve(jsonResponse({ days: [] }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<ChatPanel onMoodChange={vi.fn()} demoMode={false} newsContext={null} onNewsContextUsed={vi.fn()} />)

    fireEvent.change(screen.getByLabelText('Сообщение Луми'), { target: { value: 'Скажи, чем ты занимаешься?' } })
    await waitFor(() => expect(screen.getByLabelText('Отправить сообщение')).toBeEnabled())
    fireEvent.click(screen.getByLabelText('Отправить сообщение'))

    expect(screen.getByText('Скажи, чем ты занимаешься?')).toBeInTheDocument()
    expect(screen.getByText(/Луми подбирает слова/)).toBeInTheDocument()
    expect(screen.queryByText('Ответ уже готов')).not.toBeInTheDocument()

    await act(async () => {
      finishPost?.(jsonResponse({
        user_message: { id: 1, role: 'user', content: 'Скажи, чем ты занимаешься?', kind: 'chat', status: 'complete', created_at: null },
        reply: { id: 2, role: 'assistant', content: 'Ответ уже готов', kind: 'chat', status: 'complete', created_at: null },
        mood: 60, mood_reason: 'Разговор', demo_mode: true, estimated_spend_rub: 0,
      }))
    })

    await waitFor(() => expect(screen.getByText('Ответ уже готов')).toBeInTheDocument())
    expect(screen.getAllByText('Скажи, чем ты занимаешься?')).toHaveLength(1)
  })

  it('opens chats for a calendar day and keeps multiple conversations separate', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url === '/api/chats/current') return jsonResponse(firstChat)
      if (url.includes('/api/chats/calendar')) return jsonResponse({ year: 2026, month: 12, days: [{ day: '2026-12-10', chat_count: 2 }] })
      if (url.includes('/api/chats/day/2026-12-10')) return jsonResponse([
        { ...secondChat, id: 3, day: '2026-12-10', created_at: '2026-12-10T18:00:00+03:00' },
        { ...secondChat, day: '2026-12-10', created_at: '2026-12-10T14:00:00+03:00' },
      ])
      if (url.includes('/messages')) return emptyMessagePage()
      return jsonResponse({ days: [] })
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<ChatPanel onMoodChange={vi.fn()} demoMode newsContext={null} onNewsContextUsed={vi.fn()} />)

    fireEvent.click(await screen.findByRole('tab', { name: 'Прошлые дни' }))
    fireEvent.click(await screen.findByRole('gridcell', { name: /10 декабря 2026/ }))

    expect(await screen.findByRole('button', { name: /Чат 2/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Чат 1/ })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Чат 2/ }))
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/chats/3/messages?limit=50', expect.anything()))
  })
})
