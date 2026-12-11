import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ActionCard } from './ActionCard'
import { SumberMagma } from './SumberMagma'
import { StaleBadge } from './StaleBadge'
import { StatusLevel } from './StatusLevel'

const ATTR =
  'Sumber: MAGMA Indonesia, PVMBG · Diterbitkan: 11 Des 2026 14:05 WIB · Diambil: 11 Des 2026 14:10 WIB · Aplikasi ini bukan kanal peringatan resmi PVMBG.'

describe('compliance components', () => {
  it('SumberMagma renders exact attribution', () => {
    render(<SumberMagma text={ATTR} />)
    expect(screen.getByText(ATTR)).toBeInTheDocument()
  })

  it('StaleBadge shows KEDALUWARSA when stale', () => {
    const { rerender } = render(<StaleBadge stale fetchedAt="2026-12-11T07:10:00+00:00" />)
    expect(screen.getByText(/KEDALUWARSA/)).toBeInTheDocument()
    expect(screen.getByText(/14:10 WIB/)).toBeInTheDocument()
    rerender(<StaleBadge stale={false} fetchedAt="2026-12-11T07:10:00+00:00" />)
    expect(screen.queryByText(/KEDALUWARSA/)).not.toBeInTheDocument()
  })

  it('StatusLevel never rewrites text', () => {
    render(<StatusLevel level={3} text="Level III (Siaga)" since="2020-11-05" />)
    expect(screen.getByText('Level III (Siaga)')).toBeInTheDocument()
  })

  it('StatusLevel labels the status-date date as the report date, not the start of the status', () => {
    // MAGMA status-date gives the date of the latest report (every volcano shows today), not when the level began
    render(<StatusLevel level={3} text="Level III (Siaga)" since="2026-12-11" />)
    expect(screen.getByText(/laporan terakhir 11 Des 2026/)).toBeInTheDocument()
    expect(screen.queryByText(/berlaku sejak/)).not.toBeInTheDocument()
  })

  it('ActionCard shows rekomendasi asli label and local-guidance label', () => {
    render(
      <ActionCard
        title="Siaga: evakuasi kelompok rentan"
        actions={['Evakuasi kelompok rentan', 'Ungsikan ternak', 'Jaga jalur']}
        sumber="Renkon Erupsi Merapi Kab. Sleman 2020"
        rekomendasiAsli={'1. Asli\n2. Dua'}
        reason="Desa Anda memiliki wilayah di KRB III"
        state="TERKIRIM"
        help={false}
        onAction={() => {}}
      />,
    )
    expect(screen.getByText('Rekomendasi PVMBG (teks asli)')).toBeInTheDocument()
    expect(screen.getByText(/Panduan tindakan lokal/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Diterima/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Butuh bantuan/ })).toBeInTheDocument()
  })
})
