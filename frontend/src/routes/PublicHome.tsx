import { Search } from 'lucide-react'
import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { SiteHeader } from '../components/Brand'
import { CekDesa } from '../components/CekDesa'
import { LevelScale } from '../components/LevelScale'
import { RantaiLine } from '../components/RantaiLine'
import { StaleBadge } from '../components/StaleBadge'
import { formatDate, LevelBlock } from '../components/StatusLevel'
import { SumberMagma } from '../components/SumberMagma'
import { TerbaruMagma } from '../components/TerbaruMagma'
import { apiGet } from '../lib/api'
import { formatLocal } from '../lib/time'
import type { PublicStatus } from '../lib/types'

// Leaflet is the heaviest part of the page; residents on a phone get the status and the search first.
const DesaMap = lazy(() => import('../components/DesaMap').then((m) => ({ default: m.DesaMap })))

type Zona = Record<string, { area: string; krb: number; forecast: string | null }>
const KRB_COLOR: Record<number, string> = { 3: '#c62828', 2: '#e06c0c', 1: '#f2c200' }
const FORECAST_COLOR: Record<string, string> = { Tinggi: '#c62828', Menengah: '#f2b400', Rendah: '#2e7d32' }
const FORECAST_ORDER = ['Tinggi', 'Menengah', 'Rendah', 'Sangat Rendah', 'Tidak ada data']
const REFRESH_MS = 60_000 // the worker polls MAGMA every few minutes; a minute keeps the page honest
const MONTHS = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']

function mapColors(zona: Zona | null): Record<string, string> | undefined {
  if (!zona || typeof zona !== 'object') return undefined
  const out: Record<string, string> = {}
  for (const [kode, z] of Object.entries(zona)) {
    const color = z?.area === 'merapi' ? KRB_COLOR[z.krb] : FORECAST_COLOR[z?.forecast ?? '']
    if (color) out[kode] = color
  }
  return out
}

function Swatch({ color, label }: { color: string; label: string }) {
  return (
    <li className="flex items-center gap-2">
      <span aria-hidden className="size-3 rounded-sm" style={{ background: color }} />
      {label}
    </li>
  )
}

