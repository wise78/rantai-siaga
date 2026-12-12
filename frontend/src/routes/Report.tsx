import { Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ConfirmChart } from '../components/ConfirmChart'
import { DrillBanner } from '../components/DrillBanner'
import { SumberMagma } from '../components/SumberMagma'
import { apiGet } from '../lib/api'
import { confirmationSteps, confirmedAt, counted, type ReportVillage } from '../lib/reportChart'
import { formatClock, formatDuration, formatLocal } from '../lib/time'
import { STATUS_COLOR, STATUS_LABEL } from '../lib/types'

type Report = {
  clock_factor?: number
  event: { title: string; status_text: string | null; is_drill: boolean; attribution: string }
  metrics: { villages: number; reached_pct: number; median_ack_s: number | null; p90_ack_s: number | null; acked_villages: number; phone_confirmed?: number; escalations: number; escalated_villages: number; unreachable: number; demo_held: number; no_contact?: number }
  timeline: { at: string; what: string }[]
  villages: ReportVillage[]
}

const zoneName = (z: string) => z.replace('_', '/')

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
  const factor = r.clock_factor ?? 1
  const sent = counted(r.villages)
  const answered = sent.filter((v) => confirmedAt(v) !== null).sort((a, b) => (confirmedAt(a) ?? '').localeCompare(confirmedAt(b) ?? ''))
  const silent = sent.filter((v) => confirmedAt(v) === null)
  const steps = confirmationSteps(r.villages)
  const zones = [...new Set(sent.map((v) => v.zone))].sort().map((z) => {
    const inZone = sent.filter((v) => v.zone === z)
    return { zone: z, total: inZone.length, done: inZone.filter((v) => confirmedAt(v) !== null).length }
  })
  const byKecamatan = Object.entries(
    silent.reduce<Record<string, ReportVillage[]>>((g, v) => ((g[v.kecamatan] ??= []).push(v), g), {}),
  ).sort(([a], [b]) => a.localeCompare(b, 'id'))
  // the chain's first links (published, fetched) stay visible; per-village rows are summarised above the full log
  const split = r.timeline.findIndex((t) => t.what.startsWith('Desa '))
  const head = split < 0 ? r.timeline : r.timeline.slice(0, split)
  const rest = split < 0 ? [] : r.timeline.slice(split)
  return (
    <div className="min-h-screen bg-surface">
      {r.event.is_drill && <DrillBanner />}
      <main className="mx-auto max-w-4xl px-6 py-8">
        <div className="flex items-center justify-between print:hidden">
          <Link to="/bpbd" className="text-sm font-semibold text-primary underline-offset-4 hover:underline">Kembali ke dashboard</Link>
          <button onClick={() => window.print()} className="btn btn-primary gap-2 px-4 py-2">
            <Printer size={18} aria-hidden /> Cetak laporan
          </button>
        </div>
        <h1 className="mt-6 font-display text-3xl font-bold">Laporan pasca-kejadian</h1>
        <p className="mt-1 text-lg">{r.event.title}</p>
        <p className="mt-4 max-w-[70ch]">
          {m.reached_pct}% dari {m.villages} desa mengonfirmasi. Median waktu konfirmasi {formatDuration(m.median_ack_s)}
          {m.acked_villages >= 10 ? `, p90 ${formatDuration(m.p90_ack_s)}` : ''}. {m.escalated_villages} desa dieskalasi,{' '}
          {m.unreachable} desa sempat tidak terjangkau.
          {m.phone_confirmed ? ` ${m.phone_confirmed} desa dikonfirmasi lewat telepon oleh BPBD.` : ''}
        </p>
        {m.demo_held > 0 && (
          <p className="mt-2 max-w-[70ch] text-sm text-muted">
            {m.demo_held} desa lain ditetapkan, tetapi kartunya ditahan karena aplikasi berjalan dalam mode demo, jadi tidak
            dihitung.
          </p>
        )}
        {!!m.no_contact && (
          <p className="mt-2 max-w-[70ch] text-sm text-muted">
            {m.no_contact} desa lain ditetapkan, tetapi belum punya petugas terdaftar sehingga tidak ada kartu yang dikirim; desa ini
            tidak dihitung sebagai terjangkau maupun tidak terjangkau.
          </p>
        )}
        <h2 className="mt-8 font-display text-xl font-bold">Awal rantai</h2>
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

        <h2 className="mt-8 font-display text-xl font-bold">Konfirmasi dari waktu ke waktu</h2>
        <div className="mt-2"><ConfirmChart steps={steps} factor={factor} /></div>

        <h2 className="mt-8 font-display text-xl font-bold">Menurut zona</h2>
        <table className="mt-2 w-full text-sm" data-testid="report-zones">
          <tbody>
            {zones.map((z) => (
              <tr key={z.zone} className="border-b border-line">
                <th scope="row" className="w-32 py-2 pr-3 text-left font-semibold">{zoneName(z.zone)}</th>
                <td className="py-2 pr-3">
                  <div className="h-3 overflow-hidden rounded-full bg-line" aria-hidden>
                    <div className="h-full" style={{ width: `${(100 * z.done) / z.total}%`, background: STATUS_COLOR.HIJAU }} />
                  </div>
                </td>
                <td className="w-40 py-2 text-right tabular-nums">{z.done} dari {z.total} desa</td>
              </tr>
            ))}
          </tbody>
        </table>

        <h2 className="mt-8 font-display text-xl font-bold">Desa yang mengonfirmasi ({answered.length})</h2>
        {answered.length === 0 ? (
          <p className="mt-2 text-sm text-muted">Belum ada desa yang mengonfirmasi.</p>
        ) : (
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-muted">
                <th className="py-2 pr-3 font-semibold">Desa</th><th className="pr-3 font-semibold">Zona</th>
                <th className="pr-3 font-semibold">Kartu terkirim</th><th className="pr-3 font-semibold">Konfirmasi pertama</th>
                <th className="font-semibold">Status</th>
              </tr>
            </thead>
            <tbody>
              {answered.map((v) => (
                <tr key={v.kode} data-testid="report-village" className="border-b border-line align-top">
                  <td className="py-1.5 pr-3"><span className="font-semibold">{v.nama}</span> <span className="text-muted">· Kec. {v.kecamatan}</span></td>
                  <td className="pr-3">{zoneName(v.zone)}</td>
                  <td className="pr-3 tabular-nums">{formatClock(v.first_sent_at)}</td>
                  <td className="pr-3 tabular-nums">
                    {formatClock(confirmedAt(v))}
                    {confirmedAt(v) === v.phone_confirmed_at && <span className="block text-xs text-muted">lewat telepon</span>}
                  </td>
                  <td>
                    <span className="mr-1.5 inline-block size-2.5 rounded-full" style={{ background: STATUS_COLOR[v.status] }} aria-hidden />
                    {STATUS_LABEL[v.status]}{v.escalation_level ? ` · eskalasi ${v.escalation_level}` : ''}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        <h2 className="mt-8 font-display text-xl font-bold">Belum menjawab ({silent.length} desa)</h2>
        {silent.length === 0 ? (
          <p className="mt-2 text-sm text-muted">Semua desa yang menerima kartu sudah mengonfirmasi.</p>
        ) : (
          <>
            <p className="mt-1 text-sm text-muted">
              {silent.length} desa di {byKecamatan.length} kecamatan. {silent.filter((v) => v.call_count > 0).length} di antaranya sudah ditelepon BPBD
              {silent.some((v) => v.tidak_terjangkau) ? `, ${silent.filter((v) => v.tidak_terjangkau).length} ditandai tidak terjangkau` : ''}.
            </p>
            <dl data-testid="report-silent" className="mt-2 text-sm">
              {byKecamatan.map(([kec, vs]) => (
                <div key={kec} className="border-b border-line py-1.5 sm:flex sm:gap-3">
                  <dt className="font-semibold sm:w-44 sm:shrink-0">Kec. {kec} ({vs.length})</dt>
                  <dd>{vs.map((v) => v.nama).join(', ')}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
        {m.demo_held > 0 && <p className="mt-2 text-xs text-muted">Desa yang ditahan mode demo tidak masuk grafik maupun daftar ini.</p>}

        <details data-testid="report-timeline" className="mt-8">
          <summary className="cursor-pointer font-semibold hover:text-primary">Rantai waktu lengkap ({rest.length} catatan desa)</summary>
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
