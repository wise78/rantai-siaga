import { describe, expect, it } from 'vitest'
import { axisStep, confirmationSteps, confirmedAt, type ReportVillage } from './reportChart'

const v = (nama: string, sent: string | null, ack: string | null, phone: string | null = null, status: ReportVillage['status'] = 'HIJAU'): ReportVillage => ({
  kode: nama, nama, kecamatan: 'K', zone: 'KRB3', first_sent_at: sent, first_ack_at: ack, phone_confirmed_at: phone, call_count: 0, status, help: false, escalation_level: 0, tidak_terjangkau: false,
})
const T = (min: number) => new Date(Date.UTC(2026, 11, 12, 4, min)).toISOString()

describe('confirmation steps', () => {
  it('counts each village once, at the first channel that confirmed it', () => {
    expect(confirmedAt(v('a', T(0), T(10), T(4)))).toBe(T(4))
    expect(confirmedAt(v('b', T(0), null, null, 'MERAH'))).toBeNull()
  })

  it('is cumulative, in real minutes since the first card was sent', () => {
    const s = confirmationSteps([v('a', T(0), T(1)), v('b', T(0), T(2)), v('c', T(0), null, null, 'MERAH')])
    expect(s.total).toBe(3)
    expect(s.points).toEqual([{ minute: 1, count: 1 }, { minute: 2, count: 2 }])
    expect(s.halfAt).toBe(2) // 2 of 3 is the first time at or past half
  })

  it('leaves held villages out and reports no half-way time when nobody confirmed', () => {
    const s = confirmationSteps([v('a', T(0), null, null, 'MERAH'), v('held', null, null, null, 'ABU')])
    expect(s.total).toBe(1)
    expect(s.points).toEqual([])
    expect(s.halfAt).toBeNull()
  })
})

describe('axis step', () => {
  it('fits a sped-up Gladi and a real event on the same chart code', () => {
    expect(axisStep(2)).toBe(0.5) // a 30x drill: deadlines at 0.5, 1 and 2 real minutes
    expect(axisStep(60)).toBe(10) // a real event: deadlines at 15, 30 and 60 minutes
  })
})
