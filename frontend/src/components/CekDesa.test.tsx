import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CekDesa } from './CekDesa'

const VIEW = {
  desa: { kode: '34.04.17.2004', nama: 'Kepuharjo', kecamatan: 'Cangkringan', kabupaten: 'Kabupaten Sleman', area: 'merapi' },
  krb: [{ code: 'MER', gunung: 'Merapi', krb: 3 }],
  kerentanan_gerakan_tanah: 'Rendah', kelas_krb_gempa: null, prakiraan: null, profile_fetched_at: '2026-12-10T01:00:00+00:00',
  profile_attribution: 'Sumber: MAGMA Indonesia, PVMBG (Geohazard Location Awareness, 5 titik sampel di desa) · x · Aplikasi ini bukan kanal peringatan resmi PVMBG.',
  volcanoes: [{
    code: 'MER', name: 'Merapi', level: 3, status_text: 'Level III (Siaga)', since: '2026-12-11', fetched_at: '2026-12-11T05:00:00+00:00',
    stale: false, consistency_hold: false, rekomendasi: '1. Teks asli', rekomendasi_stale: false, var_published_at: null,
    attribution: 'Sumber: MAGMA Indonesia, PVMBG · y',
  }],
  replay: false,
  bersaudara: { penerima: [{ kode: '34.04.06.2001', nama: 'Sendangadi', kecamatan: 'Mlati' }], asal: [] },
  disclaimer: 'Aplikasi ini bukan kanal peringatan resmi PVMBG.',
}

const json = (body: unknown) => new Response(JSON.stringify(body))

describe('CekDesa', () => {
  afterEach(() => vi.restoreAllMocks())

  it('finds a village by name and shows its official zone, status and sister village', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
      String(url).includes('/cari') ? json([{ kode: VIEW.desa.kode, nama: 'Kepuharjo', kecamatan: 'Cangkringan', kabupaten: 'Kabupaten Sleman' }]) : json(VIEW))
    render(<CekDesa />)
    fireEvent.change(screen.getByLabelText('Nama desa'), { target: { value: 'kepuh' } })
    fireEvent.click(await screen.findByRole('button', { name: /Kepuharjo/ }))
    expect(await screen.findByText(/KRB III Gunung Merapi/)).toBeInTheDocument()
    expect(screen.getByText('Level III (Siaga)')).toBeInTheDocument()
    expect(screen.getByText(/Sendangadi/)).toBeInTheDocument()
    expect(screen.getAllByTestId('sumber-magma').length).toBeGreaterThanOrEqual(2)
  })

  it('opens a shared link straight to the village', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json(VIEW))
    render(<CekDesa initialKode="34.04.17.2004" />)
    expect(await screen.findByRole('heading', { name: /Kepuharjo/ })).toBeInTheDocument()
  })
})
