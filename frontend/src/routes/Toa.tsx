import { Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DrillBanner } from '../components/DrillBanner'
import { apiGet } from '../lib/api'

export function Toa() {
  const { token = '', deliveryId = '' } = useParams()
  const [data, setData] = useState<{ text: string; is_drill: boolean } | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    apiGet<{ text: string; is_drill: boolean }>(`/api/petugas/deliveries/${deliveryId}/toa`, { petugasToken: token })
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
          <div className="mt-6 space-y-3 text-xl leading-relaxed">
            {data.text.split('\n').map((line, i) => (
              <p key={i}>{line}</p>
            ))}
          </div>
        )}
      </main>
    </div>
  )
}
