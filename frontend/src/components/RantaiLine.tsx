/** The signature element: the warning chain, each link with its own time. */
export type Link = { label: string; detail: string; time?: string | null; state: 'done' | 'waiting' | 'missing' }

const DOT: Record<Link['state'], string> = {
  done: 'bg-primary border-primary',
  waiting: 'bg-surface border-st-kuning',
  missing: 'bg-surface border-line',
}

export function RantaiLine({ links, vertical = false }: { links: Link[]; vertical?: boolean }) {
  const h = !vertical
  return (
    <ol className={`grid gap-0 ${h ? 'md:grid-cols-5' : ''}`}>
      {links.map((link, i) => (
        <li key={link.label} className={`relative flex gap-3 pb-6 ${h ? 'md:flex-col md:gap-2 md:pb-0 md:pr-4' : ''}`}>
          {i < links.length - 1 && (
            <span
              aria-hidden
              className={`absolute left-[11px] top-6 h-[calc(100%-1rem)] w-[3px] ${h ? 'md:left-6 md:top-[10px] md:h-[3px] md:w-[calc(100%-1rem)]' : ''} ${
                link.state === 'done' ? 'bg-primary' : 'bg-line'
              }`}
            />
          )}
          <span aria-hidden className={`relative z-10 mt-0.5 h-6 w-6 shrink-0 rounded-full border-[3px] ${DOT[link.state]}`} />
          <div>
            <p className="font-bold text-ink">{link.label}</p>
            <p className="text-sm text-muted">{link.detail}</p>
            {link.time !== undefined && (
              <p className="mt-0.5 text-sm font-semibold tabular-nums text-ink">{link.time ?? 'belum'}</p>
            )}
          </div>
        </li>
      ))}
    </ol>
  )
}