export function PublicHome() {
  const [data, setData] = useState<PublicStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [params] = useSearchParams()
  const [selected, setSelected] = useState<string | null>(params.get('desa'))
  const [zona, setZona] = useState<Zona | null>(null)
  const [focus, setFocus] = useState<'all' | 'merapi' | 'banyumas'>('all')

  useEffect(() => {
    const load = () =>
      apiGet<PublicStatus>('/api/public/status')
        .then((s) => { setData(s); setError(null) })
        .catch((e) => setError(e.message))
    load()
    const timer = setInterval(load, REFRESH_MS)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    apiGet<Zona>('/api/public/desa-zona').then(setZona).catch(() => undefined) // the map still works without colours
  }, [])
  const colors = useMemo(() => mapColors(zona), [zona])
  const focusKodes = useMemo(
    () => (focus === 'all' || !zona ? undefined : Object.keys(zona).filter((k) => zona[k].area === focus)),
    [focus, zona],
  )

  const counts = data?.banyumas.forecast_counts ?? {}
  const total = Object.values(counts).reduce((a, b) => a + b, 0)
  const month = data?.banyumas.forecast_month
  const monthLabel = month ? `${MONTHS[Number(month.slice(5, 7)) - 1]} ${month.slice(0, 4)}` : ''
  const levels = data?.glossary?.level ?? []

  return (
    <div className="min-h-screen">
      <div className="band-basalt">
        <SiteHeader tone="dark" />
        {data?.replay && (
          <p role="status" className="bg-black/30 px-5 py-2 text-center text-sm font-semibold text-amber-100">
            Mode rekaman: data di halaman ini adalah rekaman MAGMA, bukan status terkini. Rujuk magma.esdm.go.id
          </p>
        )}
        {data?.credentials_expired && (
          <p role="status" className="bg-black/30 px-5 py-2 text-center text-sm font-semibold text-amber-100">
            Kredensial hackathon berakhir; status tidak lagi diperbarui — rujuk magma.esdm.go.id
          </p>
        )}
        <section className="mx-auto grid max-w-6xl gap-10 px-5 pb-12 pt-8 md:grid-cols-[1.1fr_1fr] md:pb-16 md:pt-14">
          <div>
            <h1 className="font-display text-5xl font-bold leading-[0.98] tracking-tight md:text-6xl lg:text-7xl">
              Peringatan sampai ke desa, dan terbukti ditindaklanjuti.
            </h1>
            <p className="mt-5 hidden max-w-[46ch] text-lg leading-relaxed text-ash md:block">
              Data resmi MAGMA diubah menjadi tugas untuk setiap peran di desa. Setiap konfirmasi dicatat waktunya, dan BPBD
              melihat desa mana yang belum menjawab.
            </p>
            <a
              href="#cek-desa"
              onClick={() => setTimeout(() => document.getElementById('cek-desa')?.querySelector('input')?.focus({ preventScroll: true }), 0)}
              className="mt-7 flex max-w-md items-center gap-3 rounded-md bg-white px-4 py-3.5 text-basalt shadow-sm transition hover:bg-paper hover:shadow-md"
            >
              <Search size={20} aria-hidden />
              <span className="flex-1 font-semibold">Cek desa Anda</span>
              <span className="text-sm text-muted">ketik nama desa</span>
            </a>
            <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2">
              <Link to="/bpbd" className="rounded-md border border-white/40 px-4 py-2 text-sm font-semibold text-white transition-colors hover:border-white/80 hover:bg-white/10">Dashboard BPBD</Link>
              <Link to="/tentang" className="text-sm font-semibold text-ash underline-offset-4 hover:underline">Cara kerjanya</Link>
            </div>
          </div>

          <div className="space-y-4">
            {error && <p className="rounded-md bg-white/10 p-4 text-sm">Status tidak dapat dimuat: {error}</p>}
            {!data && !error && <p className="text-ash">Memuat status resmi…</p>}
            {data && data.volcanoes.length === 0 && (
              <p className="rounded-md bg-white/10 p-5 text-ash">
                Status resmi belum diambil dari MAGMA. Halaman ini akan menampilkannya setelah pembaruan berikutnya.
              </p>
            )}
            {data?.volcanoes.map((v) => (
              <article key={v.code} className="rounded-lg bg-white/[0.07] p-4 ring-1 ring-white/15">
                <div className="flex items-stretch gap-4">
                  <LevelBlock level={v.level} className="min-w-[4.75rem] text-6xl" />
                  <div className="min-w-0">
                    <h2 className="font-display text-2xl font-bold leading-tight">Gunung {v.name}</h2>
                    <p className="text-xl font-semibold leading-snug">{v.status_text}</p>
                    <p className="text-sm text-ash">laporan terakhir {formatDate(v.since)}</p>
                    <StaleBadge tone="dark" stale={v.stale} fetchedAt={v.fetched_at} />
                  </div>
                </div>
                {v.consistency_hold && <p className="mt-3 text-sm font-semibold">Data sedang diperbarui, rujuk magma.esdm.go.id</p>}
                {v.rekomendasi && (
                  <details className="mt-3 text-sm">
                    <summary className="cursor-pointer font-semibold hover:text-primary">Rekomendasi PVMBG (teks asli)</summary>
                    {v.rekomendasi_stale && (
                      <p className="mt-2 rounded-md bg-black/30 px-3 py-2 font-semibold">
                        Rekomendasi ini dari laporan lama (diterbitkan {formatLocal(v.var_published_at)}). Rujuk magma.esdm.go.id
                        untuk rekomendasi terbaru.
                      </p>
                    )}
                    <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap rounded-md bg-black/25 p-3 font-sans leading-relaxed">{v.rekomendasi}</pre>
                  </details>
                )}
                <SumberMagma tone="dark" text={v.attribution} className="mt-3" />
              </article>
            ))}
          </div>
        </section>
      </div>

      <main className="mx-auto max-w-6xl px-5 pb-16">
        <section className="grid gap-10 py-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
          <CekDesa kode={selected} onOpen={setSelected} />
          <div className="lg:sticky lg:top-4 lg:self-start">
            <div role="group" aria-label="Bagian peta" className="mb-2 flex gap-2 text-sm">
              {([['all', 'Semua'], ['merapi', 'Kawasan Merapi'], ['banyumas', 'Banyumas']] as const).map(([id, label]) => (
                <button key={id} type="button" aria-pressed={focus === id} onClick={() => setFocus(id)}
                  className={`chip rounded-full border px-3 py-1 font-semibold ${focus === id ? 'border-basalt bg-basalt text-white' : 'border-line bg-surface'}`}>
                  {label}
                </button>
              ))}
            </div>
            <Suspense fallback={<div className="h-[360px] rounded-lg border border-line bg-surface" aria-hidden />}>
              <DesaMap villages={[]} selected={selected} onSelect={setSelected} colors={colors} focusKodes={focusKodes} heightClass="h-[360px] lg:h-[520px]" />
            </Suspense>
            <div className="mt-3 grid gap-4 text-sm sm:grid-cols-2">
              <div>
                <p className="font-semibold">Kawasan Merapi: KRB gunung api</p>
                <ul className="mt-1 space-y-1">
                  <Swatch color={KRB_COLOR[3]} label="KRB III" />
                  <Swatch color={KRB_COLOR[2]} label="KRB II" />
                  <Swatch color={KRB_COLOR[1]} label="KRB I" />
                </ul>
              </div>
              {total > 0 && (
                <div>
                  <p className="font-semibold">Banyumas: prakiraan gerakan tanah {monthLabel}</p>
                  <ul className="mt-1 space-y-1">
                    {FORECAST_ORDER.filter((z) => counts[z]).map((z) => (
                      <Swatch key={z} color={FORECAST_COLOR[z] ?? '#9aa5a8'} label={`${z}: ${counts[z]} desa`} />
                    ))}
                  </ul>
                </div>
              )}
            </div>
            <p className="mt-3 text-xs text-muted">
              Warna desa memakai zona tertinggi dari titik sampel di desa itu. Sumber: MAGMA Indonesia, PVMBG (peta KRB dan
              peta prakiraan gerakan tanah). {data?.disclaimer}
            </p>
          </div>
        </section>

        {data?.terbaru && <TerbaruMagma data={data.terbaru} />}

        <section className="border-t border-line py-12">
          <h2 className="font-display text-4xl font-bold tracking-tight">Rantai peringatan yang dijaga sampai ujung</h2>
          <p className="mt-2 max-w-[62ch] text-muted">
            UU 24/2007 menyebut peringatan dini baru selesai saat ada tindakan oleh masyarakat. Setiap mata rantai di bawah
            ini tercatat waktunya, sehingga keterlambatan di tingkat desa bisa diukur.
          </p>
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

        {levels.length > 0 && (
          <section className="border-t border-line py-12">
            <h2 className="font-display text-4xl font-bold tracking-tight">Arti tingkat aktivitas gunung api</h2>
            <div className="mt-6">
              <LevelScale
                levels={levels}
                current={(data?.volcanoes ?? []).map((v) => ({ name: v.name, level: v.level }))}
                sumber={data?.glossary.sumber ?? ''}
              />
            </div>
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
