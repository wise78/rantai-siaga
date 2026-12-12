import { useState } from 'react'
import { LevelBlock } from './StatusLevel'

type Level = { level: number; nama: string; arti: string }

/** The four official levels as one scale, marked where each watched volcano stands. The definitions are MAGMA's own text. */
export function LevelScale({ levels, current, sumber }: { levels: Level[]; current: { name: string; level: number }[]; sumber: string }) {
  const highest = Math.max(0, ...current.map((c) => c.level))
  const [picked, setPicked] = useState<number>(highest || levels[0]?.level || 1)
  const shown = levels.find((l) => l.level === picked)
  return (
    <div>
      <div role="group" aria-label="Tingkat aktivitas gunung api" className="grid grid-cols-4 gap-2">
        {levels.map((l) => {
          const here = current.filter((c) => c.level === l.level)
          return (
            <button
              key={l.level}
              type="button"
              aria-pressed={picked === l.level}
              onClick={() => setPicked(l.level)}
              className={`flex flex-col items-stretch gap-2 rounded-md border-2 p-2 text-left focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-primary transition-colors hover:bg-primary/5 ${
                picked === l.level ? 'border-basalt' : 'border-transparent hover:border-primary'
              }`}
            >
              <LevelBlock level={l.level} className="py-3 text-4xl" />
              <span className="text-sm font-semibold leading-tight">{l.nama}</span>
              <span className="min-h-5 text-xs font-semibold text-primary">{here.map((c) => `● ${c.name}`).join(' ')}</span>
            </button>
          )
        })}
      </div>
      {shown && (
        <div className="mt-4 max-w-[70ch]" aria-live="polite">
          <p className="font-semibold">{shown.nama}</p>
          <p className="mt-1 leading-relaxed">{shown.arti}</p>
        </div>
      )}
      <p className="mt-3 text-xs text-muted">Sumber: {sumber}.</p>
    </div>
  )
}
