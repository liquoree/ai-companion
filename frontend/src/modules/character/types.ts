export type MoodState = 'joy' | 'surprise' | 'sleepy' | 'calm'

export interface CharacterProfile {
  id: number
  name: string
  species: string
  city: string
  region: string
  bio: string
  traits: string
  interests: string
  friends: string
  activity: string
  mood: number
  mood_label: string
  mood_reason: string
}

export interface LifeEvent {
  id: number
  title: string
  detail: string
  event_date: string
  status: string
}
