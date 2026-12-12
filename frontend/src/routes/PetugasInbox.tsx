import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { type Action, ActionCard } from '../components/ActionCard'
import { Brand } from '../components/Brand'
import { DrillBanner } from '../components/DrillBanner'
import { StaleBadge } from '../components/StaleBadge'
import { StatusLevel } from '../components/StatusLevel'
import { SumberMagma } from '../components/SumberMagma'
import { ApiError, apiGet, apiPost } from '../lib/api'
import { formatLocal } from '../lib/time'

type Delivery = {
  id: number
  state: string
  ref_code: string
  help: boolean
  is_drill: boolean
  drill_active: boolean
  alert: { zone: string; reason: string }
  event: {
    kind: string
    title: string | null
    status_text: string | null
    level: number | null
    rekomendasi_asli: string | null
    published_at: string | null
    fetched_at: string
    stale: boolean
  }
  card: { judul: string; aksi: string[]; sumber_panduan: string } | null
  attribution: string
}
type Me = {
  contact: { nama: string; role: string; is_simulated: boolean }
  desa: { nama: string; kecamatan: string } | null
  deliveries: Delivery[]
  ended_drills?: number // cards left out because their drill is over (absent in data cached by an older version)
}

export const ROLE_LABEL: Record<string, string> = {
  KADES: 'Kepala desa', RELAWAN: 'Relawan', NAKES: 'Tenaga kesehatan', TAKMIR: 'Takmir masjid',
  CADANGAN: 'Sekretaris desa', CAMAT: 'Camat',
}
const CACHE_KEY = 'rs_petugas_cache'

/** What a push opens for a registered person: their personal link is not on the server, so go to the card this phone saved. */
export function PetugasLanding() {
  let token: string | undefined
  try {
    token = JSON.parse(localStorage.getItem(CACHE_KEY) ?? 'null')?.token
  } catch {
    token = undefined
  }
  if (token) return <Navigate to={`/d/${token}`} replace />
  return (
    <main className="mx-auto max-w-md px-5 py-16">
      <Brand />
      <h1 className="mt-8 font-display text-2xl font-bold">Kartu tugas belum tersimpan di perangkat ini</h1>
      <p className="mt-3 text-muted">Buka tautan pribadi dari BPBD satu kali di perangkat ini. Setelah itu, notifikasi akan langsung membuka kartu Anda.</p>
    </main>
  )
}

