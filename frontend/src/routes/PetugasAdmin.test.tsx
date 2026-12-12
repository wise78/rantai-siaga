import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PetugasAdmin } from './PetugasAdmin'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const ROWS = [
  { id: 7, kode_desa: '34.04.17.2004', desa: 'Kepuharjo', kecamatan: 'Cangkringan', role: 'KADES', nama: 'Pak Budi', phone: '+62812****7890', active: true, ntfy_topic: 'rs_abc', ntfy_server: 'https://x.test/ntfy' },
  { id: 8, kode_desa: '34.04.17.2004', desa: 'Kepuharjo', kecamatan: 'Cangkringan', role: 'RELAWAN', nama: 'Bu Sari', phone: '+62812****0002', active: false, ntfy_topic: 'rs_def', ntfy_server: 'https://x.test/ntfy' },
]
const REGISTERED = {
  petugas: { id: 9, kode_desa: '34.04.17.2004', desa: 'Kepuharjo', role: 'KADES', nama: 'Pak Budi', phone: '+6281234567890', active: true },
  link: '/d/tok-rahasia-123', ntfy: { server: 'https://x.test/ntfy', topic: 'rs_topik123' },
}

type Call = { url: string; method: string; body?: Record<string, string> }
function serve(role: 'admin' | 'demo' | null, overrides: Record<string, () => Response> = {}) {
  const calls: Call[] = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    calls.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined })
    const hit = overrides[`${method} ${url}`]
    if (hit) return hit()
    if (url === '/api/auth/me') return role ? json({ username: role === 'admin' ? 'admin' : 'juri', role }) : json({ detail: 'Silakan masuk' }, 401)
    if (url === '/api/bpbd/petugas') return json(ROWS)
    if (url.startsWith('/api/public/desa/cari')) return json([{ kode: '34.04.17.2004', nama: 'Kepuharjo', kecamatan: 'Cangkringan', kabupaten: 'Kabupaten Sleman' }])
    if (method === 'POST' && url === '/api/admin/petugas') return json(REGISTERED)
    if (method === 'POST' && url.includes('/revoke')) return json({ ok: true })
    return json({}, 404)
  })
  return calls
}
const open = () => render(<MemoryRouter><PetugasAdmin /></MemoryRouter>)

async function fillForm(phone = '0812 3456 7890') {
  fireEvent.change(await screen.findByLabelText('Cari desa'), { target: { value: 'kepu' } })
  fireEvent.click(await screen.findByRole('button', { name: /Kepuharjo/ }))
  fireEvent.change(screen.getByLabelText('Peran'), { target: { value: 'KADES' } })
  fireEvent.change(screen.getByLabelText('Nama'), { target: { value: 'Pak Budi' } })
  fireEvent.change(screen.getByLabelText('Nomor HP'), { target: { value: phone } })
}

describe('PetugasAdmin', () => {
  afterEach(() => vi.restoreAllMocks())

  it('lets an admin register a person and shows the personal link and push details', async () => {
    const calls = serve('admin')
    open()
    await fillForm()
    fireEvent.click(screen.getByRole('button', { name: 'Daftarkan' }))
    const done = await screen.findByRole('region', { name: 'Petugas terdaftar' })
    expect(within(done).getByDisplayValue(`${window.location.origin}/d/tok-rahasia-123`)).toBeInTheDocument()
    expect(within(done).getByText(/hanya tampil sekali/i)).toBeInTheDocument()
    expect(within(done).getByDisplayValue('https://x.test/ntfy')).toBeInTheDocument()
    expect(within(done).getByDisplayValue('rs_topik123')).toBeInTheDocument()
    expect(calls.find((c) => c.method === 'POST')?.body).toEqual({ kode_desa: '34.04.17.2004', role: 'KADES', nama: 'Pak Budi', phone: '0812 3456 7890' })
  })

  it('refuses an obviously wrong number before asking the server', async () => {
    const calls = serve('admin')
    open()
    await fillForm('12345')
    fireEvent.click(screen.getByRole('button', { name: 'Daftarkan' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/nomor seluler Indonesia/i)
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })

  it('tells the admin what the server said when a registration is refused', async () => {
    serve('admin', { 'POST /api/admin/petugas': () => json({ detail: 'Nomor ini sudah terdaftar untuk petugas lain' }, 409) })
    open()
    await fillForm()
    fireEvent.click(screen.getByRole('button', { name: 'Daftarkan' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nomor ini sudah terdaftar untuk petugas lain')
  })

  it('shows judges the list with masked numbers and no form', async () => {
    serve('demo')
    open()
    expect(await screen.findByText('Pak Budi')).toBeInTheDocument()
    expect(screen.getByText('+62812****7890')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Daftarkan' })).toBeNull()
    expect(screen.queryByRole('button', { name: /Cabut/ })).toBeNull()
    expect(screen.getByText(/Hanya admin BPBD/)).toBeInTheDocument()
  })

  it('revokes a person after confirming, and gives revoked people no more actions', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const calls = serve('admin')
    open()
    const row = (await screen.findByText('Pak Budi')).closest('li')!
    fireEvent.click(within(row).getByRole('button', { name: /Cabut/ }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/admin/contacts/7/revoke')).toBe(true))
    const revoked = screen.getByText('Bu Sari').closest('li')!
    expect(within(revoked).getByText('Dicabut')).toBeInTheDocument()
    expect(within(revoked).queryByRole('button')).toBeNull()
  })

  it('asks to sign in first when there is no session', async () => {
    serve(null)
    open()
    expect(await screen.findByRole('link', { name: /Masuk/ })).toHaveAttribute('href', '/bpbd')
  })
})
