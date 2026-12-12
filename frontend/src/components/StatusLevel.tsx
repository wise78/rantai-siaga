const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
const ROMAN: Record<number, string> = { 1: 'I', 2: 'II', 3: 'III', 4: 'IV' }

/** "2026-12-11" -> "11 Des 2026" (a calendar date from MAGMA, no time zone to convert). */
export function formatDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return y && m && d ? `${d} ${MONTHS[m - 1]} ${y}` : iso
}

const COLOR: Record<number, string> = {
  1: 'bg-level-1 text-white',
  2: 'bg-level-2 text-ink',
  3: 'bg-level-3 text-white',
  4: 'bg-level-4 text-white',
}

/** The level as a hazard-sign plate: the numeral is drawn from MAGMA's integer level, the words stay MAGMA's own. */
export function LevelBlock({ level, className = '' }: { level: number | null; className?: string }) {
  return (
    <span
      aria-hidden
      className={`grid shrink-0 place-items-center rounded-md px-3 font-display text-5xl font-bold leading-none ${COLOR[level ?? 0] ?? 'bg-line text-ink'} ${className}`}
    >
      {ROMAN[level ?? 0] ?? '–'}
    </span>
  )
}

/** Shows the official status text exactly as MAGMA published it; only the colour is derived from the level. */
export function StatusLevel({ level, text, since, size = 'md' }: { level: number | null; text: string; since?: string | null; size?: 'md' | 'lg' }) {
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <span
        className={`rounded-md px-2.5 py-1 font-bold tabular-nums ${COLOR[level ?? 0] ?? 'bg-line text-ink'} ${
          size === 'lg' ? 'text-2xl md:text-3xl' : 'text-base'
        }`}
      >
        {text}
      </span>
      {/* status-date gives the date of MAGMA's latest report, not the day the level began */}
      {since && <span className="text-sm text-muted">laporan terakhir {formatDate(since)}</span>}
    </div>
  )
}
