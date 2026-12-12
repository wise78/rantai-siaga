import { Check, CheckCircle2, CircleDot, HandHelping, Inbox } from 'lucide-react'
import { useId, useState } from 'react'

export type Action = 1 | 2 | 3 | 9

const STATE_LABEL: Record<string, string> = {
  ANTRE: 'Menunggu dikirim',
  TERKIRIM: 'Belum dikonfirmasi',
  SIAP_KIRIM_DEMO: 'Mode demo (tidak dikirim)',
  DITERIMA: 'Diterima',
  DIKERJAKAN: 'Sedang dikerjakan',
  SELESAI: 'Selesai',
}
const RANK: Record<string, number> = { ANTRE: 0, TERKIRIM: 1, SIAP_KIRIM_DEMO: 1, DITERIMA: 2, DIKERJAKAN: 3, SELESAI: 4 }

type Props = {
  title: string
  actions: string[]
  sumber: string
  rekomendasiAsli: string | null
  reason: string
  state: string
  help: boolean
  busy?: boolean
  pending?: Action | null // the action being sent right now: its button says so
  error?: string | null
  onAction: (action: Action) => void
}

export function ActionCard({ title, actions, sumber, rekomendasiAsli, reason, state, help, busy, pending, error, onAction }: Props) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const rank = RANK[state] ?? 0
  const buttons: { action: Action; label: string; icon: typeof Inbox; done: boolean }[] = [
    { action: 1, label: 'Diterima', icon: Inbox, done: rank >= 2 },
    { action: 2, label: 'Sedang dikerjakan', icon: CircleDot, done: rank >= 3 },
    { action: 3, label: 'Selesai', icon: CheckCircle2, done: rank >= 4 },
  ]
  return (
    <section className="space-y-4">
      <div>
        <h3 className="text-lg font-bold text-ink">{title}</h3>
        <p className="mt-1 text-sm text-muted">{reason}</p>
      </div>

      <div className="rounded-lg border border-line bg-surface">
        <button
          type="button"
          className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-semibold text-ink"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((v) => !v)}
        >
          Rekomendasi PVMBG (teks asli)
          <span className="text-muted">{open ? 'Tutup' : 'Buka'}</span>
        </button>
        {open && (
          <pre id={panelId} className="whitespace-pre-wrap border-t border-line px-4 py-3 font-sans text-sm leading-relaxed text-ink">
            {rekomendasiAsli || 'PVMBG belum menerbitkan rekomendasi untuk kejadian ini.'}
          </pre>
        )}
      </div>

      <div>
        <p className="text-sm font-semibold text-ink">Panduan tindakan lokal untuk peran Anda</p>
        <ul className="mt-2 space-y-2">
          {actions.map((a) => (
            <li key={a} className="flex gap-2 text-base leading-snug text-ink">
              <span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
              {a}
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs text-muted">
          Disusun dari dokumen Renkon/SOP, bukan rekomendasi PVMBG. Sumber: {sumber}
        </p>
      </div>

      <div>
        <p className="mb-2 text-sm text-muted" aria-live="polite">
          Status Anda: <strong className="text-ink">{STATE_LABEL[state] ?? state}</strong>
          {help && <strong className="text-help"> · bantuan diminta</strong>}
        </p>
        <div className="grid grid-cols-3 gap-2">
          {buttons.map(({ action, label, icon: Icon, done }) => (
            <button
              key={action}
              type="button"
              disabled={busy || done}
              onClick={() => onAction(action)}
              className={`flex min-h-14 flex-col items-center justify-center gap-1 rounded-lg border px-2 text-sm font-semibold focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-primary ${
                done ? 'border-ok bg-ok/10 text-ok' : 'border-primary bg-surface text-primary'
              }`}
            >
              {done ? <Check size={20} aria-hidden /> : <Icon size={20} aria-hidden />}
              {pending === action ? 'Mengirim…' : label}
            </button>
          ))}
        </div>
        <button
          type="button"
          disabled={busy || help}
          onClick={() => onAction(9)}
          className="mt-2 flex min-h-12 w-full items-center justify-center gap-2 rounded-lg border-2 border-help font-semibold text-help focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-help disabled:opacity-60"
        >
          <HandHelping size={20} aria-hidden /> {pending === 9 ? 'Mengirim…' : 'Butuh bantuan'}
        </button>
        {error && <p role="alert" className="mt-2 text-sm font-semibold text-st-merah">{error}</p>}
      </div>
    </section>
  )
}
