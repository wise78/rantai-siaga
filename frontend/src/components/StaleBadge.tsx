import { formatLocal } from '../lib/time'

/** Rule 8.4: cached data must not look current once it is old. */
export function StaleBadge({ stale, fetchedAt }: { stale: boolean; fetchedAt: string | null }) {
  if (!stale) return null
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-line px-2.5 py-0.5 text-xs font-semibold text-ink">
      KEDALUWARSA · diambil {formatLocal(fetchedAt)}
    </span>
  )
}
