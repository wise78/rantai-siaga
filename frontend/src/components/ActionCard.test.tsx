import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ActionCard } from './ActionCard'

const base = { title: 'Judul', actions: ['Aksi'], sumber: 's', rekomendasiAsli: null, reason: 'r', help: false, onAction: () => {} }

describe('ActionCard', () => {
  it('draws the three confirmation buttons alike before anyone has confirmed', () => {
    render(<ActionCard {...base} state="TERKIRIM" />)
    const classes = ['Diterima', 'Sedang dikerjakan', 'Selesai'].map((n) => screen.getByRole('button', { name: n }).className)
    expect(new Set(classes).size).toBe(1) // no button looks pre-selected
    expect(classes[0]).not.toMatch(/bg-primary/)
  })

  it('marks only the confirmed step as done', () => {
    render(<ActionCard {...base} state="DITERIMA" />)
    expect(screen.getByRole('button', { name: 'Diterima' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Diterima' }).className).toMatch(/text-ok/)
    expect(screen.getByRole('button', { name: 'Selesai' })).toBeEnabled()
  })
})
