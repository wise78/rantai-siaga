export function DrillBanner({ factor }: { factor?: number }) {
  return (
    <div role="status" className="bg-drill px-4 py-2 text-center text-sm font-semibold text-white">
      SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA
      {factor ? <span className="font-normal"> · waktu dipercepat {factor}×</span> : null}
    </div>
  )
}
