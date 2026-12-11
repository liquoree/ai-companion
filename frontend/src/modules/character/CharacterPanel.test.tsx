import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CharacterPanel } from './CharacterPanel'

vi.mock('./api', () => ({
  loadCharacter: vi.fn().mockResolvedValue({
    id: 1, name: 'Луми', species: 'Лисёнок', city: 'Петрозаводск', region: 'Карелия',
    bio: '', traits: '', interests: '', friends: '', activity: 'гуляет по лесным тропам',
    mood: 60, mood_label: 'спокойное', mood_reason: 'Хороший день',
  }),
}))
vi.mock('./FoxScene', () => ({ FoxScene: () => <div data-testid="fox-scene" /> }))

describe('character animation controls', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('pauses automatic animation for a chosen emotion and resumes it with Auto', () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 200 })))
    const { container } = render(<CharacterPanel />)
    expect(container.querySelectorAll('.animation-button svg')).toHaveLength(5)

    const autoButton = screen.getByRole('button', { name: 'Включить автоматическую смену эмоций' })
    const joyButton = screen.getByRole('button', { name: /Радость/ })
    expect(autoButton).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(joyButton)
    expect(autoButton).toHaveAttribute('aria-pressed', 'false')
    fireEvent.click(autoButton)
    expect(autoButton).toHaveAttribute('aria-pressed', 'true')
  })
})
