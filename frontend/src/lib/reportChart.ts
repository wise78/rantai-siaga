import type { VillageRow } from './types'

export type ReportVillage = {
  kode: string
  nama: string
  kecamatan: string
  zone: string
  first_sent_at: string | null
  first_ack_at: string | null
  phone_confirmed_at: string | null
  call_count: number
  status: VillageRow['status']
  help: boolean
  escalation_level: number
  tidak_terjangkau: boolean
}

/** Escalation deadlines of the chain, in scenario minutes after the card is sent. A Gladi runs `clock_factor` times faster, so in real time they come sooner. */
export const DEADLINES = [
  { id: 'T1', minutes: 15 },
  { id: 'T2', minutes: 30 },
  { id: 'T3', minutes: 60 },
] as const

const ms = (iso: string | null) => (iso ? new Date(iso).getTime() : null)

/** When a village first confirmed, by whichever channel came first (app, SMS or a phone call from BPBD). */
export function confirmedAt(v: ReportVillage): string | null {
  const times = [v.first_ack_at, v.phone_confirmed_at].filter((x): x is string => !!x)
  return times.length ? times.reduce((a, b) => (new Date(a) <= new Date(b) ? a : b)) : null
}

/** Villages whose cards were actually sent (a demo-held village is not part of the picture). */
export const counted = (villages: ReportVillage[]) => villages.filter((v) => v.status !== 'ABU')

/** Axis step (minutes) that keeps the chart to about eight ticks, whether it spans half a minute or three hours. */
export function axisStep(span: number): number {
  return [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 240].find((s) => span / s <= 8) ?? 240
}

export type Steps = { total: number; points: { minute: number; count: number }[]; halfAt: number | null }

/** Cumulative confirmations against real minutes since the first card was sent (the same clock as every other time on the page). */
export function confirmationSteps(villages: ReportVillage[]): Steps {
  const vs = counted(villages)
  const sent = vs.map((v) => ms(v.first_sent_at)).filter((x): x is number => x !== null)
  const confirms = vs.map((v) => ms(confirmedAt(v))).filter((x): x is number => x !== null).sort((a, b) => a - b)
  const t0 = sent.length ? Math.min(...sent) : (confirms[0] ?? 0)
  const points = confirms.map((t, i) => ({ minute: Math.max(0, (t - t0) / 60000), count: i + 1 }))
  const half = points.find((p) => p.count >= vs.length / 2)
  return { total: vs.length, points, halfAt: vs.length && half ? half.minute : null }
}
