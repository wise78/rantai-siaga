import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { SiteHeader } from '../components/Brand'
import { CekDesa } from '../components/CekDesa'
import { RantaiLine } from '../components/RantaiLine'
import { StaleBadge } from '../components/StaleBadge'
import { StatusLevel } from '../components/StatusLevel'
import { SumberMagma } from '../components/SumberMagma'
import { apiGet } from '../lib/api'
import { formatLocal } from '../lib/time'
import type { PublicStatus } from '../lib/types'

const ZONA_ORDER = ['Tinggi', 'Menengah', 'Rendah', 'Sangat Rendah', 'Tidak ada data']
const ZONA_COLOR: Record<string, string> = {
  Tinggi: 'bg-st-merah', Menengah: 'bg-st-kuning', Rendah: 'bg-st-hijau', 'Sangat Rendah': 'bg-level-1/60', 'Tidak ada data': 'bg-line',
}
const REFRESH_MS = 60_000 // the worker polls MAGMA every few minutes; a minute keeps the page honest
const MONTHS = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']

export function PublicHome() {
  const [data, setData] = useState<PublicStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [params] = useSearchParams()

  useEffect(() => {
    const load = () =>
      apiGet<PublicStatus>('/api/public/status')
        .then((s) => { setData(s); setError(null) })
        .catch((e) => setError(e.message))
    load()
    const timer = setInterval(load, REFRESH_MS)
    return () => clearInterval(timer)
  }, [])

  const counts = data?.banyumas.forecast_counts ?? {}
  const total = Object.values(counts).reduce((a, b) => a + b, 0)
  const month = data?.banyumas.forecast_month
  const monthLabel = month ? `${MONTHS[Number(month.slice(5, 7)) - 1]} ${month.slice(0, 4)}` : ''

  return (
    <div className="min-h-screen">
      <SiteHeader />
      {data?.replay && (
        <p role="status" className="bg-line px-5 py-2 text-center text-sm font-semibold">
          Mode rekaman: data di halaman ini adalah rekaman MAGMA, bukan status terkini. Rujuk magma.esdm.go.id
        </p>
      )}
      {data?.credentials_expired && (
        <p role="status" className="bg-line px-5 py-2 text-center text-sm font-semibold">
          Kredensial hackathon berakhir; status tidak lagi diperbarui — rujuk magma.esdm.go.id
        </p>
      )}
      <main className="mx-auto max-w-6xl px-5 pb-16">
        <section className="grid gap-10 py-10 md:grid-cols-[1.1fr_1fr] md:py-16">
          <div>
            <h1 className="text-4xl font-extrabold leading-[1.1] tracking-tight md:text-5xl">
              Peringatan sampai ke desa, dan terbukti ditindaklanjuti.
            </h1>
            <p className="mt-5 max-w-[62ch] text-lg leading-relaxed text-muted">
              Saat Lewotobi meletus pada November 2024, peringatan PVMBG sudah dikirim sejak dua hari sebelumnya, tetapi
              tidak sampai menjadi tindakan di desa. Rantai Siaga mengubah data resmi MAGMA menjadi tugas untuk setiap peran
              di desa, meminta konfirmasi, dan menunjukkan kepada BPBD desa mana yang belum menjawab.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/bpbd" className="rounded-lg bg-primary px-5 py-3 font-semibold text-white">Buka dashboard BPBD</Link>
              <a href="#cek-desa" className="rounded-lg border border-primary px-5 py-3 font-semibold text-primary">Cek desa Anda</a>
              <Link to="/tentang" className="rounded-lg border border-primary px-5 py-3 font-semibold text-primary">Cara kerjanya</Link>
            </div>
          </div>

          <div className="space-y-4">
            {error && <p className="rounded-lg bg-surface p-4 text-sm">Status tidak dapat dimuat: {error}</p>}
            {!data && !error && <p className="text-muted">Memuat status resmi…</p>}
            {data && data.volcanoes.length === 0 && (
              <p className="rounded-xl border border-line bg-surface p-5 text-muted">
                Status resmi belum diambil dari MAGMA. Halaman ini akan menampilkannya setelah pembaruan berikutnya.
              </p>
            )}
            {data?.volcanoes.map((v) => (
              <article key={v.code} className="rounded-xl border border-line bg-surface p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-xl font-bold">Gunung {v.name}</h2>
                  <StaleBadge stale={v.stale} fetchedAt={v.fetched_at} />
                </div>
                <div className="mt-3">
                  <StatusLevel level={v.level} text={v.status_text} since={v.since} size="lg" />
                </div>
                {v.consistency_hold && (
                  <p className="mt-3 text-sm font-semibold">Data sedang diperbarui, rujuk magma.esdm.go.id</p>
                )}
                {v.rekomendasi && (
                  <details className="mt-4 text-sm">
                    <summary className="cursor-pointer font-semibold">Rekomendasi PVMBG (teks asli)</summary>
                    {v.rekomendasi_stale && (
                      <p className="mt-2 rounded-md bg-line px-3 py-2 font-semibold">
                        Rekomendasi ini dari laporan lama (diterbitkan {formatLocal(v.var_published_at)}). Rujuk magma.esdm.go.id
                        untuk rekomendasi terbaru.
                      </p>
                    )}
                    <pre className="mt-2 whitespace-pre-wrap font-sans leading-relaxed">{v.rekomendasi}</pre>
                  </details>
                )}
                <SumberMagma text={v.attribution} className="mt-4" />
              </article>
            ))}
          </div>
        </section>

        <CekDesa initialKode={params.get('desa')} />

        <section className="border-t border-line py-12">
          <div className="flex items-start gap-5">
            <img src="/mascot.svg" alt="" width={72} height={86} className="hidden shrink-0 sm:block" data-mascot />
            <div>
          <h2 className="text-2xl font-bold">Rantai peringatan yang dijaga sampai ujung</h2>
          <p className="mt-2 max-w-[70ch] text-muted">
            UU 24/2007 menyebut peringatan dini baru selesai saat ada tindakan oleh masyarakat. Setiap mata rantai di bawah
            ini tercatat waktunya, sehingga keterlambatan di tingkat desa bisa diukur.
          </p>
            </div>
          </div>
          <div className="mt-8">
            <RantaiLine
              links={[
                { label: 'MAGMA', detail: 'PVMBG menerbitkan status, VEN atau prakiraan', state: 'done' },
                { label: 'Rantai Siaga', detail: 'Menentukan desa terdampak dari peta KRB dan prakiraan', state: 'done' },
                { label: 'Desa', detail: 'Kartu tugas per peran lewat aplikasi, notifikasi dan SMS', state: 'done' },
                { label: 'Petugas', detail: 'Membalas 1 diterima, 2 dikerjakan, 3 selesai, 9 bantuan', state: 'waiting' },
                { label: 'BPBD', detail: 'Melihat desa yang belum menjawab dan meneleponnya', state: 'waiting' },
              ]}
            />
          </div>
        </section>

        {data?.glossary?.level && (
          <section className="border-t border-line py-12">
            <h2 className="text-2xl font-bold">Arti tingkat aktivitas gunung api</h2>
            <dl className="mt-6 grid gap-5 md:grid-cols-2">
              {data.glossary.level.map((l) => (
                <div key={l.level}>
                  <dt><StatusLevel level={l.level} text={l.nama} /></dt>
                  <dd className="mt-2 text-sm leading-relaxed text-ink">{l.arti}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-xs text-muted">Sumber: {data.glossary.sumber}.</p>
          </section>
        )}

        {total > 0 && (
          <section className="border-t border-line py-12">
            <h2 className="text-2xl font-bold">Prakiraan gerakan tanah Banyumas, {monthLabel}</h2>
            <p className="mt-2 text-muted">Zona tertinggi per desa dari peta prakiraan bulanan MAGMA ({total} desa).</p>
            <div className="mt-5 flex h-4 overflow-hidden rounded-full" aria-hidden>
              {ZONA_ORDER.filter((z) => counts[z]).map((z) => (
                <span key={z} className={ZONA_COLOR[z]} style={{ width: `${(100 * counts[z]) / total}%` }} />
              ))}
            </div>
            <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm">
              {ZONA_ORDER.filter((z) => counts[z]).map((z) => (
                <li key={z} className="flex items-center gap-2">
                  <span className={`h-3 w-3 rounded-sm ${ZONA_COLOR[z]}`} aria-hidden />
                  {z}: <strong className="tabular-nums">{counts[z]} desa</strong>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-muted">Sumber: MAGMA Indonesia, PVMBG (peta prakiraan gerakan tanah). {data?.disclaimer}</p>
          </section>
        )}
      </main>
      <footer className="border-t border-line px-5 py-6 text-center text-xs text-muted">
        Rantai Siaga melengkapi MAGMA Indonesia dan bukan kanal peringatan resmi PVMBG. Dibuat oleh Tim Magma Mia! untuk
        MAGMA API Hackathon 2026.
      </footer>
    </div>
  )
}
