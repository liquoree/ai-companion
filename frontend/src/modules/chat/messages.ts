import type { ChatMessage } from './types'

export function mergeChatMessages(current: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const messagesById = new Map(current.map((message) => [message.id, message]))
  for (const message of incoming) {
    const previous = messagesById.get(message.id)
    // Keep a final POST response if an older poll response arrives afterwards.
    messagesById.set(message.id, previous?.status === 'complete' && message.status !== 'complete'
      ? previous
      : message)
  }
  return [...messagesById.values()].sort((left, right) => {
    if (left.id < 0 && right.id >= 0) return 1
    if (right.id < 0 && left.id >= 0) return -1
    return left.id - right.id
  })
}
