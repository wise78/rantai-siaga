import { STATUS_COLOR, STATUS_LABEL, type VillageRow } from '../lib/types'

export type Status = VillageRow['status']
// Most urgent first: a village that asked for help, then one that has not answered, then the rest.
export const STATUS_ORDER: Status[] = ['UNGU', 'MERAH', 'KUNING', 'HIJAU', 'ABU', 'TANPA_KONTAK']

/** One bar for the whole picture, and the same numbers as filter chips for the list below it. */
export function StatusBar({ counts, active, onPick }: { counts: Record<Status, number>; active: Status | null; onPick: (s: Status | null) => void }) {
  const present = STATUS_ORDER.filter((s) => counts[s] > 0)
  const total = present.reduce((n, s) => n + counts[s], 0)
  if (total === 0) return null
  const chip = (on: boolean) =>
    `flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm font-semibold ${on ? 'border-basalt bg-basalt text-white' : 'border-line bg-surface text-ink hover:bg-paper'}`
  return (
    <div>
      <div role="img" aria-label={`Status ${total} desa: ${present.map((s) => `${counts[s]} ${STATUS_LABEL[s].toLowerCase()}`).join(', ')}`}
        className="flex h-3 overflow-hidden rounded-full bg-line">
        {present.map((s) => <span key={s} style={{ width: `${(100 * counts[s]) / total}%`, background: STATUS_COLOR[s] }} />)}
      </div>
      <div role="group" aria-label="Saring desa menurut status" className="mt-3 flex flex-wrap gap-2">
        <button aria-pressed={active === null} onClick={() => onPick(null)} className={chip(active === null)}>
          Semua <span className="tabular-nums">{total}</span>
        </button>
        {present.map((s) => (
          <button key={s} aria-pressed={active === s} onClick={() => onPick(active === s ? null : s)} className={chip(active === s)}>
            <span aria-hidden className="h-2.5 w-2.5 rounded-full" style={{ background: STATUS_COLOR[s] }} />
            {STATUS_LABEL[s]} <span className="tabular-nums">{counts[s]}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
