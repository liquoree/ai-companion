import { api } from '../../shared/api'

export type AdaptationKey = 'brevity' | 'initiative' | 'curiosity'
export type AdaptationState = Record<AdaptationKey, { value: number; reason: string }>

export const loadAdaptation = () => api<AdaptationState>('/adaptation')
export const updateAdaptation = (key: AdaptationKey, value: number, reason: string) =>
  api(`/adaptation/${key}`, { method: 'PATCH', body: JSON.stringify({ value, reason }) })
export const resetAdaptation = () => api<{ reset: boolean }>('/adaptation/reset', { method: 'POST' })
