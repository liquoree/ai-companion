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
