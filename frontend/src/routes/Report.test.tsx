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
  clock_factor: 30,
  villages: [
    { kode: 'a', nama: 'Glagaharjo', kecamatan: 'Cangkringan', zone: 'KRB3', first_sent_at: '2026-12-11T15:54:02+00:00', first_ack_at: null, phone_confirmed_at: null, call_count: 1, status: 'MERAH', help: false, escalation_level: 2, tidak_terjangkau: false },
    { kode: 'b', nama: 'Kepuharjo', kecamatan: 'Cangkringan', zone: 'KRB3', first_sent_at: '2026-12-11T15:54:02+00:00', first_ack_at: '2026-12-11T15:54:42+00:00', phone_confirmed_at: null, call_count: 0, status: 'HIJAU', help: false, escalation_level: 0, tidak_terjangkau: false },
    { kode: 'c', nama: 'Wukirsari', kecamatan: 'Cangkringan', zone: 'KRB2_1', first_sent_at: '2026-12-11T15:54:02+00:00', first_ack_at: null, phone_confirmed_at: '2026-12-11T15:55:30+00:00', call_count: 1, status: 'HIJAU', help: false, escalation_level: 2, tidak_terjangkau: false },
    { kode: 'd', nama: 'Tahan', kecamatan: 'Pakem', zone: 'KRB3', first_sent_at: null, first_ack_at: null, phone_confirmed_at: null, call_count: 0, status: 'ABU', help: false, escalation_level: 0, tidak_terjangkau: false },
  ],
}

const open = async (report: object = REPORT) => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(report)))
  render(<MemoryRouter initialEntries={['/bpbd/laporan/1']}><Routes><Route path="/bpbd/laporan/:eventId" element={<ReportPage />} /></Routes></MemoryRouter>)
  await screen.findByTestId('confirm-chart')
}

describe('ReportPage', () => {
  afterEach(() => vi.restoreAllMocks())

  it('opens with the confirmation chart, then zones, and lists only villages that confirmed in the main table', async () => {
    await open()
    const chart = screen.getByTestId('confirm-chart')
    expect(chart).toHaveAccessibleName(/2 dari 3 desa/)
    expect(chart.compareDocumentPosition(screen.getByTestId('report-zones')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    const rows = screen.getAllByTestId('report-village')
    expect(rows.map((r) => r.textContent)).toEqual([expect.stringContaining('Kepuharjo'), expect.stringContaining('Wukirsari')])
    expect(rows[1]).toHaveTextContent('lewat telepon')
    expect(rows[0]).not.toHaveTextContent('lewat telepon')
  })

  it('folds villages that never answered into a count grouped by kecamatan, and leaves held villages out', async () => {
    await open()
    expect(screen.getByRole('heading', { name: 'Belum menjawab (1 desa)' })).toBeInTheDocument()
    const silent = screen.getByTestId('report-silent')
    expect(silent).toHaveTextContent('Kec. Cangkringan (1)')
    expect(silent).toHaveTextContent('Glagaharjo')
    expect(silent).not.toHaveTextContent('Tahan')
    expect(screen.getByText(/1 di antaranya sudah ditelepon BPBD/)).toBeVisible()
    expect(screen.getByTestId('report-zones')).toHaveTextContent('KRB2/1')
  })

  it('shows p90 only when enough villages answered, and keeps the long timeline folded', async () => {
    await open()
    expect(screen.queryByText(/p90/)).toBeNull() // 1 acked village is too few for a 90th percentile
    expect(screen.getByText(/Data rekaman diputar ulang untuk latihan/)).toBeVisible()
    const details = screen.getByTestId('report-timeline') as HTMLDetailsElement
    expect(details.open).toBe(false)
    expect(details).toHaveTextContent('Rantai waktu lengkap (2 catatan desa)')
  })

  it('says how many villages had nobody registered to receive a card, and that they are not counted', async () => {
    await open({ ...REPORT, metrics: { ...REPORT.metrics, no_contact: 3 } })
    expect(screen.getByText(/3 desa lain ditetapkan, tetapi belum punya petugas terdaftar/)).toBeVisible()
  })

  it('stays silent about it when every village had someone to reach', async () => {
    await open()
    expect(screen.queryByText(/belum punya petugas terdaftar/)).toBeNull()
  })
})
