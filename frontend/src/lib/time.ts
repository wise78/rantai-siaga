const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
const OFFSET: Record<string, number> = { WIB: 7, WITA: 8, WIT: 9 }

/** "11 Des 2026 14:10 WIB" — same format as the backend attribution text. */
export function formatLocal(iso: string | null | undefined, tz = 'WIB'): string {
  if (!iso) return 'tidak tersedia'
  const d = new Date(new Date(iso).getTime() + (OFFSET[tz] ?? 7) * 3600_000)
  const hh = String(d.getUTCHours()).padStart(2, '0')
  const mm = String(d.getUTCMinutes()).padStart(2, '0')
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()} ${hh}:${mm} ${tz}`
}

export function formatClock(iso: string | null | undefined, tz = 'WIB'): string {
  return iso ? formatLocal(iso, tz).split(' ').slice(3).join(' ') : '—'
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—'
  if (seconds < 60) return `${seconds} detik`
  const m = Math.round(seconds / 60)
  return m < 60 ? `${m} menit` : `${Math.floor(m / 60)} jam ${m % 60} menit`
}
