import { CalendarDays, CloudRain, LogOut, Mountain, Radio } from 'lucide-react'
import { type FormEvent, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Brand } from '../components/Brand'
import { DesaMap } from '../components/DesaMap'
import { DrillBanner } from '../components/DrillBanner'
import { KpiTiles } from '../components/KpiTiles'
import { StaleBadge } from '../components/StaleBadge'
import { SumberMagma } from '../components/SumberMagma'
import { PhoneQueue } from '../components/PhoneQueue'
import { type Status, StatusBar } from '../components/StatusBar'
import { VillageDrawer } from '../components/VillageDrawer'
import { VillageList } from '../components/VillageList'
import { ApiError, apiGet, apiPost } from '../lib/api'
import { subscribe } from '../lib/sse'
import { formatClock } from '../lib/time'
import type { GladiRun, Overview } from '../lib/types'
import { GladiContacts } from './GladiPanel'
import { SmsSimulator } from './SmsSimulator'

type Me = { username: string; role: string }

// Nothing was sent to anyone, for one of two different reasons; say which, never lump them together.
const emptyTitle = (c: Record<Status, number>) =>
  [c.ABU > 0 && `${c.ABU} desa ditahan (mode demo)`, c.TANPA_KONTAK > 0 && `${c.TANPA_KONTAK} desa belum punya kontak petugas`].filter(Boolean).join(', ')
type Scenario = { id: string; judul: string; deskripsi: string }

