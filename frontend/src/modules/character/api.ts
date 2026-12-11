import { api } from '../../shared/api'
import type { CharacterProfile, LifeEvent } from './types'

export const loadCharacter = () => api<CharacterProfile>('/character')
export const loadLifeEvents = () => api<LifeEvent[]>('/life-events')
export const loadMoodHistory = () => api<Array<{ value: number; reason: string; created_at: string | null }>>('/character/mood-history')
