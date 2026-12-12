import { LocateFixed, Search } from 'lucide-react'
import { type ReactNode, useEffect, useRef, useState } from 'react'
import { ApiError, apiGet, apiPost } from '../lib/api'
import { formatLocal } from '../lib/time'
import type { Volcano } from '../lib/types'
import { StaleBadge } from './StaleBadge'
import { StatusLevel } from './StatusLevel'
import { SumberMagma } from './SumberMagma'

type DesaRef = { kode: string; nama: string; kecamatan: string; kabupaten?: string }
type WargaView = {
  desa: DesaRef & { kabupaten: string; area: string }
  krb: { code: string; gunung: string; krb: number }[]
  kerentanan_gerakan_tanah: string | null
  kelas_krb_gempa: string | null
  prakiraan: { month: string | null; zona: string | null } | null
  profile_fetched_at: string | null
  profile_attribution: string
  volcanoes: Volcano[]
  replay: boolean
  bersaudara: { penerima: DesaRef[]; asal: DesaRef[] }
  disclaimer: string
}

const ROMAN = ['', 'I', 'II', 'III']
const MONTHS = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']
const monthLabel = (m: string | null) => (m ? `${MONTHS[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}` : '')

/** Resident lookup: find your village, see what MAGMA's maps and status say about it. Never says "safe". */
export function CekDesa({ kode, onOpen }: { kode?: string | null; onOpen?: (kode: string) => void }) {
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<DesaRef[]>([])
  const [view, setView] = useState<WargaView | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const result = useRef<HTMLDivElement>(null)
  const fromLink = useRef(Boolean(kode)) // a shared ?desa= link is opened to see that village
  const requested = useRef<string | null>(null)

  const open = (target: string) => {
    requested.current = target
    setBusy(true)
    setMessage(null)
    onOpen?.(target)
    apiGet<WargaView>(`/api/public/desa/${target}`)
      .then((v) => { setView(v); setHits([]) })
      .catch((e) => setMessage(e.message))
      .finally(() => setBusy(false))
  }

  useEffect(() => {
    if (kode && kode !== requested.current) open(kode)
  }, [kode])

  // Scroll to the result once it has loaded, when the village came from a shared link.
  useEffect(() => {
    if (view && fromLink.current) {
      fromLink.current = false
      result.current?.scrollIntoView?.({ block: 'start' }) // jsdom has no scrollIntoView
    }
  }, [view])

  useEffect(() => {
    const term = q.trim()
    if (term.length < 2) return
    const timer = setTimeout(() => {
      apiGet<DesaRef[]>(`/api/public/desa/cari?q=${encodeURIComponent(term)}`)
        .then((rows) => { setHits(rows); setMessage(rows.length ? null : 'Desa tidak ditemukan di wilayah percontohan (kawasan Merapi dan Kabupaten Banyumas).') })
        .catch((e) => setMessage(e.message))
    }, 250)
    return () => clearTimeout(timer)
  }, [q])

  const locate = () => {
    if (!('geolocation' in navigator)) {
      setMessage('Perangkat ini tidak bisa membagikan lokasi. Ketik nama desa Anda.')
      return
    }
    setBusy(true)
    setMessage(null)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        apiPost<{ kode: string }>('/api/public/desa/lokasi', { lat: pos.coords.latitude, lng: pos.coords.longitude })
          .then((r) => open(r.kode))
          .catch((e) => { setMessage(e instanceof ApiError ? e.message : 'Lokasi tidak dapat diperiksa.'); setBusy(false) })
      },
      () => { setMessage('Izin lokasi ditolak. Ketik nama desa Anda.'); setBusy(false) },
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 300_000 },
    )
  }

  return (
    <section id="cek-desa" className="scroll-mt-4" aria-labelledby="cek-desa-judul">
      <h2 id="cek-desa-judul" className="font-display text-4xl font-bold tracking-tight">Cek desa Anda</h2>
      <p className="mt-2 max-w-[48ch] text-muted">
        Ketik nama desa atau klik desa di peta untuk melihat kawasan rawan bencana dan status resmi MAGMA.
      </p>
      <div className="mt-5 flex flex-col gap-3 sm:flex-row">
        <label className="flex-1">
          <span className="flex items-center gap-2 rounded-md border-2 border-basalt bg-surface px-3 focus-within:border-primary">
            <Search size={18} aria-hidden className="text-muted" />
            <input
              aria-label="Nama desa"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Ketik nama desa, misalnya Kepuharjo"
              maxLength={40}
              className="w-full bg-transparent py-3 outline-none"
            />
          </span>
        </label>
        <button
          type="button"
          onClick={locate}
          disabled={busy}
          className="flex items-center justify-center gap-2 rounded-md border border-primary px-4 py-3 font-semibold text-primary disabled:opacity-60"
        >
          <LocateFixed size={18} aria-hidden /> Gunakan lokasi saya
        </button>
      </div>
      <p className="mt-2 text-xs text-muted">Lokasi hanya dipakai untuk mencari desa dan tidak disimpan.</p>
      {!view && !q.trim() && (
        <p className="mt-4 flex flex-wrap items-center gap-2 text-sm">
          <span className="text-muted">Coba:</span>
          {['Kepuharjo', 'Wonokerto', 'Cirahab'].map((name) => (
            <button key={name} type="button" onClick={() => setQ(name)} className="rounded-full border border-line bg-surface px-3 py-1 font-semibold hover:border-primary">
              {name}
            </button>
          ))}
        </p>
      )}

      {hits.length > 0 && (
        <ul className="mt-3 divide-y divide-line rounded-md border border-line bg-surface">
          {hits.map((h) => (
            <li key={h.kode}>
              <button type="button" onClick={() => open(h.kode)} className="w-full px-4 py-2.5 text-left hover:bg-paper">
                <span className="font-semibold">{h.nama}</span>
                <span className="text-sm text-muted"> · Kec. {h.kecamatan}{h.kabupaten ? `, ${h.kabupaten}` : ''}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <div aria-live="polite" ref={result} className="scroll-mt-4">
        {message && <p className="mt-4 rounded-md border border-line bg-surface p-4 text-sm">{message}</p>}
        {view && <WargaResult view={view} />}
      </div>
    </section>
  )
}

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid gap-1 border-t border-line py-4 sm:grid-cols-[9rem_1fr] sm:gap-4">
      <dt className="text-sm font-semibold text-muted">{title}</dt>
      <dd className="space-y-2">{children}</dd>
    </div>
  )
}

function WargaResult({ view }: { view: WargaView }) {
  const { desa, krb, prakiraan } = view
  return (
    <article className="mt-8">
      <h3 className="font-display text-3xl font-bold tracking-tight">Desa {desa.nama}</h3>
      <p className="text-sm text-muted">Kec. {desa.kecamatan}, {desa.kabupaten}</p>

      <dl className="mt-4">
        <Fact title="Kawasan rawan bencana gunung api">
          {krb.length > 0 ? (
            <ul className="space-y-1">
              {krb.map((k) => (
                <li key={k.code}>
                  Sebagian desa masuk <strong>KRB {ROMAN[k.krb] ?? k.krb} Gunung {k.gunung}</strong> menurut peta MAGMA
                  {k.krb === 3 ? ' (kawasan paling dekat dengan sumber bahaya).' : '.'}
                </li>
              ))}
            </ul>
          ) : (
            <p>
              Lima titik sampel di desa ini tidak berada di KRB gunung api pada peta MAGMA. Ini bukan pernyataan bahwa desa
              bebas bahaya; tetap ikuti arahan resmi.
            </p>
          )}
        </Fact>

        {view.volcanoes.map((v) => (
          <Fact key={v.code} title={`Status resmi Gunung ${v.name}`}>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <StatusLevel level={v.level} text={v.status_text} since={v.since} />
              <StaleBadge stale={v.stale} fetchedAt={v.fetched_at} />
            </div>
            {v.rekomendasi && (
              <details className="text-sm">
                <summary className="cursor-pointer font-semibold">Rekomendasi PVMBG (teks asli)</summary>
                {v.rekomendasi_stale && (
                  <p className="mt-2 rounded-md bg-line px-3 py-2 font-semibold">
                    Rekomendasi ini dari laporan lama (diterbitkan {formatLocal(v.var_published_at)}). Rujuk magma.esdm.go.id.
                  </p>
                )}
                <pre className="mt-2 whitespace-pre-wrap font-sans leading-relaxed">{v.rekomendasi}</pre>
              </details>
            )}
            <SumberMagma text={v.attribution} />
          </Fact>
        ))}

        {(view.kerentanan_gerakan_tanah || prakiraan?.zona) && (
          <Fact title="Gerakan tanah (longsor)">
            <ul className="space-y-1">
              {view.kerentanan_gerakan_tanah && <li>Zona kerentanan gerakan tanah tertinggi: {view.kerentanan_gerakan_tanah}.</li>}
              {prakiraan?.zona && <li>Prakiraan gerakan tanah {monthLabel(prakiraan.month)}: zona {prakiraan.zona}.</li>}
            </ul>
          </Fact>
        )}

        {(view.bersaudara.penerima.length > 0 || view.bersaudara.asal.length > 0) && (
          <Fact title="Desa bersaudara">
            {view.bersaudara.penerima.length > 0 && (
              <p>Jika harus mengungsi, desa penyangga (desa bersaudara) Anda: {view.bersaudara.penerima.map((d) => `${d.nama} (Kec. ${d.kecamatan})`).join(', ')}.</p>
            )}
            {view.bersaudara.asal.length > 0 && (
              <p>Desa Anda menjadi penyangga bagi: {view.bersaudara.asal.map((d) => `${d.nama} (Kec. ${d.kecamatan})`).join(', ')}.</p>
            )}
          </Fact>
        )}
      </dl>

      <p className="border-t border-line pt-4 text-sm">
        Saat ada kejadian, kepala desa, relawan, nakes dan takmir di desa ini menerima kartu tugas dari Rantai Siaga. Ikuti
        arahan mereka dan pengumuman resmi pemerintah. Info resmi terbaru: magma.esdm.go.id.
      </p>
      <SumberMagma text={view.profile_attribution} className="mt-4" />
    </article>
  )
}
