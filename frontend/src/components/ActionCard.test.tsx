import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ActionCard } from './ActionCard'

const base = { title: 'Judul', actions: ['Aksi'], sumber: 's', rekomendasiAsli: null, reason: 'r', help: false, onAction: () => {} }

describe('ActionCard', () => {
  it('draws the three confirmation buttons alike before anyone has confirmed', () => {
    render(<ActionCard {...base} state="TERKIRIM" />)
    const classes = ['Diterima', 'Sedang dikerjakan', 'Selesai'].map((n) => screen.getByRole('button', { name: n }).className)
    expect(new Set(classes).size).toBe(1) // no button looks pre-selected
    expect(classes[0]).not.toMatch(/(^|\s)bg-primary(\s|$)/) // a hover tint (hover:bg-primary/10) is fine; a solid fill is not
  })

  it('marks only the confirmed step as done', () => {
    render(<ActionCard {...base} state="DITERIMA" />)
    expect(screen.getByRole('button', { name: 'Diterima' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Diterima' }).className).toMatch(/text-ok/)
    expect(screen.getByRole('button', { name: 'Selesai' })).toBeEnabled()
  })

  it('keeps the response controls in their own labelled region, apart from the information', () => {
    render(<ActionCard {...base} state="TERKIRIM" lead={<p>Bagian awal</p>} footer={<p>Sumber kaki</p>} />)
    const response = screen.getByRole('region', { name: 'Tanggapan Anda' })
    expect(within(response).getAllByRole('button').map((b) => b.textContent?.trim())).toEqual(['Diterima', 'Sedang dikerjakan', 'Selesai', 'Butuh bantuan'])
    expect(within(response).getByText(/Status Anda/)).toBeInTheDocument()
    for (const info of [/Bagian awal/, /Sumber kaki/, /Panduan tindakan lokal/, /Rekomendasi PVMBG/]) {
      expect(within(response).queryByText(info)).toBeNull()
      expect(screen.getByText(info)).toBeInTheDocument()
    }
  })

  it('tells how to answer by SMS, with the card’s own reference code', () => {
    render(<ActionCard {...base} state="TERKIRIM" refCode="K7Q" />)
    const hint = within(screen.getByRole('region', { name: 'Tanggapan Anda' })).getByText(/Tanpa internet/)
    expect(hint).toHaveTextContent('1 K7Q')
  })
})
