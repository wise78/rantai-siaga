import { formatLocal } from '../lib/time'

/** Rule 8.4: cached data must not look current once it is old. */
export function StaleBadge({ stale, fetchedAt, tone = 'light' }: { stale: boolean; fetchedAt: string | null; tone?: 'light' | 'dark' }) {
  if (!stale) return null
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${tone === 'dark' ? 'text-amber-200' : 'text-drill'}`}>
      <span aria-hidden className="size-2 rounded-full bg-st-kuning" />
      Kedaluwarsa · diambil {formatLocal(fetchedAt)}
    </span>
  )
}
