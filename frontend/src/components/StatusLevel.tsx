const COLOR: Record<number, string> = {
  1: 'bg-level-1 text-white',
  2: 'bg-level-2 text-ink',
  3: 'bg-level-3 text-white',
  4: 'bg-level-4 text-white',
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
      {since && <span className="text-sm text-muted">berlaku sejak {since}</span>}
    </div>
  )
}
