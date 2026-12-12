import { Check, Copy } from 'lucide-react'
import { type FormEvent, useCallback, useEffect, useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { Brand } from '../components/Brand'
import { ApiError, apiGet, apiPost } from '../lib/api'
import { ROLE_LABEL } from './PetugasInbox'

type Me = { username: string; role: string }
type Row = {
  id: number
  kode_desa: string
  desa: string
  kecamatan: string
  role: string
  nama: string
  phone: string
  active: boolean
  ntfy_topic?: string | null
  ntfy_server?: string | null
}
type Ntfy = { server: string; topic: string }
type Result = { nama: string; role: string; desa: string; link: string; ntfy: Ntfy | null }
type Hit = { kode: string; nama: string; kecamatan: string; kabupaten: string }

// Same rule as the server: an Indonesian mobile number, because the card also goes out (and is answered) by SMS.
const MOBILE = /^(\+62|62|0)8\d{8,11}$/
const field = 'mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2'

function CopyField({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false)
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold">{label}</label>
      <div className="mt-1 flex gap-2">
        <input id={id} readOnly value={value} onFocus={(e) => e.currentTarget.select()} className="min-w-0 flex-1 rounded-lg border border-line bg-paper px-3 py-2 font-mono text-sm" />
        <button
          type="button"
          onClick={() => navigator.clipboard?.writeText(value).then(() => setCopied(true))}
          className="flex shrink-0 items-center gap-1 rounded-lg border border-primary px-3 text-sm font-semibold text-primary"
          aria-label={`Salin ${label.toLowerCase()}`}
        >
          {copied ? <Check size={16} aria-hidden /> : <Copy size={16} aria-hidden />} {copied ? 'Tersalin' : 'Salin'}
        </button>
      </div>
    </div>
  )
}

function NtfySteps({ ntfy }: { ntfy: Ntfy }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">
        Notifikasi push: pasang aplikasi ntfy di HP petugas, pilih tambah langganan, aktifkan <strong className="text-ink">Use another server</strong>,
        lalu isi server dan topik di bawah. Topik ini rahasia, perlakukan seperti kata sandi.
      </p>
      <CopyField label="Server ntfy" value={ntfy.server} />
      <CopyField label="Topik ntfy" value={ntfy.topic} />
    </div>
  )
}

