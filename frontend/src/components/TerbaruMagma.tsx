import { formatLocal } from '../lib/time'
import type { Terbaru, TerbaruBase } from '../lib/types'
import { StaleBadge } from './StaleBadge'
import { SumberMagma } from './SumberMagma'

function Meta({ item }: { item: TerbaruBase }) {
  return (
    <>
      <p className="mt-1 text-sm text-muted">{formatLocal(item.published_at)}</p>
      <StaleBadge stale={item.stale} fetchedAt={item.fetched_at} />
    </>
  )
}

function Official({ text, label = 'Rekomendasi PVMBG (teks asli)' }: { text: string; label?: string }) {
  if (!text) return null
  return (
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer font-semibold hover:text-primary">{label}</summary>
      <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap font-sans leading-relaxed">{text}</pre>
    </details>
  )
}

function Link({ url }: { url: string | null }) {
  return url ? <a href={url} rel="noopener" className="link mt-3 inline-block text-sm font-semibold">Buka di MAGMA</a> : null
}

/** The latest national items MAGMA publishes besides volcano levels. Shown as published; not tied to any village. */
export function TerbaruMagma({ data }: { data: Terbaru }) {
  const { gempa, gerakan_tanah: gerakan, ven } = data
  if (!gempa && gerakan.length === 0 && ven.length === 0) return null
  return (
    <section className="border-t border-line py-12" aria-labelledby="terbaru-judul">
      <h2 id="terbaru-judul" className="font-display text-4xl font-bold tracking-tight">Terbaru dari MAGMA</h2>
      <p className="mt-2 max-w-[60ch] text-muted">
        Laporan resmi PVMBG di seluruh Indonesia, tampil apa adanya. Belum tentu menyangkut desa Anda.
      </p>
      <div className="mt-6 grid gap-x-10 gap-y-8 [grid-template-columns:repeat(auto-fit,minmax(min(100%,19rem),1fr))]">
        {gempa && (
          <article>
            <h3 className="text-sm font-semibold text-muted">Gempa bumi</h3>
            <p className="mt-1 flex items-baseline gap-3">
              <span className="font-display text-5xl font-bold leading-none">M {gempa.magnitude.toFixed(1)}</span>
              <span className="text-sm text-muted">kedalaman {gempa.kedalaman ?? '-'} km</span>
            </p>
            <p className="mt-2 font-semibold leading-snug">{gempa.judul}</p>
            {gempa.berpotensi_tsunami && <p className="mt-1 text-sm font-semibold">Berpotensi tsunami menurut analisis PVMBG.</p>}
            <Meta item={gempa} />
            <Official text={gempa.rekomendasi} label="Rekomendasi (teks asli)" />
            <Link url={gempa.url} />
            <SumberMagma text={gempa.attribution} className="mt-3" />
          </article>
        )}
        {gerakan.length > 0 && (
          <article>
            <h3 className="text-sm font-semibold text-muted">Gerakan tanah</h3>
            <ul className="mt-1 space-y-4">
              {gerakan.slice(0, 2).map((g) => (
                <li key={g.id}>
                  <p className="font-semibold leading-snug">{g.judul}</p>
                  <p className="text-sm text-muted">{[g.kecamatan, g.kabupaten].filter(Boolean).join(', ')}</p>
                  <Meta item={g} />
                  <Official text={g.rekomendasi} label="Rekomendasi (teks asli)" />
                  <Link url={g.url} />
                </li>
              ))}
            </ul>
            <SumberMagma text={gerakan[0].attribution} className="mt-3" />
          </article>
        )}
        {ven.length > 0 && (
          <article>
            <h3 className="text-sm font-semibold text-muted">Informasi erupsi</h3>
            <ul className="mt-1 space-y-4">
              {ven.map((v) => (
                <li key={v.id}>
                  <p className="font-display text-2xl font-bold">Gunung {v.gunung}</p>
                  <p className="font-semibold">{v.status_text}</p>
                  {v.deskripsi && <p className="mt-1 text-sm leading-relaxed">{v.deskripsi}</p>}
                  <Meta item={v} />
                  <Official text={v.rekomendasi} />
                  <Link url={v.url} />
                </li>
              ))}
            </ul>
            <SumberMagma text={ven[0].attribution} className="mt-3" />
          </article>
        )}
      </div>
    </section>
  )
}
