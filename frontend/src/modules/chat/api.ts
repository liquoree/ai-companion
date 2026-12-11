import { api } from '../../shared/api'
import type { ChatMessage, SendResult } from './types'

export const loadMessages = () => api<ChatMessage[]>('/chat/messages')

export const sendMessage = (content: string, newsId?: number) =>
  api<SendResult>('/chat/messages', { method: 'POST', body: JSON.stringify({ content, news_id: newsId }) })

export const loadNewMessages = (afterId: number) =>
  api<ChatMessage[]>(`/chat/messages?after_id=${afterId}`)
