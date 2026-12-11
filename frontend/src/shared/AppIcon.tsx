export type AppIconName =
  | 'chat' | 'fox' | 'book' | 'sparkles' | 'heart' | 'settings'
  | 'send' | 'joy' | 'surprise' | 'sleepy' | 'calm' | 'auto'
  | 'close' | 'sun' | 'external' | 'flower'

export function AppIcon({ name }: { name: AppIconName }) {
  return <svg className={`app-icon app-icon-${name}`} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    {name === 'chat' && <><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2 1-4.2A7.5 7.5 0 1 1 20 11.5Z" /><path d="M8 11h.01M12 11h.01M16 11h.01" /></>}
    {name === 'fox' && <><path d="m4 10 1.4-6L12 8l6.6-4L20 10a8 8 0 0 1-16 0Z" /><path d="M4.5 11.5 12 20l7.5-8.5M8 12h.01M16 12h.01" /><path d="m10.5 15 1.5 1 1.5-1" /></>}
    {name === 'book' && <><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22.5zM4 5.5v17" /><path d="M8 7h8M8 11h8M8 15h5" /></>}
    {name === 'sparkles' && <><path d="m12 3 1.5 5.5L19 10l-5.5 1.5L12 17l-1.5-5.5L5 10l5.5-1.5L12 3Z" /><path d="m19 16 .7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16ZM5 2l.6 1.8L7.5 4.5l-1.9.6L5 7l-.6-1.9-1.9-.6 1.9-.7L5 2Z" /></>}
    {name === 'heart' && <path d="M20.5 8.8c0 4.2-8.5 10-8.5 10s-8.5-5.8-8.5-10A4.3 4.3 0 0 1 12 6.2a4.3 4.3 0 0 1 8.5 2.6Z" />}
    {name === 'settings' && <><circle cx="12" cy="12" r="3.2" /><path d="M12 2.8v2m0 14.4v2M2.8 12h2m14.4 0h2M5.5 5.5l1.4 1.4m10.2 10.2 1.4 1.4m0-13-1.4 1.4M6.9 17.1l-1.4 1.4" /></>}
    {name === 'send' && <><path d="m21 3-7.4 18-3.8-7.8L2 9.5 21 3Z" /><path d="M9.8 13.2 21 3" /></>}
    {name === 'joy' && <><path d="M12 2.8 14 9l6.2 2-6.2 2-2 6.2L10 13l-6.2-2L10 9l2-6.2Z" /><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z" /></>}
    {name === 'surprise' && <><path d="M4 9.5c1.7-2 4.1-3 8-3s6.3 1 8 3" /><circle cx="8" cy="11" r=".8" /><circle cx="16" cy="11" r=".8" /><ellipse cx="12" cy="15.5" rx="2" ry="2.6" /></>}
    {name === 'sleepy' && <><path d="M5 18a7 7 0 1 1 13-4 5 5 0 0 0 3 4H5Z" /><path d="M7 4h4L7 8h4M15 3h3l-3 3h3" /></>}
    {name === 'calm' && <><path d="M3 9c2.4-2 4.8-2 7.2 0s4.8 2 7.2 0 3.6-2 4.6-1.2M3 15c2.4-2 4.8-2 7.2 0s4.8 2 7.2 0 3.6-2 4.6-1.2" /></>}
    {name === 'auto' && <><path d="M19 8V4l-2 2a8 8 0 1 0 2.2 9" /><path d="M19 4h-4" /></>}
    {name === 'close' && <path d="m6 6 12 12M18 6 6 18" />}
    {name === 'sun' && <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></>}
    {name === 'external' && <><path d="M14 4h6v6M20 4l-9 9" /><path d="M18 13v6H5V6h6" /></>}
    {name === 'flower' && <><path d="M12 11c-2.7 0-4-1.1-4-3a2.5 2.5 0 0 1 4-2 2.5 2.5 0 0 1 4 2c0 1.9-1.3 3-4 3Z" /><path d="M13 12c0-2.7 1.1-4 3-4a2.5 2.5 0 0 1 2 4 2.5 2.5 0 0 1-2 4c-1.9 0-3-1.3-3-4Z" /><path d="M12 13c2.7 0 4 1.1 4 3a2.5 2.5 0 0 1-4 2 2.5 2.5 0 0 1-4-2c0-1.9 1.3-3 4-3Z" /><path d="M11 12c0 2.7-1.1 4-3 4a2.5 2.5 0 0 1-2-4 2.5 2.5 0 0 1 2-4c1.9 0 3 1.3 3 4Z" /><circle cx="12" cy="12" r="1.5" /></>}
  </svg>
}
