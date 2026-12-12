import { LogOut, PhoneCall } from 'lucide-react'
import { type FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Brand } from '../components/Brand'
import { DesaMap } from '../components/DesaMap'
import { DrillBanner } from '../components/DrillBanner'
import { StaleBadge } from '../components/StaleBadge'
import { SumberMagma } from '../components/SumberMagma'
import { VillageDrawer } from '../components/VillageDrawer'
import { ApiError, apiGet, apiPost } from '../lib/api'
import { subscribe } from '../lib/sse'
import { formatDuration } from '../lib/time'
import { type Overview, STATUS_COLOR, STATUS_LABEL } from '../lib/types'
import { GladiContacts } from './GladiPanel'
import { SmsSimulator } from './SmsSimulator'

type Me = { username: string; role: string }
type Scenario = { id: string; judul: string; deskripsi: string }

// The running Gladi belongs to this tab: keep its id across a reload (sessionStorage), verify it with the server.
const DRILL_KEY = 'rantai.drillId'
const storedDrillId = () => Number(sessionStorage.getItem(DRILL_KEY)) || 0

function Login({ onDone }: { onDone: (me: Me) => void }) {
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setBusy(true)
    setError(null)
    try {
      onDone(await apiPost<Me>('/api/auth/login', { username: form.get('username'), password: form.get('password') }))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Tidak dapat masuk. Periksa sambungan internet lalu coba lagi.')
      setBusy(false)
    }
  }
  return (
    <div className="mx-auto max-w-sm px-5 py-16">
      <Brand />
      <h1 className="mt-8 text-2xl font-bold">Masuk BPBD</h1>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <label className="block text-sm font-semibold">
          Nama pengguna
          <input name="username" autoComplete="username" required maxLength={64} className="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2" />
        </label>
        <label className="block text-sm font-semibold">
          Kata sandi
          <input name="password" type="password" autoComplete="current-password" required maxLength={128} className="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2" />
        </label>
        {error && <p role="alert" className="text-sm font-semibold text-st-merah">{error}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-primary py-3 font-semibold text-white disabled:opacity-60">{busy ? 'Masuk…' : 'Masuk'}</button>
      </form>
    </div>
  )
}

