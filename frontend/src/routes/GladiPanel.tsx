import { useEffect, useState } from 'react'
import { apiGet } from '../lib/api'

type Village = { kode: string; nama: string; kecamatan: string; contacts: { id: number; role: string; nama: string; phone: string; link: string }[] }
const ROLE: Record<string, string> = { KADES: 'Kepala desa', RELAWAN: 'Relawan', NAKES: 'Nakes', TAKMIR: 'Takmir', CADANGAN: 'Sekdes', CAMAT: 'Camat' }

export function GladiContacts({ drillId }: { drillId: number }) {
  const [villages, setVillages] = useState<Village[] | null>(null)
  useEffect(() => {
    apiGet<Village[]>(`/api/gladi/${drillId}/contacts`).then(setVillages).catch(() => setVillages([]))
  }, [drillId])
  if (!villages) return <p className="text-muted">Memuat petugas…</p>
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">Buka kartu sebagai petugas simulasi untuk mencoba sisi desa. Tautan terbuka di tab baru.</p>
      {villages.slice(0, 40).map((v) => (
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