// Each scenario reads differently on the page: its own icon and a one-line kind, so the three are not mistaken for each other.
const SCENARIO_KIND: Record<string, { icon: typeof Mountain; kind: string }> = {
  merapi_siaga: { icon: Mountain, kind: 'Gunung api' },
  hujan_banyumas: { icon: CloudRain, kind: 'Hujan lebat dan gerakan tanah' },
  prakiraan_banyumas: { icon: CalendarDays, kind: 'Prakiraan bulanan' },
}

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
        <button disabled={busy} className="btn btn-primary w-full py-3 disabled:opacity-60">{busy ? 'Masuk…' : 'Masuk'}</button>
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
  const [filter, setFilter] = useState<Status | null>(null)
  const [runs, setRuns] = useState<GladiRun[]>([])
  const side = useRef<HTMLElement>(null)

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

  // A Gladi started on another device or tab is invisible to this tab's own drillId, so offer to follow it.
  useEffect(() => {
    if (!me || drillId) return
    apiGet<GladiRun[]>('/api/gladi/runs').then(setRuns).catch(() => setRuns([]))
  }, [me, drillId])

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

  // The village detail opens at the top of the side pane: bring it into view, wherever the list was scrolled to.
  useEffect(() => {
    if (selected) side.current?.scrollTo?.({ top: 0, behavior: 'smooth' })
  }, [selected])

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
  const counts = villages.reduce<Record<Status, number>>((n, v) => ({ ...n, [v.status]: n[v.status] + 1 }), { UNGU: 0, MERAH: 0, KUNING: 0, HIJAU: 0, ABU: 0, TANPA_KONTAK: 0 })
  const targeted = k?.villages_targeted ?? 0
  const running = !drillId ? runs.find((r) => !r.ended_at) : undefined

  return (
    <div className="min-h-screen">
      {drillId > 0 && <DrillBanner factor={overview?.clock_factor} />}
      <header className="bg-basalt text-white">
        <div className="mx-auto flex max-w-[1400px] items-center justify-between px-5 py-3">
          <Brand tone="dark" />
          <div className="flex items-center gap-4 text-sm">
            <Link to="/bpbd/petugas" className="font-semibold text-white underline-offset-4 hover:underline">Daftar petugas</Link>
            <span className="text-ash">{me.username} ({me.role === 'demo' ? 'akun juri' : me.role})</span>
            <button onClick={logout} disabled={busy !== null} className="flex items-center gap-1 font-semibold text-white underline-offset-4 hover:underline disabled:opacity-60"><LogOut size={16} aria-hidden /> {busy === 'logout' ? 'Keluar…' : 'Keluar'}</button>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-[1400px] gap-6 px-5 py-6 lg:grid-cols-[1.35fr_1fr]">
        <section className="flex flex-col">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="font-display text-3xl font-bold">Dashboard BPBD</h1>
              <p className="text-sm text-muted">{drillId ? `Gladi #${drillId}` : 'Kejadian nyata dari MAGMA'}</p>
            </div>
            {drillId > 0 && (
              <button onClick={stopGladi} disabled={busy !== null} className="btn btn-outline px-4 py-2 text-sm disabled:opacity-60">
                {busy === 'stop' ? 'Mengakhiri…' : 'Akhiri Gladi'}
              </button>
            )}
          </div>
          {running && (
            <div role="status" className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-4 py-3 text-sm">
              <div className="flex items-start gap-2">
                <Radio size={16} aria-hidden className="mt-0.5 shrink-0 text-primary" />
                <div>
                  <p className="font-semibold">{running.judul}</p>
                  <p className="text-xs text-muted">Gladi #{running.id} masih berjalan sejak pukul {formatClock(running.started_at)}.</p>
                </div>
              </div>
              <button onClick={() => setDrillId(running.id)} className="btn btn-primary rounded-md px-3 py-1.5">Pantau Gladi #{running.id}</button>
            </div>
          )}
          {notice && <p role="alert" className="mt-3 rounded-lg border border-st-merah bg-surface px-4 py-2 text-sm font-semibold text-st-merah">{notice}</p>}
          {busy?.startsWith('start:') && (
            <p role="status" className="mt-3 rounded-lg bg-surface px-4 py-2 text-sm font-semibold text-primary">
              Menyiapkan latihan: menentukan desa terdampak dan menyiapkan kartu tugas…
            </p>
          )}
          {!k && (loadError
            ? <p role="alert" className="mt-4 text-sm font-semibold text-st-merah">Data dashboard belum bisa dimuat. Dicoba lagi otomatis tiap 15 detik.</p>
            : <p role="status" className="mt-4 text-sm text-muted">Memuat data…</p>)}
          {k && targeted > 0 && <div className="mt-4"><KpiTiles kpi={k} /></div>}
          {k && targeted === 0 && (
            <div className="mt-4 rounded-xl border border-line bg-surface p-5">
              <h2 className="font-display text-xl font-bold">{villages.length === 0 ? 'Belum ada desa yang perlu dipantau' : emptyTitle(counts)}</h2>
              <p className="mt-1 text-sm text-muted">
                {villages.length === 0
                  ? drillId
                    ? 'Latihan ini belum menetapkan desa. Tunggu beberapa detik; kartu tugas disiapkan otomatis.'
                    : 'Tidak ada kejadian MAGMA yang sedang memicu kartu tugas. Mulai latihan (Gladi) di bawah untuk mencoba seluruh rantai dari awal.'
                  : [
                      counts.ABU > 0 && 'Kartu tugas sudah disiapkan, tetapi tidak dikirim ke petugas karena mode demo aktif. Tidak ada SMS atau notifikasi yang keluar.',
                      counts.TANPA_KONTAK > 0 && 'Desa yang belum punya petugas terdaftar tidak menerima kartu tugas; desa ini perlu dihubungi lewat jalur lain.',
                    ].filter(Boolean).join(' ')}
              </p>
              {counts.TANPA_KONTAK > 0 && (
                <Link to="/bpbd/petugas" className="btn btn-primary mt-3 px-4 py-2 text-sm">Daftarkan petugas desa</Link>
              )}
            </div>
          )}
          {villages.length > 0 && (
            <div className="mt-4">
              <StatusBar counts={counts} active={filter} onPick={setFilter} />
            </div>
          )}
          {villages.length > 0 && (
            <div className="mt-4 flex-1">
              <DesaMap villages={villages} selected={selected} onSelect={setSelected} />
            </div>
          )}
          {!drillId && (
            <section className="mt-6">
              <h2 className="font-display text-xl font-bold">Latihan (Gladi)</h2>
              <p className="text-sm text-muted">Memutar ulang data resmi MAGMA tanpa diubah, berlabel latihan. Waktu dipercepat agar eskalasi terlihat.</p>
              <ul className="mt-3 divide-y divide-line rounded-xl border border-line bg-surface">
                {scenarios.map((s) => {
                  const meta = SCENARIO_KIND[s.id]
                  const Icon = meta?.icon ?? Mountain
                  return (
                    <li key={s.id} className="flex flex-wrap items-start gap-4 p-4">
                      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-basalt text-white"><Icon size={20} aria-hidden /></span>
                      <div className="min-w-0 flex-1 basis-60">
                        <p className="font-semibold">{s.judul}</p>
                        {meta && <p className="text-xs text-muted">{meta.kind}</p>}
                        <p className="mt-1 text-sm text-muted">{s.deskripsi}</p>
                      </div>
                      <button onClick={() => startGladi(s.id)} disabled={busy !== null} aria-busy={busy === `start:${s.id}`}
                        className="btn btn-primary px-4 py-2 text-sm disabled:opacity-60" aria-label={`Mulai ${s.judul}`}>
                        {busy === `start:${s.id}` ? 'Memulai…' : 'Mulai latihan'}
                      </button>
                    </li>
                  )
                })}
              </ul>
            </section>
          )}
        </section>

        {/* On a wide screen the side pane stays in view and scrolls on its own, so a long list never stretches the page. */}
        <section ref={side} className="space-y-5 lg:sticky lg:top-4 lg:-m-1 lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:overflow-y-auto lg:p-1">
          {overview && <PhoneQueue queue={overview.phone_queue} onRecorded={refresh} onOpen={setSelected} />}

          {overview && overview.help_queue.length > 0 && (
            <section className="rounded-xl border-2 border-help bg-surface p-4">
              <h2 className="font-bold text-help">Butuh bantuan</h2>
              <ul data-testid="help-queue" className="mt-2 space-y-1 text-sm">
                {overview.help_queue.map((v) => (
                  <li key={`${v.kode}${v.role}`}>
                    <button className="font-semibold text-ink underline hover:text-primary" onClick={() => setSelected(v.kode)}>{v.nama}</button> · {v.role.toLowerCase()}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {selected && <VillageDrawer kode={selected} event={selectedRow ? eventsById[selectedRow.event_id] : undefined} version={version} onClose={() => setSelected(null)} />}

          <div role="tablist" aria-label="Panel" className="flex gap-1 border-b border-line">
            {(
              [
                ['desa', 'Status desa', false],
                ...(drillId ? [['petugas', 'Petugas desa', true], ['sms', 'Simulator SMS', true]] : []),
              ] as [typeof tab, string, boolean][]
            ).map(([id, label, gladiOnly]) => (
              <button key={id} id={`tab-${id}`} role="tab" aria-selected={tab === id} aria-controls={`panel-${id}`} onClick={() => setTab(id)}
                className={`rounded-t-md px-3 py-2 text-sm font-semibold transition-colors ${tab === id ? 'border-b-2 border-primary text-primary' : 'text-muted hover:bg-primary/10 hover:text-ink'}`}>
                {label}
                {gladiOnly && <span className="ml-1.5 rounded bg-drill/10 px-1.5 py-0.5 text-[10px] font-bold text-drill">Gladi</span>}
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
                      <Link to={`/bpbd/laporan/${e.id}`} className="link shrink-0 font-semibold">Laporan</Link>
                    </div>
                    <StaleBadge stale={e.stale} fetchedAt={e.fetched_at} />
                    <SumberMagma text={e.attribution} className="mt-1" />
                  </li>
                ))}
              </ul>
            </section>
          )}
          {tab === 'desa' && <VillageList villages={villages} selected={selected} filter={filter} onSelect={setSelected} />}
          {tab === 'petugas' && drillId > 0 && <GladiContacts drillId={drillId} />}
          {tab === 'sms' && drillId > 0 && <SmsSimulator drillId={drillId} version={version} onChange={refresh} />}
          </div>
        </section>
      </main>
    </div>
  )
}