export function BpbdDashboard() {
  const [me, setMe] = useState<Me | null | undefined>(undefined)
  const [drillId, setDrillIdState] = useState(storedDrillId)
  const setDrillId = useCallback((id: number) => {
    setDrillIdState(id)
    if (id) sessionStorage.setItem(DRILL_KEY, String(id))
    else sessionStorage.removeItem(DRILL_KEY)
  }, [])
  const [overview, setOverview] = useState<Overview | null>(null)
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [tab, setTab] = useState<'desa' | 'petugas' | 'sms'>('desa')
  const [selected, setSelected] = useState<string | null>(null)
  const [version, setVersion] = useState(0)
  const [busy, setBusy] = useState<string | null>(null) // 'start:<scenario>' | 'stop' | 'logout'
  const [notice, setNotice] = useState<string | null>(null)
  const [loadError, setLoadError] = useState(false)

  useEffect(() => {
    apiGet<Me>('/api/auth/me').then(setMe).catch(() => setMe(null))
  }, [])

  useEffect(() => {
    // After a reload, only keep the stored Gladi if the server still has it running.
    const restored = storedDrillId()
    if (!me || !restored) return
    apiGet<{ id: number; ended_at: string | null }[]>('/api/gladi/runs')
      .then((runs) => { if (!runs.some((r) => r.id === restored && !r.ended_at)) setDrillId(0) })
      .catch(() => setDrillId(0))
  }, [me, setDrillId])

  const refresh = useCallback(() => {
    apiGet<Overview>(`/api/bpbd/overview?drill_run_id=${drillId}`)
      .then((o) => { setOverview(o); setLoadError(false) })
      .catch(() => setLoadError(true))
    setVersion((v) => v + 1)
  }, [drillId])

  useEffect(() => {
    if (!me) return
    refresh()
    apiGet<Scenario[]>('/api/gladi/scenarios').then(setScenarios).catch(() => undefined)
    let timer: ReturnType<typeof setTimeout> | undefined
    const stop = subscribe(drillId, () => {
      clearTimeout(timer)
      timer = setTimeout(refresh, 300)
    })
    const poll = setInterval(refresh, 15_000)
    return () => {
      stop()
      clearInterval(poll)
      clearTimeout(timer)
    }
  }, [me, drillId, refresh])

  const eventsById = useMemo(() => Object.fromEntries((overview?.events ?? []).map((e) => [e.id, e])), [overview])

  if (me === undefined) return <p className="p-8 text-muted">Memuat…</p>
  if (me === null) return <Login onDone={setMe} />

  // One action at a time: the pressed button shows it is working, and a failure is said out loud, never swallowed.
  async function run(key: string, action: () => Promise<void>, failure: string) {
    if (busy) return
    setBusy(key)
    setNotice(null)
    try {
      await action()
    } catch (e) {
      setNotice(e instanceof ApiError ? e.message : failure)
    } finally {
      setBusy(null)
    }
  }
  const startGladi = (id: string) =>
    run(`start:${id}`, async () => {
      const r = await apiPost<{ drill_run_id: number }>('/api/gladi/start', { scenario_id: id })
      setOverview(null)
      setSelected(null)
      setTab('desa')
      setDrillId(r.drill_run_id)
    }, 'Latihan belum bisa dimulai. Periksa sambungan internet lalu coba lagi.')
  const stopGladi = () =>
    run('stop', async () => {
      await apiPost(`/api/gladi/${drillId}/stop`)
      setOverview(null)
      setSelected(null)
      setTab('desa')
      setDrillId(0)
    }, 'Latihan belum bisa diakhiri. Coba lagi.')
  const logout = () =>
    run('logout', async () => {
      await apiPost('/api/auth/logout')
      setDrillId(0)
      setMe(null)
    }, 'Belum bisa keluar. Coba lagi.')

  const k = overview?.kpi
  const villages = overview?.villages ?? []
  const selectedRow = villages.find((v) => v.kode === selected)

  return (
    <div className="min-h-screen">
      {drillId > 0 && <DrillBanner factor={overview?.clock_factor} />}
      <header className="flex items-center justify-between border-b border-line bg-surface px-5 py-3">
        <Brand />
        <div className="flex items-center gap-4 text-sm">
          <span className="text-muted">{me.username} ({me.role === 'demo' ? 'akun juri' : me.role})</span>
          <button onClick={logout} disabled={busy !== null} className="flex items-center gap-1 font-semibold text-primary disabled:opacity-60"><LogOut size={16} aria-hidden /> {busy === 'logout' ? 'Keluar…' : 'Keluar'}</button>
        </div>
      </header>

      <main className="mx-auto grid max-w-[1400px] gap-6 px-5 py-6 lg:grid-cols-[1.35fr_1fr]">
        <section className="flex flex-col">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">Dashboard BPBD</h1>
              <p className="text-sm text-muted">{drillId ? `Gladi #${drillId}` : 'Kejadian nyata dari MAGMA'}</p>
            </div>
            {drillId > 0 && (
              <button onClick={stopGladi} disabled={busy !== null} className="rounded-lg border border-primary px-4 py-2 text-sm font-semibold text-primary disabled:opacity-60">
                {busy === 'stop' ? 'Mengakhiri…' : 'Akhiri Gladi'}
              </button>
            )}
          </div>
          {notice && <p role="alert" className="mt-3 rounded-lg border border-st-merah bg-surface px-4 py-2 text-sm font-semibold text-st-merah">{notice}</p>}
          {busy?.startsWith('start:') && (
            <p role="status" className="mt-3 rounded-lg bg-surface px-4 py-2 text-sm font-semibold text-primary">
              Menyiapkan latihan: menentukan desa terdampak dan menyiapkan kartu tugas…
            </p>
          )}
          {!k && (loadError
            ? <p role="alert" className="mt-4 text-sm font-semibold text-st-merah">Data dashboard belum bisa dimuat. Dicoba lagi otomatis tiap 15 detik.</p>
            : <p role="status" className="mt-4 text-sm text-muted">Memuat data…</p>)}
          {k && (
            <dl className="mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-4">
              {[
                ['Desa sudah menerima', `${k.reached_pct}% dari ${k.villages_targeted}`],
                ['Median waktu konfirmasi', formatDuration(k.median_ack_s)],
                ['Desa dieskalasi', String(k.escalated_villages)],
                ['Minta bantuan', String(k.help_requests)],
              ].map(([label, value]) => (
                <div key={label} className="bg-surface px-4 py-3">
                  <dt className="text-xs text-muted">{label}</dt>
                  <dd className="text-xl font-bold tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
          )}
          <div className="mt-4 flex-1">
            <DesaMap villages={villages} selected={selected} onSelect={setSelected} />
          </div>
          {!drillId && (
            <section className="mt-6">
              <h2 className="text-lg font-bold">Latihan (Gladi)</h2>
              <p className="text-sm text-muted">Memutar ulang data resmi MAGMA tanpa diubah, berlabel latihan. Waktu dipercepat agar eskalasi terlihat.</p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                {scenarios.map((s) => (
                  <div key={s.id} className="rounded-xl border border-line bg-surface p-4">
                    <p className="font-semibold">{s.judul}</p>
                    <p className="mt-1 text-sm text-muted">{s.deskripsi}</p>
                    <button onClick={() => startGladi(s.id)} disabled={busy !== null} aria-busy={busy === `start:${s.id}`}
                      className="mt-3 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" aria-label={`Mulai ${s.judul}`}>
                      {busy === `start:${s.id}` ? 'Memulai…' : 'Mulai latihan'}
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </section>

        <section className="space-y-5">
          {selected && <VillageDrawer kode={selected} event={selectedRow ? eventsById[selectedRow.event_id] : undefined} version={version} onClose={() => setSelected(null)} />}

          {overview && overview.phone_queue.length > 0 && (
            <section className="rounded-xl border-2 border-st-merah bg-surface p-4">
              <h2 className="flex items-center gap-2 font-bold text-st-merah"><PhoneCall size={18} aria-hidden /> Telepon sekarang</h2>
              <ul className="mt-2 space-y-2 text-sm">
                {overview.phone_queue.slice(0, 8).map((v) => (
                  <li key={v.kode}>
                    <span className="font-semibold">{v.nama}</span> belum menjawab ·{' '}
                    {v.contacts.map((c) => (
                      <a key={c.phone} className="mr-2 font-semibold text-primary underline" href={`tel:${c.phone}`}>{c.role.toLowerCase()} {c.phone}</a>
                    ))}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {overview && overview.help_queue.length > 0 && (
            <section className="rounded-xl border-2 border-help bg-surface p-4">
              <h2 className="font-bold text-help">Butuh bantuan</h2>
              <ul data-testid="help-queue" className="mt-2 space-y-1 text-sm">
                {overview.help_queue.map((v) => (
                  <li key={`${v.kode}${v.role}`}>
                    <button className="font-semibold text-ink underline" onClick={() => setSelected(v.kode)}>{v.nama}</button> · {v.role.toLowerCase()}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <div role="tablist" aria-label="Panel" className="flex gap-1 border-b border-line">
            {(
              [
                ['desa', 'Status desa'],
                ...(drillId ? [['petugas', 'Petugas desa'], ['sms', 'Simulator SMS']] : []),
              ] as [typeof tab, string][]
            ).map(([id, label]) => (
              <button key={id} id={`tab-${id}`} role="tab" aria-selected={tab === id} aria-controls={`panel-${id}`} onClick={() => setTab(id)}
                className={`px-3 py-2 text-sm font-semibold ${tab === id ? 'border-b-2 border-primary text-primary' : 'text-muted'}`}>
                {label}
              </button>
            ))}
          </div>

          <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`} className="space-y-5">
          {tab === 'desa' && overview && overview.events.length > 0 && (
            <section className="rounded-xl border border-line bg-surface p-4">
              <h2 className="font-bold">Kejadian</h2>
              <ul className="mt-2 divide-y divide-line text-sm" data-testid="event-list">
                {overview.events.slice(0, 6).map((e) => (
                  <li key={e.id} className="py-2">
                    <div className="flex justify-between gap-3">
                      <span>{e.title}</span>
                      <Link to={`/bpbd/laporan/${e.id}`} className="shrink-0 font-semibold text-primary underline">Laporan</Link>
                    </div>
                    <StaleBadge stale={e.stale} fetchedAt={e.fetched_at} />
                    <SumberMagma text={e.attribution} className="mt-1" />
                  </li>
                ))}
              </ul>
            </section>
          )}
          {tab === 'desa' && (
            <ul className="max-h-[560px] divide-y divide-line overflow-auto rounded-xl border border-line bg-surface">
              {villages.length === 0 && <li className="p-4 text-sm text-muted">Belum ada desa yang menerima kartu. Mulai latihan atau tunggu kejadian dari MAGMA.</li>}
              {villages.map((v) => (
                <li key={v.kode} data-testid="village-row">
                  <button onClick={() => setSelected(v.kode)} aria-current={v.kode === selected ? 'true' : undefined}
                    className={`flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left hover:bg-paper ${v.kode === selected ? 'bg-paper shadow-[inset_4px_0_0_#0f5c6e]' : ''}`}>
                    <span>
                      <span className="font-semibold">{v.nama}</span>
                      <span className="block text-xs text-muted">Kec. {v.kecamatan} · {v.zone.replace('_', '/')}</span>
                    </span>
                    <span className="flex items-center gap-2 text-sm">
                      <span aria-hidden className="h-3 w-3 rounded-full" style={{ background: STATUS_COLOR[v.status] }} />
                      {STATUS_LABEL[v.status]}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {tab === 'petugas' && drillId > 0 && <GladiContacts drillId={drillId} />}
          {tab === 'sms' && drillId > 0 && <SmsSimulator drillId={drillId} version={version} onChange={refresh} />}
          </div>
        </section>
      </main>
    </div>
  )
}
