import { act, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PublicHome } from './PublicHome'

const status = (rekomendasi_stale: boolean, level = 3) => ({
  volcanoes: [{
    code: 'MER', name: 'Merapi', level, status_text: `Level ${level}`, since: '2020-11-05', fetched_at: '2026-12-11T05:00:00+00:00',
    stale: false, consistency_hold: false, rekomendasi: '1. Teks asli', rekomendasi_stale,
    var_published_at: '2026-12-10T21:00:00+00:00', attribution: 'Sumber: MAGMA Indonesia, PVMBG · x',
  }],
  banyumas: { forecast_month: null, forecast_counts: {} },
  credentials_expired: false, replay: false,
  glossary: { sumber: 's', sumber_url: 'https://example.org', level: [] }, disclaimer: 'd',
})

describe('PublicHome (rule 8.4)', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })

  // The page also asks for the map colours and village shapes; only the status call matters here.
  const serve = (level: () => { stale: boolean; level: number }) =>
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const now = level()
      return new Response(JSON.stringify(String(url).includes('/api/public/status') ? status(now.stale, now.level) : {}))
    })

  it('marks an old VAR recommendation as old', async () => {
    serve(() => ({ stale: true, level: 3 }))
    render(<MemoryRouter><PublicHome /></MemoryRouter>)
    expect(await screen.findByText(/Rekomendasi ini dari laporan lama/)).toBeTruthy()
  })

  it('refreshes the official status without a reload', async () => {
    let level = 2
    const fetchMock = serve(() => ({ stale: false, level }))
    render(<MemoryRouter><PublicHome /></MemoryRouter>)
    expect(await screen.findByText('Level 2')).toBeTruthy()
    level = 3
    await act(async () => { await vi.advanceTimersByTimeAsync(61_000) })
    expect(await screen.findByText('Level 3')).toBeTruthy()
    expect(fetchMock.mock.calls.filter(([u]) => String(u).includes('/api/public/status')).length).toBeGreaterThanOrEqual(2)
  })
})
