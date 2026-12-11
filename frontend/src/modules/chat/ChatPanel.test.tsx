import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ChatPanel } from './ChatPanel'

describe('chat message flow', () => {
  afterEach(() => vi.unstubAllGlobals())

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
})
