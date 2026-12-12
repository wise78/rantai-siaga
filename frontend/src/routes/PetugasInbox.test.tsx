import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PetugasInbox } from './PetugasInbox'

const me = (extra: object) => ({
  contact: { nama: 'Petugas Simulasi 001', role: 'RELAWAN', is_simulated: true },
  desa: { nama: 'Kepuharjo', kecamatan: 'Cangkringan' },
  deliveries: [],
  ...extra,
})

const open = async (body: object) => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body)))
  render(<MemoryRouter initialEntries={['/d/tok']}><Routes><Route path="/d/:token" element={<PetugasInbox />} /></Routes></MemoryRouter>)
  await screen.findByRole('heading', { name: 'Desa Kepuharjo' })
}

describe('PetugasInbox with no cards to show', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.restoreAllMocks())

  it('says the drill is over when the only cards belonged to ended drills', async () => {
    await open(me({ ended_drills: 2 }))
    expect(screen.getByText(/Latihan sudah berakhir/)).toBeVisible()
    expect(screen.queryByText(/Belum ada kartu tugas/)).toBeNull()
  })

  it('keeps the plain empty message when nothing has ever been sent', async () => {
    await open(me({ ended_drills: 0 }))
    expect(screen.getByText(/Belum ada kartu tugas/)).toBeVisible()
  })
})
