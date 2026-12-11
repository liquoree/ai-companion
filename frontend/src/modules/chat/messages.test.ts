import { describe, expect, it } from 'vitest'
import { mergeChatMessages } from './messages'
import type { ChatMessage } from './types'

const userMessage: ChatMessage = {
  id: 1, role: 'user', content: 'Привет', kind: 'chat', status: 'complete', created_at: null,
}
const lumiReply: ChatMessage = {
  id: 2, role: 'assistant', content: 'Привет!', kind: 'chat', status: 'complete', created_at: null,
}

describe('mergeChatMessages', () => {
  it('does not duplicate messages returned by an overlapping poll', () => {
    expect(mergeChatMessages([userMessage, lumiReply], [userMessage, lumiReply]))
      .toEqual([userMessage, lumiReply])
  })

  it('keeps the completed message if an older poll reports it as pending', () => {
    expect(mergeChatMessages([lumiReply], [{ ...lumiReply, status: 'pending' }]))
      .toEqual([lumiReply])
  })
})
