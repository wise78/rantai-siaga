import { useEffect, useState } from 'react'
import { apiGet, apiPost } from '../lib/api'
import { formatClock } from '../lib/time'

type Msg = { id: number; phone: string; body: string; segments?: number; result?: string | null; at: string }
type Sim = { outbox: Msg[]; inbox: Msg[] }

export function SmsSimulator({ drillId, version, onChange }: { drillId: number; version: number; onChange: () => void }) {
  const [sim, setSim] = useState<Sim | null>(null)
  const [drafts, setDrafts] = useState<Record<string, string>>({})

  useEffect(() => {
    apiGet<Sim>(`/api/sim/sms?drill_run_id=${drillId}`).then(setSim).catch(() => setSim(null))
  }, [drillId, version])

  if (!sim) return <p className="text-muted">Memuat SMS…</p>
  const phones = [...new Set(sim.outbox.map((m) => m.phone))].slice(0, 30)
  if (phones.length === 0) return <p className="text-muted">Belum ada SMS terkirim di latihan ini.</p>

  async function reply(phone: string) {
    const text = (drafts[phone] ?? '').trim()
    if (!text) return
    await apiPost('/api/sim/sms/reply', { phone, text, drill_run_id: drillId })
    setDrafts((d) => ({ ...d, [phone]: '' }))
    onChange()
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">
        SMS persis seperti yang diterima desa tanpa internet. Balasan diproses oleh parser yang sama dengan SMS sungguhan.
      </p>
      {phones.map((phone) => {
        const thread = [
          ...sim.outbox.filter((m) => m.phone === phone).map((m) => ({ ...m, dir: 'out' as const })),
          ...sim.inbox.filter((m) => m.phone === phone).map((m) => ({ ...m, dir: 'in' as const })),
        ].sort((a, b) => a.at.localeCompare(b.at))
        return (
          <section key={phone} data-testid="sms-thread" className="rounded-xl border border-line bg-surface p-4">
            <p className="text-sm font-semibold">{phone}</p>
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
              <button className="rounded-lg bg-primary px-4 py-2 font-semibold text-white">Kirim balasan</button>
            </form>
          </section>
        )
      })}
    </div>
  )
}
