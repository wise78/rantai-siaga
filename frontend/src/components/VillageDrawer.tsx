import { type ReactNode, useEffect, useRef, useState } from 'react'
import { apiGet } from '../lib/api'
import { formatClock } from '../lib/time'
import type { EventView } from '../lib/types'
import { RantaiLine } from './RantaiLine'
import { StaleBadge } from './StaleBadge'
import { SumberMagma } from './SumberMagma'

type Detail = {
  desa: { kode: string; nama: string; kecamatan: string; kabupaten: string }
  profile: { krb: Record<string, number>; gm_max: string | null; gm_forecast: { month: string; zona_perki_max: string | null } | null }
  alerts: { id: number; zone: string; reason: string; created_at: string; escalation_level: number }[]
  deliveries: { id: number; alert_id: number; role: string; state: string; sent_at: string | null; ack_at: string | null; help_at: string | null }[]
}
const ROLE: Record<string, string> = { KADES: 'Kepala desa', RELAWAN: 'Relawan', NAKES: 'Nakes', TAKMIR: 'Takmir', CADANGAN: 'Sekdes', CAMAT: 'Camat' }

export function VillageDrawer({ kode, event, version, onClose }: { kode: string; event?: EventView; version: number; onClose: () => void }) {
  const [d, setD] = useState<Detail | null>(null)
  const [failed, setFailed] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    apiGet<Detail>(`/api/bpbd/desa/${kode}`).then((x) => { setD(x); setFailed(false) }).catch(() => setFailed(true))
  }, [kode, version])
  // The panel sits in the right column; bring it into view when a village is chosen from the map or the list.
  useEffect(() => {
    box.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [kode])
  const shell = (children: ReactNode) => (
    <div ref={box} className="scroll-mt-4">{children}</div>
  )
  if (!d || d.desa.kode !== kode) {
    return shell(
      <aside className="rounded-xl border border-line bg-surface p-5" aria-label="Detail desa">
        {failed ? (
          <div className="flex items-center justify-between gap-3">
            <p role="alert" className="text-sm font-semibold text-st-merah">Detail desa belum bisa dimuat.</p>
            <button onClick={onClose} className="rounded-md px-2 py-1 text-sm font-semibold text-primary transition-colors hover:bg-primary/10">Tutup</button>
          </div>
        ) : (
          <p role="status" className="text-sm text-muted">Memuat detail desa…</p>
        )}
      </aside>,
    )
  }
  const alert = d.alerts[0]
  const dels = d.deliveries.filter((x) => x.alert_id === alert?.id)
  const sent = dels.map((x) => x.sent_at).filter(Boolean).sort()[0] ?? null
  const ack = dels.filter((x) => ['KADES', 'RELAWAN'].includes(x.role)).map((x) => x.ack_at).filter(Boolean).sort()[0] ?? null
  return shell(
    <aside data-testid="village-drawer" className="rounded-xl border border-line bg-surface p-5" aria-label={`Detail desa ${d.desa.nama}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">{d.desa.nama}</h2>
          <p className="text-sm text-muted">Kec. {d.desa.kecamatan}, {d.desa.kabupaten}</p>
        </div>
        <button onClick={onClose} className="rounded-md px-2 py-1 text-sm font-semibold text-primary transition-colors hover:bg-primary/10">Tutup</button>
      </div>
      <p className="mt-3 text-sm">
        Profil bahaya (MAGMA, 5 titik sampel):{' '}
        {Object.entries(d.profile.krb).map(([k, v]) => `KRB ${'I'.repeat(v)} ${k.charAt(0)}${k.slice(1).toLowerCase()}`).join(', ') || 'di luar KRB'}
        {d.profile.gm_max ? ` · kerentanan gerakan tanah ${d.profile.gm_max}` : ''}
        {d.profile.gm_forecast?.zona_perki_max ? ` · prakiraan ${d.profile.gm_forecast.month}: ${d.profile.gm_forecast.zona_perki_max}` : ''}
      </p>
      {!alert && <p className="mt-3 text-sm text-muted">Desa ini belum menerima kartu tugas pada kejadian yang sedang ditampilkan.</p>}
      {alert && (
        <>
          <div className="mt-5">
            <RantaiLine
              vertical
              links={[
                { label: 'MAGMA', detail: event?.title ?? 'Kejadian', time: formatClock(event?.published_at ?? event?.fetched_at), state: 'done' },
                { label: 'Rantai Siaga', detail: 'Desa ditetapkan', time: formatClock(alert.created_at), state: 'done' },
                { label: 'Desa', detail: 'Kartu terkirim', time: sent ? formatClock(sent) : null, state: sent ? 'done' : 'waiting' },
                { label: 'Petugas', detail: 'Konfirmasi pertama', time: ack ? formatClock(ack) : null, state: ack ? 'done' : 'waiting' },
                { label: 'BPBD', detail: alert.escalation_level ? `Eskalasi tahap ${alert.escalation_level}` : 'Memantau', state: ack ? 'done' : 'waiting' },
              ]}
            />
          </div>
          {event && (
            <div className="mt-3 space-y-1">
              <StaleBadge stale={event.stale} fetchedAt={event.fetched_at} />
              <SumberMagma text={event.attribution} />
            </div>
          )}
          <table className="mt-4 w-full text-sm">
            <thead>
              <tr className="text-left text-muted"><th className="py-1 font-semibold">Peran</th><th className="font-semibold">Status</th><th className="font-semibold">Dikonfirmasi</th></tr>
            </thead>
            <tbody>
              {dels.map((x) => (
                <tr key={x.id} className="border-t border-line">
                  <td className="py-1.5">{ROLE[x.role] ?? x.role}</td>
                  <td>{x.state.replace('_', ' ').toLowerCase()}{x.help_at ? ' · minta bantuan' : ''}</td>
                  <td className="tabular-nums">{x.ack_at ? formatClock(x.ack_at) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </aside>,
  )
}
