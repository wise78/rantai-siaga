import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Overview } from '../lib/types'
import { PhoneQueue } from './PhoneQueue'

const row = (n: number): Overview['phone_queue'][number] => ({
  kode: `k${n}`, nama: `Desa ${n}`, kecamatan: 'Kec', zone: 'KRB3', status: 'MERAH', alert_id: 100 + n, event_id: 1, escalation_level: 2,
  tidak_terjangkau: false, demo_hold: false, no_contact: false, phone_confirmed: false, call_count: 0, last_call: null,
  contacts: [{ role: 'KADES', nama: 'Pak', phone: `+62800000${n}` }],
})

afterEach(() => vi.restoreAllMocks())

describe('PhoneQueue', () => {
  it('shows the first few villages and the rest on request', () => {
    render(<PhoneQueue queue={[1, 2, 3, 4, 5].map(row)} onRecorded={() => {}} onOpen={() => {}} />)
    expect(screen.getAllByRole('listitem')).toHaveLength(3)
    fireEvent.click(screen.getByRole('button', { name: /Tampilkan semua 5 desa/ }))
    expect(screen.getAllByRole('listitem')).toHaveLength(5)
  })

  it('records the chosen outcome for that village’s alert and refreshes', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    const onRecorded = vi.fn()
    render(<PhoneQueue queue={[row(1), row(2)]} onRecorded={onRecorded} onOpen={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: 'Tidak diangkat: Desa 2' }))
    await waitFor(() => expect(onRecorded).toHaveBeenCalled())
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/bpbd/alerts/102/call')
    expect(JSON.parse(init.body)).toEqual({ outcome: 'TIDAK_DIANGKAT' })
  })

  it('says so next to the village when the call could not be saved', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Server sibuk' }), { status: 503 })))
    const onRecorded = vi.fn()
    render(<PhoneQueue queue={[row(1)]} onRecorded={onRecorded} onOpen={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: 'Tersambung: Desa 1' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Server sibuk')
    expect(onRecorded).not.toHaveBeenCalled()
  })

  it('shows the last call so the next caller knows what was tried', () => {
    const v = { ...row(1), call_count: 2, last_call: { outcome: 'NOMOR_SALAH' as const, at: '2026-12-12T04:15:00+00:00' } }
    render(<PhoneQueue queue={[v]} onRecorded={() => {}} onOpen={() => {}} />)
    expect(screen.getByText(/nomor salah pukul/i)).toHaveTextContent('2 kali dihubungi')
  })
})
