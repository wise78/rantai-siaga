import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Overview } from '../lib/types'
import { KpiTiles } from './KpiTiles'

const kpi: Overview['kpi'] = {
  villages_targeted: 174, reached_villages: 12, reached_pct: 7, median_ack_s: 95, p90_ack_s: 400, acked_villages: 12,
  escalations: 3, escalated_villages: 2, phone_confirmed: 1, help_requests: 0,
}

describe('KpiTiles', () => {
  it('is a valid definition list: every tile is a div holding only dt and dd', () => {
    const { container } = render(<KpiTiles kpi={kpi} />)
    const list = container.querySelector('dl')
    expect(list).not.toBeNull()
    for (const tile of Array.from(list!.children)) {
      expect(tile.tagName).toBe('DIV')
      for (const part of Array.from(tile.children)) expect(['DT', 'DD']).toContain(part.tagName)
    }
  })

  it('keeps the reach figure and its denominator together', () => {
    render(<KpiTiles kpi={kpi} />)
    expect(screen.getByText('Desa sudah konfirmasi')).toBeInTheDocument()
    expect(screen.getByText(/dari 174 desa \(7%\) · 1 lewat telepon/)).toBeInTheDocument()
  })
})
