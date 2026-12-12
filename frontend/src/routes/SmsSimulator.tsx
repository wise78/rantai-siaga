import { useEffect, useState } from 'react'
import { ApiError, apiGet, apiPost } from '../lib/api'
import { formatClock } from '../lib/time'

type Msg = { id: number; phone: string; body: string; segments?: number; result?: string | null; at: string }
type Sim = { outbox: Msg[]; inbox: Msg[]; people?: Record<string, { desa: string; kecamatan: string; role: string }> }
const ROLE: Record<string, string> = { KADES: 'Kepala desa', RELAWAN: 'Relawan', NAKES: 'Nakes', TAKMIR: 'Takmir', CADANGAN: 'Sekdes', CAMAT: 'Camat' }
const SHOWN = 8

export function SmsSimulator({ drillId, version, onChange }: { drillId: number; version: number; onChange: () => void }) {
  const [sim, setSim] = useState<Sim | null>(null)
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [sending, setSending] = useState<string | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [chosen, setChosen] = useState<string | null>(null)
  const [query, setQuery] = useState('')

  useEffect(() => {
    apiGet<Sim>(`/api/sim/sms?drill_run_id=${drillId}`).then((s) => { setSim(s); setFailed(false) }).catch(() => setFailed(true))
  }, [drillId, version, attempt])

  if (!sim) {
    return failed ? (
      <div role="alert" className="flex items-center gap-3 text-sm font-semibold text-st-merah">
        SMS belum bisa dimuat.
        <button onClick={() => setAttempt((n) => n + 1)} className="rounded-md border border-primary px-2 py-0.5 text-primary">Coba lagi</button>
      </div>
    ) : <p className="text-muted">Memuat SMS…</p>
  }
  const phones = [...new Set(sim.outbox.map((m) => m.phone))]
  if (phones.length === 0) return <p className="text-muted">Belum ada SMS terkirim di latihan ini.</p>
  const who = (phone: string) => {
    const p = sim.people?.[phone]
    return p ? `${p.desa} · ${(ROLE[p.role] ?? p.role).toLowerCase()}` : phone
  }
  const phone = chosen && phones.includes(chosen) ? chosen : phones[0]
  const q = query.trim().toLowerCase()
  const matches = q ? phones.filter((p) => `${who(p)} ${sim.people?.[p]?.kecamatan ?? ''}`.toLowerCase().includes(q)) : phones

  async function reply(phone: string) {
    const text = (drafts[phone] ?? '').trim()
    if (!text || sending) return
    setSending(phone)
    setErrors((e) => ({ ...e, [phone]: '' }))
    try {
      await apiPost('/api/sim/sms/reply', { phone, text, drill_run_id: drillId })
      setDrafts((d) => ({ ...d, [phone]: '' }))
      onChange()
    } catch (err) {
      setErrors((e) => ({ ...e, [phone]: err instanceof ApiError ? err.message : 'Balasan belum terkirim. Coba lagi.' }))
    } finally {
      setSending(null)
    }
  }

  const thread = [
    ...sim.outbox.filter((m) => m.phone === phone).map((m) => ({ ...m, dir: 'out' as const })),
    ...sim.inbox.filter((m) => m.phone === phone).map((m) => ({ ...m, dir: 'in' as const })),
  ].sort((a, b) => a.at.localeCompare(b.at))

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">
        SMS persis seperti yang diterima desa tanpa internet. Balasan diproses oleh parser yang sama dengan SMS sungguhan.
      </p>
      <div>
        <label className="block text-sm font-semibold">
          Cari desa atau kecamatan
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="mis. Kepuharjo" className="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2 font-normal" />
        </label>
        <p className="mt-1 text-xs text-muted" role="status">
          {matches.length === 0 ? 'Tidak ada desa yang cocok.' : `${matches.length} nomor menerima SMS${matches.length > SHOWN ? `, ${SHOWN} pertama ditampilkan. Ketik nama untuk mempersempit.` : '.'}`}
        </p>
        <ul aria-label="Pilih percakapan" className="mt-1 flex flex-wrap gap-2">
          {matches.slice(0, SHOWN).map((p) => (
            <li key={p}>
              <button onClick={() => setChosen(p)} aria-pressed={p === phone}
                className={`rounded-full border px-3 py-1 text-xs font-semibold ${p === phone ? 'border-basalt bg-basalt text-white' : 'border-line bg-surface hover:bg-paper'}`}>
                {who(p)}
              </button>
            </li>
          ))}
        </ul>
      </div>
      <section data-testid="sms-thread" className="rounded-xl border border-line bg-surface p-4">
        <p className="text-sm font-semibold">{who(phone)}</p>
        <p className="text-xs text-muted">{phone}</p>
        <ul className="mt-2 space-y-2">
          {thread.map((m) => (
            <li key={`${m.dir}${m.id}`} className={`max-w-[90%] rounded-lg px-3 py-2 text-sm ${m.dir === 'out' ? 'bg-paper' : 'ml-auto bg-primary text-white'}`}>
              {m.body}
              <span className="mt-1 block text-xs opacity-70">
                {formatClock(m.at)}
                {m.segments ? ` · ${m.segments} SMS` : ''}
                {m.result ? ` · ${m.result}` : ''}
              </span>
            </li>
          ))}
        </ul>
        <form className="mt-3 flex gap-2" onSubmit={(e) => (e.preventDefault(), reply(phone))}>
          <label className="sr-only" htmlFor={`r-${phone}`}>Balasan SMS</label>
          <input
            id={`r-${phone}`}
            aria-label="Balasan SMS"
            maxLength={160}
            value={drafts[phone] ?? ''}
            onChange={(e) => setDrafts((d) => ({ ...d, [phone]: e.target.value }))}
            placeholder="1, 2, 3 atau 9"
            className="flex-1 rounded-lg border border-line px-3 py-2"
          />
          <button disabled={sending !== null} className="rounded-lg bg-primary px-4 py-2 font-semibold text-white disabled:opacity-60">
            {sending === phone ? 'Mengirim…' : 'Kirim balasan'}
          </button>
        </form>
        {errors[phone] && <p role="alert" className="mt-2 text-sm font-semibold text-st-merah">{errors[phone]}</p>}
      </section>
    </div>
  )
}
