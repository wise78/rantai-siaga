import { Check, CheckCircle2, CircleDot, HandHelping, Inbox } from 'lucide-react'
import { type ReactNode, useId, useState } from 'react'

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
  lead?: ReactNode // above the title, in the information pane
  footer?: ReactNode // below the guidance, in the information pane
  refCode?: string // the card's SMS reference code, for the reply hint
}

export function ActionCard({ title, actions, sumber, rekomendasiAsli, reason, state, help, busy, pending, error, onAction, lead, footer, refCode }: Props) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const responseId = useId()
  const rank = RANK[state] ?? 0
  const buttons: { action: Action; label: string; icon: typeof Inbox; done: boolean }[] = [
    { action: 1, label: 'Diterima', icon: Inbox, done: rank >= 2 },
    { action: 2, label: 'Sedang dikerjakan', icon: CircleDot, done: rank >= 3 },
    { action: 3, label: 'Selesai', icon: CheckCircle2, done: rank >= 4 },
  ]
  // Phone: one column, the information and then the response. Desktop: the response sits beside the information.
  return (
    <section className="lg:grid lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <div className="space-y-4 p-5 lg:p-7">
        {lead}
        <div>
          <h3 className="text-lg font-bold text-ink">{title}</h3>
          <p className="mt-1 text-sm text-muted">{reason}</p>
        </div>

        <div className="rounded-lg border border-line bg-surface">
          <button
            type="button"
            className="flex w-full items-center justify-between rounded-lg px-4 py-3 text-left text-sm font-semibold text-ink transition-colors hover:bg-paper"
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
        {footer}
      </div>

      <section aria-labelledby={responseId} className="border-t border-line bg-paper p-5 lg:border-l lg:border-t-0 lg:p-7">
        <div className="lg:sticky lg:top-6">
          <h3 id={responseId} className="font-display text-xl font-bold text-ink">Tanggapan Anda</h3>
          <p className="mb-3 mt-1 text-sm text-muted" aria-live="polite">
            Status Anda: <strong className="text-ink">{STATE_LABEL[state] ?? state}</strong>
            {help && <strong className="text-help"> · bantuan diminta</strong>}
          </p>
          <div className="grid grid-cols-3 gap-2 lg:grid-cols-1">
            {buttons.map(({ action, label, icon: Icon, done }) => (
              <button
                key={action}
                type="button"
                disabled={busy || done}
                onClick={() => onAction(action)}
                className={`flex min-h-14 flex-col items-center justify-center gap-1 rounded-lg border px-2 text-sm font-semibold lg:min-h-16 lg:flex-row lg:justify-start lg:gap-3 lg:px-4 lg:text-base focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-primary transition-colors active:translate-y-px ${
                  done ? 'border-ok bg-ok/10 text-ok' : 'border-primary bg-surface text-primary hover:bg-primary/10'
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
            className="mt-2 flex min-h-12 w-full items-center justify-center gap-2 rounded-lg border-2 border-help bg-surface font-semibold text-help transition-colors hover:bg-help/10 active:translate-y-px lg:min-h-14 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-help disabled:opacity-60"
          >
            <HandHelping size={20} aria-hidden /> {pending === 9 ? 'Mengirim…' : 'Butuh bantuan'}
          </button>
          {error && <p role="alert" className="mt-2 text-sm font-semibold text-st-merah">{error}</p>}
          {refCode && (
            <p className="mt-4 border-t border-line pt-3 text-sm text-muted">
              Tanpa internet? Balas SMS dari Rantai Siaga dengan angka 1 (terima), 2 (proses), 3 (selesai) atau 9 (bantuan),
              lalu kode ref. Contoh: <strong className="text-ink">1 {refCode}</strong>
            </p>
          )}
        </div>
      </section>
    </section>
  )
}
