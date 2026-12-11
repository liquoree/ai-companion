import { api } from '../../shared/api'
import type { ChatDateEntry, ConversationSummary, MessagePage, SendResult } from './types'

export const loadCurrentConversation = () => api<ConversationSummary>('/chats/current')

export const createConversation = () => api<ConversationSummary>('/chats', { method: 'POST' })

export const loadConversationDates = (year: number, month: number) =>
  api<{ year: number; month: number; days: ChatDateEntry[] }>(`/chats/calendar?year=${year}&month=${month}`)

export const loadConversationsForDay = (day: string) =>
  api<ConversationSummary[]>(`/chats/day/${day}`)

export const loadMessages = (conversationId: number) =>
  api<MessagePage>(`/chats/${conversationId}/messages?limit=50`)

export const sendMessage = (conversationId: number, content: string, newsId?: number) =>
  api<SendResult>(`/chats/${conversationId}/messages`, { method: 'POST', body: JSON.stringify({ content, news_id: newsId }) })

export const loadNewMessages = (conversationId: number, afterId: number) =>
  api<MessagePage>(`/chats/${conversationId}/messages?after_id=${afterId}&limit=100`)

export const loadOlderMessages = (conversationId: number, beforeId: number) =>
  api<MessagePage>(`/chats/${conversationId}/messages?before_id=${beforeId}&limit=50`)
