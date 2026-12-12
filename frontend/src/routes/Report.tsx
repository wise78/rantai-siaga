import { Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DrillBanner } from '../components/DrillBanner'
import { SumberMagma } from '../components/SumberMagma'
import { apiGet } from '../lib/api'
import { formatClock, formatDuration, formatLocal } from '../lib/time'
import { STATUS_COLOR, STATUS_LABEL, type VillageRow } from '../lib/types'

type Report = {
  event: { title: string; status_text: string | null; is_drill: boolean; attribution: string }
  metrics: { villages: number; reached_pct: number; median_ack_s: number | null; p90_ack_s: number | null; acked_villages: number; escalations: number; escalated_villages: number; unreachable: number; demo_held: number }
  timeline: { at: string; what: string }[]
  villages: { kode: string; nama: string; kecamatan: string; zone: string; first_sent_at: string | null; first_ack_at: string | null; status: VillageRow['status']; help: boolean; escalation_level: number; tidak_terjangkau: boolean }[]
}

export function ReportPage() {
  const { eventId = '' } = useParams()
  const [r, setR] = useState<Report | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    apiGet<Report>(`/api/bpbd/report/${eventId}`).then(setR).catch((e) => setError(e.message))
  }, [eventId])
  if (error) return <p className="p-8 font-semibold text-st-merah">{error}</p>
  if (!r) return <p className="p-8 text-muted">Memuat laporan…</p>
  const m = r.metrics
  // the chain's first links (published, fetched) stay visible; per-village rows are summarised above the full log
  const split = r.timeline.findIndex((t) => t.what.startsWith('Desa '))
  const head = split < 0 ? r.timeline : r.timeline.slice(0, split)
  const rest = split < 0 ? [] : r.timeline.slice(split)
  return (
    <div className="min-h-screen bg-surface">
      {r.event.is_drill && <DrillBanner />}
      <main className="mx-auto max-w-4xl px-6 py-8">
        <div className="flex items-center justify-between print:hidden">
          <Link to="/bpbd" className="text-sm font-semibold text-primary">Kembali ke dashboard</Link>
          <button onClick={() => window.print()} className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2 font-semibold text-white">
            <Printer size={18} aria-hidden /> Cetak laporan
          </button>
        </div>
        <h1 className="mt-6 text-2xl font-bold">Laporan pasca-kejadian</h1>
        <p className="mt-1 text-lg">{r.event.title}</p>
        <p className="mt-4 max-w-[70ch]">
          {m.reached_pct}% dari {m.villages} desa mengonfirmasi. Median waktu konfirmasi {formatDuration(m.median_ack_s)}
          {m.acked_villages >= 10 ? `, p90 ${formatDuration(m.p90_ack_s)}` : ''}. {m.escalated_villages} desa dieskalasi,{' '}
          {m.unreachable} desa tidak terjangkau.
        </p>
        {m.demo_held > 0 && (
          <p className="mt-2 max-w-[70ch] text-sm text-muted">
            {m.demo_held} desa lain ditetapkan, tetapi kartunya ditahan karena aplikasi berjalan dalam mode demo, jadi tidak
            dihitung.
          </p>
        )}
        <h2 className="mt-8 text-lg font-bold">Awal rantai</h2>
        <table className="mt-2 w-full text-sm">
          <tbody>
            {head.map((t, i) => (
              <tr key={i} className="border-b border-line align-top">
                <td className="whitespace-nowrap py-1.5 pr-4 tabular-nums">{formatLocal(t.at)}</td>
                <td className="py-1.5">{t.what}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <h2 className="mt-8 text-lg font-bold">Per desa</h2>
        <table className="mt-2 w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-muted">
              <th className="py-2 pr-3 font-semibold">Desa</th><th className="pr-3 font-semibold">Zona</th>
              <th className="pr-3 font-semibold">Kartu terkirim</th><th className="pr-3 font-semibold">Konfirmasi pertama</th>
              <th className="font-semibold">Status</th>
            </tr>
          </thead>
          <tbody>
            {r.villages.map((v) => (
              <tr key={v.kode} data-testid="report-village" className="border-b border-line align-top">
                <td className="py-1.5 pr-3"><span className="font-semibold">{v.nama}</span> <span className="text-muted">· Kec. {v.kecamatan}</span></td>
                <td className="pr-3">{v.zone.replace('_', '/')}</td>
                <td className="pr-3 tabular-nums">{formatClock(v.first_sent_at)}</td>
                <td className="pr-3 tabular-nums">{formatClock(v.first_ack_at)}</td>
                <td>
                  <span className="mr-1.5 inline-block size-2.5 rounded-full" style={{ background: STATUS_COLOR[v.status] }} aria-hidden />
                  {STATUS_LABEL[v.status]}{v.tidak_terjangkau ? ' · tidak terjangkau' : ''}{v.escalation_level ? ` · eskalasi ${v.escalation_level}` : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <details data-testid="report-timeline" className="mt-8">
          <summary className="cursor-pointer font-semibold">Rantai waktu lengkap ({rest.length} catatan desa)</summary>
          <table className="mt-2 w-full text-sm">
            <tbody>
              {rest.map((t, i) => (
                <tr key={i} className="border-b border-line align-top">
                  <td className="whitespace-nowrap py-1.5 pr-4 tabular-nums">{formatLocal(t.at)}</td>
                  <td className="py-1.5">{t.what}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
        <SumberMagma text={r.event.attribution} className="mt-6" />
      </main>
    </div>
  )
}
