import { Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DrillBanner } from '../components/DrillBanner'
import { SumberMagma } from '../components/SumberMagma'
import { apiGet } from '../lib/api'
import { formatDuration, formatLocal } from '../lib/time'

type Report = {
  event: { title: string; status_text: string | null; is_drill: boolean; attribution: string }
  metrics: { villages: number; reached_pct: number; median_ack_s: number | null; p90_ack_s: number | null; escalations: number; unreachable: number; demo_held: number }
  timeline: { at: string; what: string }[]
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
          {m.reached_pct}% dari {m.villages} desa mengonfirmasi. Median waktu konfirmasi {formatDuration(m.median_ack_s)},
          p90 {formatDuration(m.p90_ack_s)}. Eskalasi {m.escalations} kali, {m.unreachable} desa tidak terjangkau.
        </p>
        {m.demo_held > 0 && (
          <p className="mt-2 max-w-[70ch] text-sm text-muted">
            {m.demo_held} desa lain ditetapkan, tetapi kartunya ditahan karena aplikasi berjalan dalam mode demo, jadi tidak
            dihitung.
          </p>
        )}
        <table className="mt-6 w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-muted"><th className="py-2 pr-4 font-semibold">Waktu</th><th className="font-semibold">Mata rantai</th></tr>
          </thead>
          <tbody>
            {r.timeline.map((t, i) => (
              <tr key={i} className="border-b border-line align-top">
                <td className="whitespace-nowrap py-1.5 pr-4 tabular-nums">{formatLocal(t.at)}</td>
                <td className="py-1.5">{t.what}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <SumberMagma text={r.event.attribution} className="mt-6" />
      </main>
    </div>
  )
}
