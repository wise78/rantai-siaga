import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { VillageRow } from '../lib/types'
import { StatusBar } from './StatusBar'
import { sortByUrgency, VillageList } from './VillageList'

const v = (nama: string, status: VillageRow['status'], esc = 0, extra: Partial<VillageRow> = {}): VillageRow => ({
  kode: nama, nama, kecamatan: 'Kec', zone: 'KRB3', status, alert_id: 1, event_id: 1, escalation_level: esc,
  tidak_terjangkau: false, demo_hold: false, no_contact: false, phone_confirmed: false, call_count: 0, last_call: null, ...extra,
})

describe('village triage', () => {
  it('lists help requests first, then silent villages by escalation, then the rest', () => {
    const order = sortByUrgency([v('A', 'HIJAU'), v('B', 'MERAH', 1), v('C', 'UNGU'), v('D', 'MERAH', 3), v('E', 'KUNING')]).map((x) => x.nama)
    expect(order).toEqual(['C', 'D', 'B', 'E', 'A'])
  })

  it('filters by status and by search text', () => {
    const list = [v('Kepuharjo', 'MERAH'), v('Wonokerto', 'HIJAU'), v('Hargobinangun', 'MERAH')]
    const { rerender } = render(<VillageList villages={list} selected={null} filter="MERAH" onSelect={() => {}} />)
    expect(screen.getAllByTestId('village-row')).toHaveLength(2)
    rerender(<VillageList villages={list} selected={null} filter={null} onSelect={() => {}} />)
    fireEvent.change(screen.getByPlaceholderText('Cari desa atau kecamatan'), { target: { value: 'wono' } })
    expect(screen.getAllByTestId('village-row')).toHaveLength(1)
  })

  it('shows a village chosen on the map even when it sits beyond the first rows', () => {
    const many = Array.from({ length: 80 }, (_, i) => v(`Desa ${String(i).padStart(2, '0')}`, 'MERAH'))
    const { rerender } = render(<VillageList villages={many} selected={null} filter={null} onSelect={() => {}} />)
    expect(screen.getAllByTestId('village-row')).toHaveLength(60)
    rerender(<VillageList villages={many} selected="Desa 75" filter={null} onSelect={() => {}} />)
    expect(screen.getAllByTestId('village-row')).toHaveLength(80)
    expect(screen.getByRole('button', { name: /Desa 75/ })).toHaveAttribute('aria-current', 'true')
  })

  it('says a village was confirmed by phone and never calls a held village unanswered', () => {
    render(<VillageList villages={[v('Kepuharjo', 'HIJAU', 2, { phone_confirmed: true }), v('Cangkringan', 'ABU')]} selected={null} filter={null} onSelect={() => {}} />)
    const rows = screen.getAllByTestId('village-row')
    expect(within(rows[0]).getByText('dikonfirmasi lewat telepon')).toBeInTheDocument()
    expect(within(rows[1]).getByText('Ditahan (mode demo)')).toBeInTheDocument()
  })
})

describe('StatusBar', () => {
  it('shows only the statuses that exist and toggles the filter', () => {
    const picks: (string | null)[] = []
    render(<StatusBar counts={{ UNGU: 0, MERAH: 4, KUNING: 0, HIJAU: 6, ABU: 0, TANPA_KONTAK: 0 }} active={null} onPick={(s) => picks.push(s)} />)
    expect(screen.getByRole('img')).toHaveAccessibleName('Status 10 desa: 4 belum menjawab, 6 diterima')
    expect(screen.queryByRole('button', { name: /Butuh bantuan/ })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: /Belum menjawab/ }))
    expect(picks).toEqual(['MERAH'])
  })

  it('keeps villages without a registered contact apart from the ones held by demo mode', () => {
    render(<StatusBar counts={{ UNGU: 0, MERAH: 0, KUNING: 0, HIJAU: 0, ABU: 3, TANPA_KONTAK: 5 }} active={null} onPick={() => {}} />)
    expect(screen.getByRole('img')).toHaveAccessibleName('Status 8 desa: 3 ditahan (mode demo), 5 belum ada kontak petugas')
    expect(screen.getByRole('button', { name: /Belum ada kontak petugas/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Ditahan \(mode demo\)/ })).toBeInTheDocument()
  })
})
