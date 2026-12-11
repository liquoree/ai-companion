import { api } from '../../shared/api'

export interface NewsItem {
  id: number
  title: string
  summary: string
  url: string
  source: string
  published_at: string | null
  fetched_at: string | null
}

export const loadNews = () => api<{ items: NewsItem[]; source_available: boolean }>('/news')
export const refreshNews = () => api<{ updated: number; items: NewsItem[]; message: string }>('/news/refresh', { method: 'POST' })