export function PetugasAdmin() {
  const [me, setMe] = useState<Me | null | undefined>(undefined)
  const [rows, setRows] = useState<Row[]>([])
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<Hit[]>([])
  const [desa, setDesa] = useState<Hit | null>(null)
  const [role, setRole] = useState('KADES')
  const [nama, setNama] = useState('')
  const [phone, setPhone] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState<Result | null>(null)

  const load = useCallback(() => apiGet<Row[]>('/api/bpbd/petugas').then(setRows).catch(() => setRows([])), [])
  useEffect(() => {
    apiGet<Me>('/api/auth/me').then((m) => { setMe(m); load() }).catch(() => setMe(null))
  }, [load])

  useEffect(() => {
    const term = q.trim()
    if (desa || term.length < 2) {
      setHits([])
      return
    }
    const timer = setTimeout(() => {
      apiGet<Hit[]>(`/api/public/desa/cari?q=${encodeURIComponent(term)}`).then(setHits).catch(() => setHits([]))
    }, 250)
    return () => clearTimeout(timer)
  }, [q, desa])

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    if (!desa) return setError('Pilih desa dari hasil pencarian.')
    if (nama.trim().length < 2) return setError('Isi nama petugas (minimal 2 huruf).')
    if (!MOBILE.test(phone.replace(/[\s\-().]/g, ''))) return setError('Nomor HP harus nomor seluler Indonesia, misalnya 0812 3456 7890.')
    setBusy(true)
    try {
      const r = await apiPost<{ petugas: { nama: string; role: string; desa: string }; link: string; ntfy: Ntfy | null }>(
        '/api/admin/petugas', { kode_desa: desa.kode, role, nama, phone })
      setDone({ nama: r.petugas.nama, role: r.petugas.role, desa: r.petugas.desa, link: r.link, ntfy: r.ntfy })
      setDesa(null)
      setQ('')
      setNama('')
      setPhone('')
      load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Tidak dapat menghubungi server. Periksa sambungan internet lalu coba lagi.')
    } finally {
      setBusy(false)
    }
  }

  async function revoke(row: Row) {
    if (!window.confirm(`Cabut ${row.nama}? Tautan dan notifikasi petugas ini berhenti berfungsi.`)) return
    try {
      await apiPost(`/api/admin/contacts/${row.id}/revoke`)
      load()
    } catch {
      setError('Petugas belum bisa dicabut. Coba lagi.')
    }
  }

  async function relink(row: Row) {
    if (!window.confirm(`Buat tautan baru untuk ${row.nama}? Tautan lama berhenti berfungsi.`)) return
    try {
      const r = await apiPost<{ link: string }>(`/api/admin/contacts/${row.id}/relink`)
      setDone({ nama: row.nama, role: row.role, desa: row.desa, link: r.link, ntfy: row.ntfy_server && row.ntfy_topic ? { server: row.ntfy_server, topic: row.ntfy_topic } : null })
    } catch {
      setError('Tautan baru belum bisa dibuat. Coba lagi.')
    }
  }

  if (me === undefined) return <p className="p-8 text-muted">Memuat…</p>
  if (me === null) {
    return (
      <main className="mx-auto max-w-md px-5 py-16">
        <Brand />
        <p className="mt-8">Masuk lebih dulu untuk membuka daftar petugas.</p>
        <Link to="/bpbd" className="mt-4 inline-block rounded-lg bg-primary px-4 py-2 font-semibold text-white">Masuk BPBD</Link>
      </main>
    )
  }
  const admin = me.role === 'admin'
  return (
    <div className="min-h-screen">
      <header className="bg-basalt text-white">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-5 py-3">
          <Brand tone="dark" />
          <Link to="/bpbd" className="text-sm font-semibold text-white underline-offset-4 hover:underline">Kembali ke dashboard</Link>
        </div>
      </header>
      <main className="mx-auto max-w-4xl space-y-8 px-5 py-8">
        <div>
          <h1 className="font-display text-3xl font-bold">Daftar petugas</h1>
          <p className="mt-1 max-w-[70ch] text-muted">
            Petugas yang didaftarkan di sini menerima kartu tugas lewat tautan pribadi, notifikasi push (ntfy) dan SMS, lalu
            mengonfirmasi dengan satu ketukan atau balasan SMS. Tidak ada akun atau kata sandi yang perlu diingat.
          </p>
        </div>

        {done && (
          <section aria-labelledby="done-h" className="space-y-4 rounded-xl border-2 border-ok bg-surface p-5">
            <h2 id="done-h" className="font-display text-xl font-bold">Petugas terdaftar</h2>
            <p className="font-semibold">{done.nama} · {ROLE_LABEL[done.role] ?? done.role} · Desa {done.desa}</p>
            <CopyField label="Tautan pribadi" value={`${window.location.origin}${done.link}`} />
            <p className="text-sm text-muted">
              Tautan ini hanya tampil sekali. Kirim lewat pesan pribadi kepada {done.nama}: siapa pun yang memegangnya bisa membuka kartu tugas.
              Jika hilang, buat tautan baru dari daftar di bawah.
            </p>
            {done.ntfy && <NtfySteps ntfy={done.ntfy} />}
            <button onClick={() => setDone(null)} className="text-sm font-semibold text-primary underline">Tutup</button>
          </section>
        )}

        {admin ? (
          <form onSubmit={submit} className="space-y-4 rounded-xl border border-line bg-surface p-5" noValidate>
            <h2 className="font-display text-xl font-bold">Daftarkan petugas</h2>
            {desa ? (
              <p className="flex items-center justify-between rounded-lg bg-paper px-3 py-2">
                <span><span className="text-sm text-muted">Desa</span> <strong>{desa.nama}</strong>, Kec. {desa.kecamatan}</span>
                <button type="button" onClick={() => { setDesa(null); setQ('') }} className="text-sm font-semibold text-primary underline">Ganti</button>
              </p>
            ) : (
              <div>
                <label className="block text-sm font-semibold">
                  Cari desa
                  <input value={q} onChange={(e) => setQ(e.target.value)} autoComplete="off" placeholder="Ketik nama desa" className={field} />
                </label>
                {hits.length > 0 && (
                  <ul className="mt-1 divide-y divide-line rounded-lg border border-line bg-surface">
                    {hits.map((h) => (
                      <li key={h.kode}>
                        <button type="button" onClick={() => setDesa(h)} className="w-full px-3 py-2 text-left hover:bg-paper">
                          <strong>{h.nama}</strong> <span className="text-sm text-muted">Kec. {h.kecamatan}, {h.kabupaten}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-sm font-semibold">
                Peran
                <select value={role} onChange={(e) => setRole(e.target.value)} className={field}>
                  {Object.entries(ROLE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <label className="block text-sm font-semibold">
                Nama
                <input value={nama} onChange={(e) => setNama(e.target.value)} maxLength={80} autoComplete="off" className={field} />
              </label>
            </div>
            <label className="block text-sm font-semibold">
              Nomor HP
              <input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" maxLength={30} autoComplete="off" placeholder="0812 3456 7890" className={field} />
            </label>
            {error && <p role="alert" className="text-sm font-semibold text-st-merah">{error}</p>}
            <button disabled={busy} className="rounded-lg bg-primary px-5 py-2.5 font-semibold text-white disabled:opacity-60">{busy ? 'Mendaftarkan…' : 'Daftarkan'}</button>
          </form>
        ) : (
          <p className="rounded-xl border border-line bg-surface p-4 text-sm text-muted">
            Hanya admin BPBD yang bisa mendaftarkan atau mencabut petugas. Nomor HP ditampilkan tersamar untuk akun juri.
          </p>
        )}

        <section>
          <h2 className="font-display text-xl font-bold">Sudah terdaftar ({rows.filter((r) => r.active).length})</h2>
          {rows.length === 0 ? (
            <p className="mt-2 text-muted">Belum ada petugas terdaftar. Kontak simulasi untuk latihan (Gladi) tidak ditampilkan di sini.</p>
          ) : (
            <ul className="mt-3 divide-y divide-line rounded-xl border border-line bg-surface">
              {rows.map((r) => (
                <li key={r.id} className={`p-4 ${r.active ? '' : 'text-muted'}`}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="font-semibold">{r.nama} {!r.active && <span className="ml-2 rounded bg-line px-2 py-0.5 text-xs font-semibold">Dicabut</span>}</p>
                      <p className="text-sm">{ROLE_LABEL[r.role] ?? r.role} · Desa {r.desa}, Kec. {r.kecamatan}</p>
                      <p className="text-sm tabular-nums">{r.phone}</p>
                    </div>
                    {admin && r.active && (
                      <div className="flex gap-2">
                        <button onClick={() => relink(r)} aria-label={`Tautan baru untuk ${r.nama}`} className="rounded-lg border border-primary px-3 py-1.5 text-sm font-semibold text-primary">Tautan baru</button>
                        <button onClick={() => revoke(r)} aria-label={`Cabut ${r.nama}`} className="rounded-lg border border-st-merah px-3 py-1.5 text-sm font-semibold text-st-merah">Cabut</button>
                      </div>
                    )}
                  </div>
                  {admin && r.active && r.ntfy_server && r.ntfy_topic && (
                    <details className="mt-3">
                      <summary className="cursor-pointer text-sm font-semibold text-primary">Info notifikasi ntfy</summary>
                      <div className="mt-2"><NtfySteps ntfy={{ server: r.ntfy_server, topic: r.ntfy_topic }} /></div>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  )
}
