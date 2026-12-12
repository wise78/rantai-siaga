import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ReportPage } from './Report'

const REPORT = {
  event: { title: 'Gunung Merapi: Level III (Siaga)', status_text: 'Level III (Siaga)', is_drill: true, attribution: 'Sumber: MAGMA Indonesia, PVMBG · x' },
  metrics: { villages: 2, reached_pct: 50, median_ack_s: 40, p90_ack_s: 40, acked_villages: 1, escalations: 0, escalated_villages: 0, unreachable: 0, demo_held: 0 },
  timeline: [
    { at: '2026-12-11T05:00:00+00:00', what: 'MAGMA/BMKG menerbitkan: Gunung Merapi: Level III (Siaga)' },
    { at: '2026-12-11T15:54:00+00:00', what: 'Data rekaman diputar ulang untuk latihan: Gunung Merapi: Level III (Siaga)' },
    { at: '2026-12-11T15:54:01+00:00', what: 'Desa Kepuharjo ditetapkan (KRB3)' },
    { at: '2026-12-11T15:54:02+00:00', what: 'Kepuharjo · relawan: kartu terkirim (dispatch)' },
  ],
  villages: [
    { kode: 'a', nama: 'Glagaharjo', kecamatan: 'Cangkringan', zone: 'KRB3', first_sent_at: '2026-12-11T15:54:02+00:00', first_ack_at: null, status: 'MERAH', help: false, escalation_level: 2, tidak_terjangkau: false },
    { kode: 'b', nama: 'Kepuharjo', kecamatan: 'Cangkringan', zone: 'KRB3', first_sent_at: '2026-12-11T15:54:02+00:00', first_ack_at: '2026-12-11T15:54:42+00:00', status: 'HIJAU', help: false, escalation_level: 0, tidak_terjangkau: false },
  ],
}

describe('ReportPage', () => {
  afterEach(() => vi.restoreAllMocks())

  it('leads with one row per village and keeps the long timeline folded', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(REPORT)))
    render(<MemoryRouter initialEntries={['/bpbd/laporan/1']}><Routes><Route path="/bpbd/laporan/:eventId" element={<ReportPage />} /></Routes></MemoryRouter>)
    const rows = await screen.findAllByTestId('report-village')
    expect(rows.map((r) => r.textContent)).toEqual([expect.stringContaining('Glagaharjo'), expect.stringContaining('Kepuharjo')])
    expect(rows[0]).toHaveTextContent('Belum menjawab')
    expect(screen.getByText(/Data rekaman diputar ulang untuk latihan/)).toBeVisible()
    const details = screen.getByTestId('report-timeline') as HTMLDetailsElement
    expect(details.open).toBe(false)
    expect(details).toHaveTextContent('Rantai waktu lengkap (2 catatan desa)')
  })
})
