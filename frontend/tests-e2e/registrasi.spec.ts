import { expect, test } from '@playwright/test'
import { expectControlsRespond } from './helpers'

const ADMIN = process.env.E2E_ADMIN_PASSWORD ?? 'admin-e2e-123'
const CSRF = { 'X-Requested-With': 'rantai' }

// Writes a real (non-simulated) person into the database, so it only runs against the throwaway local stack.
test.skip(!!process.env.E2E_BASE_URL, 'registers a person: local stack only')

test('admin registers a petugas, the next drill reaches them, their link opens the card', async ({ page }) => {
  await page.goto('/bpbd')
  await page.getByLabel('Nama pengguna').fill('admin')
  await page.getByLabel('Kata sandi').fill(ADMIN)
  await page.getByRole('button', { name: 'Masuk' }).click()
  await page.getByRole('link', { name: 'Daftar petugas' }).click()
  await expect(page.getByRole('heading', { name: 'Daftar petugas' })).toBeVisible()

  // find a village the drill reaches: start one, read its first village, end it, then register someone there
  const probe = (await (await page.request.post('/api/gladi/start', { data: { scenario_id: 'merapi_siaga' }, headers: CSRF })).json()).drill_run_id
  const village = (await (await page.request.get(`/api/gladi/${probe}/contacts`)).json())[0] as { nama: string; kecamatan: string }
  await page.request.post(`/api/gladi/${probe}/stop`, { headers: CSRF })

  await page.getByLabel('Cari desa').fill(village.nama)
  await page.getByRole('button', { name: new RegExp(`${village.nama}.*Kec. ${village.kecamatan}`) }).first().click()
  await page.getByLabel('Peran').selectOption('RELAWAN')
  const digits = String(Math.floor(Math.random() * 1e8)).padStart(8, '0') // fresh per run: the local DB keeps people
  const nama = `Bu Sari ${digits}`
  await page.getByLabel('Nama').fill(nama)
  await page.getByLabel('Nomor HP').fill(`0812 ${digits}`)
  await page.getByRole('button', { name: 'Daftarkan' }).click()
  const done = page.getByRole('region', { name: 'Petugas terdaftar' })
  await expect(done).toBeVisible()
  const link = await done.getByLabel('Tautan pribadi', { exact: true }).inputValue()
  await expect(page.getByRole('listitem').filter({ hasText: nama })).toContainText(`+62812${digits}`)
  await expectControlsRespond(page) // copy, close, change, new link, revoke: every control on the registration page

  const drill = (await (await page.request.post('/api/gladi/start', { data: { scenario_id: 'merapi_siaga' }, headers: CSRF })).json()).drill_run_id
  const staff = await (await page.context().browser()!.newContext()).newPage()
  await staff.goto(link)
  await expect(staff.getByRole('heading', { name: `Desa ${village.nama}` })).toBeVisible()
  await expect(staff.getByText(nama)).toBeVisible()
  await expect(staff.getByText(/kontak simulasi/)).toHaveCount(0)
  await staff.getByRole('button', { name: /Diterima/ }).first().click()
  await expect(staff.getByText('Status Anda: Diterima').first()).toBeVisible()

  // what a push opens: no token in the URL, so the phone forwards to the card it already saved
  await staff.goto('/d')
  await expect(staff).toHaveURL(link)

  await page.request.post(`/api/gladi/${drill}/stop`, { headers: CSRF })

  // revoking ends the personal link at once
  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: `Cabut ${nama}` }).click()
  await expect(page.getByRole('listitem').filter({ hasText: nama })).toContainText('Dicabut')
  await staff.reload()
  await expect(staff.getByText(/sudah dicabut/)).toBeVisible()
})