export function PetugasInbox() {
  const { token = '' } = useParams()
  const [me, setMe] = useState<Me | null>(null)
  const [offlineAt, setOfflineAt] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<{ id: number; action: Action } | null>(null)
  const [actionError, setActionError] = useState<{ id: number; message: string } | null>(null)

  const load = useCallback(async () => {
    try {
      const data = await apiGet<Me>('/api/petugas/me', { petugasToken: token })
      setMe(data)
      setOfflineAt(null)
      setError(null)
      localStorage.setItem(CACHE_KEY, JSON.stringify({ token, at: new Date().toISOString(), data }))
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setError('Tautan ini tidak valid atau sudah dicabut. Hubungi BPBD untuk tautan baru.')
        return
      }
      const cached = JSON.parse(localStorage.getItem(CACHE_KEY) ?? 'null')
      if (cached?.token === token) {
        setMe(cached.data)
        setOfflineAt(cached.at)
      } else setError('Tidak dapat memuat kartu. Periksa sinyal lalu coba lagi.')
    }
  }, [token])

  useEffect(() => {
    load()
    const timer = setInterval(load, 10_000)
    window.addEventListener('focus', load)
    return () => {
      clearInterval(timer)
      window.removeEventListener('focus', load)
    }
  }, [load])

  async function act(id: number, action: Action) {
    setBusy({ id, action })
    setActionError(null)
    try {
      await apiPost(`/api/petugas/deliveries/${id}/action`, { action }, { petugasToken: token })
      await load()
    } catch {
      // Said next to the buttons, where the person is looking, not at the top of a long page.
      setActionError({ id, message: 'Konfirmasi belum terkirim. Coba lagi, atau balas SMS dengan angka yang sama.' })
    } finally {
      setBusy(null)
    }
  }

  const drillActive = me?.deliveries.some((d) => d.is_drill && d.drill_active)
  return (
    <div className="min-h-screen pb-10">
      {drillActive && <DrillBanner />}
      <header className="bg-primary text-white">
        <div className="mx-auto max-w-5xl px-5 py-4">
          <p className="text-sm opacity-90">Rantai Siaga</p>
          {me && (
            <>
              <h1 className="font-display text-2xl font-bold">Desa {me.desa?.nama}</h1>
              <p className="text-sm opacity-90">
                {ROLE_LABEL[me.contact.role] ?? me.contact.role} · {me.contact.nama}
                {me.contact.is_simulated && ' (kontak simulasi)'}
              </p>
            </>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-5xl space-y-6 px-4 pt-5">
        {offlineAt && (
          <p role="status" className="rounded-lg bg-line px-3 py-2 text-sm font-semibold">
            Tersimpan offline: {formatLocal(offlineAt)}. Data mungkin sudah berubah.
          </p>
        )}
        {error && <p role="alert" className="rounded-lg bg-surface p-4 text-sm font-semibold text-st-merah">{error}</p>}
        {!me && !error && <p className="text-muted">Memuat kartu tugas…</p>}
        {me?.deliveries.length === 0 && (
          <p className="rounded-lg bg-surface p-4">
            {me.ended_drills
              ? 'Latihan sudah berakhir. Tidak ada tugas aktif. Kartu baru akan muncul di sini dan dikirim lewat SMS.'
              : 'Belum ada kartu tugas. Kartu baru akan muncul di sini dan dikirim lewat SMS.'}
          </p>
        )}
        {me?.deliveries.map((d) => (
          <article key={d.id} className="overflow-hidden rounded-xl border border-line bg-surface shadow-[0_1px_0_#d5dcd8]">
            <ActionCard
              lead={
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-muted">
                      {d.is_drill ? 'Latihan · ' : ''}Kode balasan SMS {d.ref_code}
                    </p>
                    <StaleBadge stale={d.event.stale} fetchedAt={d.event.fetched_at} />
                  </div>
                  <h2 className="mt-2 text-lg font-bold">
                    {d.event.level ? (d.event.title ?? '').split(':')[0] : d.event.title}
                  </h2>
                  {d.event.level && d.event.status_text && (
                    <div className="mt-2">
                      <StatusLevel level={d.event.level} text={d.event.status_text} />
                    </div>
                  )}
                  {!d.event.level && d.event.status_text && d.event.status_text !== d.event.title && (
                    <p className="mt-2 font-semibold">{d.event.status_text}</p>
                  )}
                </div>
              }
              title={d.card?.judul ?? 'Baca informasi resmi'}
              actions={d.card?.aksi ?? ['Baca rekomendasi resmi di atas', 'Ikuti arahan BPBD setempat', 'Konfirmasi bahwa kartu ini sudah Anda terima']}
              sumber={d.card?.sumber_panduan ?? '-'}
              rekomendasiAsli={d.event.rekomendasi_asli}
              reason={d.alert.reason}
              state={d.state}
              help={d.help}
              busy={busy?.id === d.id}
              pending={busy?.id === d.id ? busy.action : null}
              error={actionError?.id === d.id ? actionError.message : null}
              onAction={(a) => act(d.id, a)}
              refCode={d.ref_code}
              footer={
                <>
                  {me.contact.role === 'TAKMIR' && (
                    <Link to={`/d/${token}/toa/${d.id}`} className="inline-block font-semibold text-primary underline">
                      Buka naskah pengumuman pengeras suara
                    </Link>
                  )}
                  <SumberMagma text={d.attribution} className="border-t border-line pt-3" />
                </>
              }
            />
          </article>
        ))}
      </main>
    </div>
  )
}
