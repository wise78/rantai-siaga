import { useEffect, useRef, useState } from 'react'
import { axisStep, DEADLINES, type Steps } from '../lib/reportChart'
import { formatDuration } from '../lib/time'

const H = 250
const M = { l: 44, r: 16, t: 28, b: 36 }

/** Cumulative village confirmations over time, with the three escalation deadlines marked. Static SVG so it prints. */
export function ConfirmChart({ steps, factor }: { steps: Steps; factor: number }) {
  // Draw at the real pixel width so the axis text stays readable on a phone instead of shrinking with the picture.
  const box = useRef<HTMLDivElement>(null)
  const [W, setW] = useState(720)
  useEffect(() => {
    const el = box.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const watch = new ResizeObserver(([e]) => setW(Math.max(300, Math.round(e.contentRect.width))))
    watch.observe(el)
    return () => watch.disconnect()
  }, [])
  const { total, points } = steps
  const last = points.length ? points[points.length - 1].minute : 0
  // The deadlines come sooner in a sped-up Gladi: show them where they fall on the real clock the rest of the page uses.
  const deadlines = DEADLINES.map((dl) => ({ ...dl, real: dl.minutes / factor }))
  const span = Math.max(deadlines[2].real, last)
  const step = axisStep(span)
  const xmax = Math.ceil((span * 1.05) / step) * step
  const x = (min: number) => M.l + (min / xmax) * (W - M.l - M.r)
  const y = (n: number) => M.t + (1 - (total ? n / total : 0)) * (H - M.t - M.b)
  // step line: hold the count until the next confirmation, then jump
  let d = `M${x(0)},${y(0)}`
  let prev = 0
  for (const p of points) {
    d += ` L${x(p.minute)},${y(prev)} L${x(p.minute)},${y(p.count)}`
    prev = p.count
  }
  d += ` L${x(xmax)},${y(prev)}`
  const area = `${d} L${x(xmax)},${y(0)} L${x(0)},${y(0)} Z`
  const xticks = Array.from({ length: Math.round(xmax / step) + 1 }, (_, i) => i * step)
  const yticks = [...new Set([0, Math.round(total / 2), total])]
  const label = total === 0
    ? 'Belum ada desa yang menerima kartu.'
    : `Konfirmasi kumulatif: ${points.length} dari ${total} desa dalam ${last < 10 ? last.toFixed(1) : Math.round(last)} menit` +
      (steps.halfAt !== null ? `; separuh desa terlampaui pada menit ke-${steps.halfAt < 10 ? steps.halfAt.toFixed(1) : Math.round(steps.halfAt)}` : '; belum separuh desa yang mengonfirmasi')
  return (
    <figure>
      <div ref={box}>
      <svg role="img" aria-label={label} width={W} height={H} viewBox={`0 0 ${W} ${H}`} className="block" data-testid="confirm-chart">
        {yticks.map((t) => (
          <g key={t}>
            <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke="#d5dcd8" />
            <text x={M.l - 8} y={y(t) + 4} textAnchor="end" fontSize="12" fill="#55666b">{t}</text>
          </g>
        ))}
        {deadlines.map((dl) => (
          <g key={dl.id}>
            <line x1={x(dl.real)} x2={x(dl.real)} y1={M.t - 6} y2={H - M.b} stroke="#55666b" strokeDasharray="4 4" />
            <text x={x(dl.real)} y={M.t - 12} textAnchor="middle" fontSize="12" fontWeight="700" fill="#1c2629">{dl.id}</text>
          </g>
        ))}
        {total > 0 && <path d={area} fill="#0f5c6e" fillOpacity="0.12" />}
        <path d={d} fill="none" stroke="#0f5c6e" strokeWidth="3" strokeLinejoin="round" />
        {xticks.map((t) => (
          <text key={t} x={x(t)} y={H - M.b + 18} textAnchor="middle" fontSize="12" fill="#55666b">{step < 1 ? t.toFixed(1) : t}</text>
        ))}
        <text x={W - M.r} y={H - 4} textAnchor="end" fontSize="12" fill="#55666b">menit sejak kartu terkirim</text>
        <text x={M.l - 8} y={12} textAnchor="end" fontSize="12" fill="#55666b">desa</text>
      </svg>
      </div>
      <figcaption className="mt-1 text-xs text-muted">
        Garis putus-putus menandai batas eskalasi: {deadlines.map((dl) => `${dl.id} ${formatDuration(Math.round(dl.real * 60))}`).join(', ')}.
        {factor > 1 && ` Gladi berjalan ${factor}× lebih cepat dari waktu nyata (pada skenario: ${DEADLINES.map((dl) => `${dl.minutes} menit`).join(', ')}).`}
        {total > 0 && points.length === 0 && ' Belum ada desa yang mengonfirmasi.'}
      </figcaption>
    </figure>
  )
}
