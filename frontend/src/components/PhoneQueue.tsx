import { PhoneCall } from 'lucide-react'
import { useState } from 'react'
import { ApiError, apiPost } from '../lib/api'
import { formatClock } from '../lib/time'
import { CALL_LABEL, type CallOutcome, type Overview } from '../lib/types'

type Item = Overview['phone_queue'][number]
const SHOWN = 3
const ROLE: Record<string, string> = { KADES: 'Kepala desa', CADANGAN: 'Sekdes', CAMAT: 'Camat' }
const OUTCOMES: CallOutcome[] = ['TERSAMBUNG', 'TIDAK_DIANGKAT', 'NOMOR_SALAH']

/** Villages BPBD must call, with a way to write down how each call went. "Tersambung" closes that village's chain. */
export function PhoneQueue({ queue, onRecorded, onOpen }: { queue: Item[]; onRecorded: () => void; onOpen: (kode: string) => void }) {
  const [all, setAll] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<{ kode: string; message: string } | null>(null)
  if (queue.length === 0) return null

  async function record(v: Item, outcome: CallOutcome) {
    if (busy) return
    setBusy(`${v.kode}:${outcome}`)
    setError(null)
    try {
      await apiPost(`/api/bpbd/alerts/${v.alert_id}/call`, { outcome })
      onRecorded()
    } catch (e) {
      setError({ kode: v.kode, message: e instanceof ApiError ? e.message : 'Hasil telepon belum tersimpan. Coba lagi.' })
    } finally {
      setBusy(null)
    }
  }

  const shown = all ? queue : queue.slice(0, SHOWN)
  return (
    <section data-testid="phone-queue" className="rounded-xl border-2 border-st-merah bg-surface p-4">
      <h2 className="flex items-center gap-2 font-bold text-st-merah"><PhoneCall size={18} aria-hidden /> Telepon sekarang <span className="tabular-nums">({queue.length})</span></h2>
      <p className="mt-1 text-xs text-muted">Catat hasil tiap telepon. “Tersambung” menutup rantai desa itu; hasil lain tetap di antrean dan masuk laporan.</p>
      <ul className="mt-3 divide-y divide-line text-sm">
        {shown.map((v) => (
          <li key={v.kode} className="py-3 first:pt-0">
            <div className="flex items-baseline justify-between gap-3">
              <button onClick={() => onOpen(v.kode)} className="font-semibold underline">{v.nama}</button>
              <span className="text-xs text-muted">eskalasi tahap {v.escalation_level}</span>
            </div>
            <p className="mt-1 flex flex-wrap gap-x-3">
              {v.contacts.map((c) => (
                <a key={c.phone} className="font-semibold text-primary underline" href={`tel:${c.phone}`}>{(ROLE[c.role] ?? c.role).toLowerCase()} {c.phone}</a>
              ))}
            </p>
            {v.last_call && (
              <p className="mt-1 text-xs text-muted">
                Terakhir: {CALL_LABEL[v.last_call.outcome].toLowerCase()} pukul {formatClock(v.last_call.at)} · {v.call_count} kali dihubungi
              </p>
            )}
            <div role="group" aria-label={`Hasil telepon ke ${v.nama}`} className="mt-2 flex flex-wrap gap-2">
              {OUTCOMES.map((o) => (
                <button key={o} onClick={() => record(v, o)} disabled={busy !== null} aria-busy={busy === `${v.kode}:${o}`} aria-label={`${CALL_LABEL[o]}: ${v.nama}`}
                  className="rounded-md border border-primary px-2.5 py-1 text-xs font-semibold text-primary hover:bg-paper disabled:opacity-60">
                  {busy === `${v.kode}:${o}` ? 'Menyimpan…' : CALL_LABEL[o]}
                </button>
              ))}
            </div>
            {error?.kode === v.kode && <p role="alert" className="mt-2 text-xs font-semibold text-st-merah">{error.message}</p>}
          </li>
        ))}
      </ul>
      {queue.length > SHOWN && (
        <button onClick={() => setAll((a) => !a)} className="mt-2 text-sm font-semibold text-primary underline">
          {all ? 'Tampilkan lebih sedikit' : `Tampilkan semua ${queue.length} desa`}
        </button>
      )}
    </section>
  )
}
