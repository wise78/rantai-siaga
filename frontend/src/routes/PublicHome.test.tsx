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

  it('marks an old VAR recommendation as old', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(status(true))))
    render(<MemoryRouter><PublicHome /></MemoryRouter>)
    expect(await screen.findByText(/Rekomendasi ini dari laporan lama/)).toBeTruthy()
  })

  it('refreshes the official status without a reload', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(status(false, 2))))
      .mockResolvedValue(new Response(JSON.stringify(status(false, 3))))
    render(<MemoryRouter><PublicHome /></MemoryRouter>)
    expect(await screen.findByText('Level 2')).toBeTruthy()
    await act(async () => { await vi.advanceTimersByTimeAsync(61_000) })
    expect(await screen.findByText('Level 3')).toBeTruthy()
    expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(2)
  })
})
