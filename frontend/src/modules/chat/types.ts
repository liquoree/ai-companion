export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  kind: 'chat' | 'proactive'
  status: 'pending' | 'failed' | 'complete'
  created_at: string | null
}

export interface SendResult {
  user_message: ChatMessage
  reply: ChatMessage
  mood: number
  mood_reason: string
  demo_mode: boolean
  estimated_spend_rub: number
}

export interface ConversationSummary {
  id: number
  day: string
  created_at: string
  updated_at: string
  message_count: number
}

export interface MessagePage {
  items: ChatMessage[]
  has_more: boolean
}

export interface ChatDateEntry {
  day: string
  chat_count: number
}
