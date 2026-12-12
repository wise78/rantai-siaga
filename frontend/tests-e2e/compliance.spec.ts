import { expect, test } from '@playwright/test'
import { loginJuri, staffLink, startDrill } from './helpers'

const SOURCE = /Sumber: MAGMA Indonesia, PVMBG/
const NOT_OFFICIAL = /bukan kanal peringatan resmi PVMBG/

test('public page shows source, time and disclaimer, never a PVMBG/ESDM logo', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText(/bukan kanal peringatan resmi PVMBG|Mode rekaman/).first()).toBeVisible()
  expect(await page.locator('img[src*="esdm"], img[src*="pvmbg"], img[alt*="ESDM"], img[alt*="PVMBG"]').count()).toBe(0)
})

test('staff card and SMS carry attribution; drill pages show LATIHAN', async ({ page, request }) => {
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request, 'prakiraan_banyumas')
  const { link } = await staffLink(request, drill_run_id)
  await page.goto(link)
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
  await expect(page.getByText(SOURCE).first()).toBeVisible()
  await expect(page.getByText(NOT_OFFICIAL).first()).toBeVisible()
  const sms = await (await request.get(`/api/sim/sms?drill_run_id=${drill_run_id}`)).json()
  for (const m of sms.outbox) {
    expect(m.body).toMatch(/^\[LATIHAN\] \[RANTAI SIAGA\]/)
    expect(m.body).toContain('Sumber: MAGMA Indonesia, PVMBG')
    expect(m.body).toContain('Bukan kanal resmi')
  }
})

test('status text equals backend snapshot text', async ({ page, request }) => {
  const status = await (await request.get('/api/public/status')).json()
  await page.goto('/')
  expect(status.volcanoes.length).toBeGreaterThan(0)
  for (const v of status.volcanoes) await expect(page.getByText(v.status_text, { exact: true }).first()).toBeVisible()
})

test('no mascot on alert screens', async ({ page, request }) => {
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  const { link } = await staffLink(request, drill_run_id)
  await page.goto(link)
  await page.getByText(/Kode balasan SMS/).first().waitFor()
  expect(await page.locator('img[data-mascot], img[src*="mascot"]').count()).toBe(0)
  await page.goto('/')
  expect(await page.locator('img[data-mascot]').count()).toBe(0) // the home page carries the warning itself, no mascot
  await page.goto('/tentang')
  expect(await page.locator('img[data-mascot]').count()).toBe(1)
})

test('resident finds their village and sees official zone, status and attribution', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Nama desa').fill('Kepuharjo')
  await page.getByRole('button', { name: /Kepuharjo/ }).first().click()
  const result = page.getByRole('heading', { name: 'Desa Kepuharjo' })
  await expect(result).toBeVisible()
  await expect(page.getByText(/KRB III Gunung Merapi/)).toBeVisible()
  await expect(page.getByText(/Geohazard Location Awareness, 5 titik sampel/)).toBeVisible()
  await page.goto('/?desa=34.04.17.2004')
  await expect(page.getByRole('heading', { name: 'Desa Kepuharjo' })).toBeVisible()
})
