import { formatDuration } from '../lib/time'
import type { Overview } from '../lib/types'

/** The four headline numbers. A definition list: each tile is a term (dt) with its figure and note (dd). */
export function KpiTiles({ kpi: k }: { kpi: Overview['kpi'] }) {
  const tiles: { label: string; value: string; note: string }[] = [
    { label: 'Desa sudah konfirmasi', value: String(k.reached_villages), note: `dari ${k.villages_targeted} desa (${k.reached_pct}%)${k.phone_confirmed ? ` · ${k.phone_confirmed} lewat telepon` : ''}` },
    { label: 'Median waktu konfirmasi', value: formatDuration(k.median_ack_s), note: k.acked_villages ? `${k.acked_villages} desa menjawab` : 'belum ada yang menjawab' },
    { label: 'Desa dieskalasi', value: String(k.escalated_villages), note: 'belum menjawab sampai batas waktu' },
    { label: 'Minta bantuan', value: String(k.help_requests), note: k.help_requests ? 'perlu tindak lanjut' : 'tidak ada' },
  ]
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-4">
      {tiles.map((t) => (
        <div key={t.label} className="bg-surface px-4 py-3">
          <dt className="text-xs text-muted">{t.label}</dt>
          <dd className="font-display text-3xl font-bold tabular-nums">{t.value}</dd>
          <dd className="text-xs text-muted">{t.note}</dd>
        </div>
      ))}
    </dl>
  )
}
