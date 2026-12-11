import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ChatPanel } from './ChatPanel'

describe('chat message flow', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it('sends a message through the backend and displays the saved reply', async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') {
        return new Response(JSON.stringify({
          user_message: { id: 1, role: 'user', content: 'Привет!', kind: 'chat', status: 'complete', created_at: null },
          reply: { id: 2, role: 'assistant', content: 'Привет, я Луми!', kind: 'chat', status: 'complete', created_at: null },
          mood: 62, mood_reason: 'Разговор', demo_mode: true, estimated_spend_rub: 0,
        }), { status: 200, headers: { 'Content-Type': 'application/json' } })
      }
      return new Response(JSON.stringify([]), { status: 200, headers: { 'Content-Type': 'application/json' } })
    })
    vi.stubGlobal('fetch', fetchMock)
    const onMoodChange = vi.fn()
    render(<ChatPanel onMoodChange={onMoodChange} demoMode newsContext={null} onNewsContextUsed={vi.fn()} />)

    fireEvent.change(screen.getByLabelText('Сообщение Луми'), { target: { value: 'Привет!' } })
    fireEvent.click(screen.getByLabelText('Отправить сообщение'))

    await waitFor(() => expect(screen.getByText('Привет, я Луми!')).toBeInTheDocument())
    expect(fetchMock).toHaveBeenCalledWith('/api/chat/messages', expect.objectContaining({ method: 'POST' }))
    expect(onMoodChange).toHaveBeenCalledWith(62)
  })

  it('shows the sent message while the assistant response is still generating', async () => {
    let finishPost: ((response: Response) => void) | undefined
    const fetchMock = vi.fn((_input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      if (init?.method === 'POST') {
        return new Promise((resolve) => { finishPost = resolve })
      }
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }))
    })
    vi.stubGlobal('fetch', fetchMock)
    render(<ChatPanel onMoodChange={vi.fn()} demoMode={false} newsContext={null} onNewsContextUsed={vi.fn()} />)

    fireEvent.change(screen.getByLabelText('Сообщение Луми'), { target: { value: 'Скажи, чем ты занимаешься?' } })
    fireEvent.click(screen.getByLabelText('Отправить сообщение'))

    expect(screen.getByText('Скажи, чем ты занимаешься?')).toBeInTheDocument()
    expect(screen.getByText(/Луми подбирает слова/)).toBeInTheDocument()
    expect(screen.queryByText('Ответ уже готов')).not.toBeInTheDocument()

    await act(async () => {
      finishPost?.(new Response(JSON.stringify({
        user_message: { id: 1, role: 'user', content: 'Скажи, чем ты занимаешься?', kind: 'chat', status: 'complete', created_at: null },
        reply: { id: 2, role: 'assistant', content: 'Ответ уже готов', kind: 'chat', status: 'complete', created_at: null },
        mood: 60, mood_reason: 'Разговор', demo_mode: true, estimated_spend_rub: 0,
      }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    })

    await waitFor(() => expect(screen.getByText('Ответ уже готов')).toBeInTheDocument())
    expect(screen.getAllByText('Скажи, чем ты занимаешься?')).toHaveLength(1)
  })
})
