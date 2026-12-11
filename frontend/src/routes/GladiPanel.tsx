import { useEffect, useState } from 'react'
import { apiGet } from '../lib/api'

type Village = { kode: string; nama: string; kecamatan: string; contacts: { id: number; role: string; nama: string; phone: string; link: string }[] }
const ROLE: Record<string, string> = { KADES: 'Kepala desa', RELAWAN: 'Relawan', NAKES: 'Nakes', TAKMIR: 'Takmir', CADANGAN: 'Sekdes', CAMAT: 'Camat' }

const SHOWN = 40

export function GladiContacts({ drillId }: { drillId: number }) {
  const [villages, setVillages] = useState<Village[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [query, setQuery] = useState('')
  useEffect(() => {
    apiGet<Village[]>(`/api/gladi/${drillId}/contacts`).then((v) => { setVillages(v); setFailed(false) }).catch(() => setFailed(true))
  }, [drillId, attempt])
  if (!villages) {
    return failed ? (
      <div role="alert" className="flex items-center gap-3 text-sm font-semibold text-st-merah">
        Daftar petugas belum bisa dimuat.
        <button onClick={() => setAttempt((n) => n + 1)} className="rounded-md border border-primary px-2 py-0.5 text-primary">Coba lagi</button>
      </div>
    ) : <p className="text-muted">Memuat petugas…</p>
  }
  const q = query.trim().toLowerCase()
  const matches = q ? villages.filter((v) => `${v.nama} ${v.kecamatan}`.toLowerCase().includes(q)) : villages
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">Buka kartu sebagai petugas simulasi untuk mencoba sisi desa. Tautan terbuka di tab baru.</p>
      <label className="block text-sm font-semibold">
        Cari desa atau kecamatan
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="mis. Wanurejo" className="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2 font-normal" />
      </label>
      <p className="text-xs text-muted" role="status">
        {matches.length === 0 ? 'Tidak ada desa yang cocok.' : `Menampilkan ${Math.min(SHOWN, matches.length)} dari ${matches.length} desa${matches.length > SHOWN ? '. Ketik nama untuk mempersempit.' : '.'}`}
      </p>
      {matches.slice(0, SHOWN).map((v) => (
        <section key={v.kode} data-testid="gladi-village" className="rounded-lg border border-line bg-surface p-3">
          <p className="font-semibold" data-testid="village-name">{v.nama}</p>
          <p className="text-xs text-muted">Kec. {v.kecamatan}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {v.contacts
              .filter((c) => ['KADES', 'RELAWAN', 'NAKES', 'TAKMIR'].includes(c.role))
              .map((c) => (
                <a key={c.id} href={c.link} target="_blank" rel="noopener" className="rounded-md border border-primary px-2.5 py-1 text-sm font-semibold text-primary">
                  Buka sebagai {ROLE[c.role] ?? c.role}
                </a>
              ))}
          </div>
        </section>
      ))}
    </div>
  )
}
