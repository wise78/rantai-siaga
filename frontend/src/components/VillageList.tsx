import { Search } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { STATUS_COLOR, STATUS_LABEL, type VillageRow } from '../lib/types'
import { STATUS_ORDER, type Status } from './StatusBar'

const SHOWN = 60

/** Most urgent first; within a status the village escalated furthest, then by name. */
export function sortByUrgency(villages: VillageRow[]): VillageRow[] {
  return [...villages].sort(
    (a, b) =>
      STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status) ||
      b.escalation_level - a.escalation_level ||
      a.nama.localeCompare(b.nama, 'id'),
  )
}

export function VillageList({ villages, selected, filter, onSelect }: { villages: VillageRow[]; selected: string | null; filter: Status | null; onSelect: (kode: string) => void }) {
  const [query, setQuery] = useState('')
  const [all, setAll] = useState(false)
  const rows = useMemo(() => {
    const q = query.trim().toLowerCase()
    return sortByUrgency(villages).filter((v) => (!filter || v.status === filter) && (!q || `${v.nama} ${v.kecamatan}`.toLowerCase().includes(q)))
  }, [villages, filter, query])
  const shown = all ? rows : rows.slice(0, SHOWN)
  const list = useRef<HTMLUListElement>(null)
  // A village picked on the map must be in the list too: open the rest of the rows, then bring its row into view.
  useEffect(() => {
    if (selected && rows.findIndex((v) => v.kode === selected) >= SHOWN) setAll(true)
  }, [selected, rows])
  useEffect(() => {
    const ul = list.current
    const row = ul?.querySelector<HTMLElement>('[aria-current="true"]')?.closest('li')
    if (ul && row && (row.offsetTop < ul.scrollTop || row.offsetTop + row.offsetHeight > ul.scrollTop + ul.clientHeight)) ul.scrollTop = row.offsetTop - ul.clientHeight / 2
  }, [selected, all])
  return (
    <div>
      <label className="relative block">
        <span className="sr-only">Cari desa atau kecamatan</span>
        <Search size={16} aria-hidden className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Cari desa atau kecamatan"
          className="w-full rounded-lg border border-line bg-surface py-2 pl-9 pr-3 text-sm" />
      </label>
      <ul ref={list} className="relative mt-2 max-h-[560px] divide-y divide-line overflow-auto rounded-xl border border-line bg-surface lg:max-h-none lg:overflow-visible">
        {villages.length === 0 && <li className="p-4 text-sm text-muted">Belum ada desa yang menerima kartu tugas.</li>}
        {villages.length > 0 && rows.length === 0 && <li className="p-4 text-sm text-muted">Tidak ada desa yang cocok dengan saringan ini.</li>}
        {shown.map((v) => (
          <li key={v.kode} data-testid="village-row">
            <button onClick={() => onSelect(v.kode)} aria-current={v.kode === selected ? 'true' : undefined}
              className={`flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left hover:bg-paper ${v.kode === selected ? 'bg-paper shadow-[inset_4px_0_0_#0f5c6e]' : ''}`}>
              <span>
                <span className="font-semibold">{v.nama}</span>
                <span className="block text-xs text-muted">Kec. {v.kecamatan} · {v.zone.replace('_', '/')}</span>
              </span>
              <span className="shrink-0 text-right text-sm">
                <span className="flex items-center justify-end gap-2">
                  <span aria-hidden className="h-3 w-3 rounded-full" style={{ background: STATUS_COLOR[v.status] }} />
                  {STATUS_LABEL[v.status]}
                </span>
                {(v.phone_confirmed || v.escalation_level > 0) && (
                  <span className="block text-xs text-muted">
                    {v.phone_confirmed ? 'dikonfirmasi lewat telepon' : `eskalasi tahap ${v.escalation_level}`}
                  </span>
                )}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {rows.length > SHOWN && !all && (
        <button onClick={() => setAll(true)} className="link mt-2 text-sm font-semibold">Tampilkan semua {rows.length} desa</button>
      )}
    </div>
  )
}
