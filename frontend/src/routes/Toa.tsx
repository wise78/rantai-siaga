import { Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DrillBanner } from '../components/DrillBanner'
import { apiGet } from '../lib/api'

type Part = { kind: 'pembuka' | 'resmi' | 'tindakan' | 'penutup'; lines: string[] }
const LABEL: Partial<Record<Part['kind'], string>> = {
  resmi: 'Teks resmi: bacakan apa adanya, jangan dipotong',
  tindakan: 'Panduan tindakan desa: bukan teks resmi PVMBG',
}

export function Toa() {
  const { token = '', deliveryId = '' } = useParams()
  const [data, setData] = useState<{ text: string; parts?: Part[]; is_drill: boolean } | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    apiGet<{ text: string; parts?: Part[]; is_drill: boolean }>(`/api/petugas/deliveries/${deliveryId}/toa`, { petugasToken: token })
      .then(setData)
      .catch((e) => setError(e.message))
  }, [token, deliveryId])
  return (
    <div className="min-h-screen bg-surface">
      {data?.is_drill && <DrillBanner />}
      <main className="mx-auto max-w-2xl px-6 py-8">
        <div className="flex items-center justify-between print:hidden">
          <Link to={`/d/${token}`} className="text-sm font-semibold text-primary">Kembali ke kartu</Link>
          <button onClick={() => window.print()} className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2 font-semibold text-white">
            <Printer size={18} aria-hidden /> Cetak
          </button>
        </div>
        <h1 className="mt-6 text-2xl font-bold">Naskah pengumuman pengeras suara</h1>
        <p className="mt-1 text-sm text-muted">Bacakan perlahan dan ulangi dua kali. Teks resmi dibacakan apa adanya.</p>
        {error && <p role="alert" className="mt-6 font-semibold text-st-merah">{error}</p>}
        {data && (
          <div className="mt-6 space-y-6 text-xl leading-relaxed">
            {(data.parts ?? [{ kind: 'pembuka' as const, lines: data.text.split('\n') }]).map((part, i) => (
              <section key={i} className={part.kind === 'resmi' ? 'border-l-4 border-primary pl-4' : undefined}>
                {LABEL[part.kind] && <p className="mb-2 text-sm font-semibold text-muted print:hidden">{LABEL[part.kind]}</p>}
                <div className="space-y-3">
                  {part.lines.map((line, j) => <p key={j} className="whitespace-pre-line">{line}</p>)}
                </div>
              </section>
            ))}
          </div>
        )}
      </main>
    </div>
  )
}
