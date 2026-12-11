import { test } from '@playwright/test'
import { loginJuri, staffLink, startDrill } from './helpers'

const OUT = process.env.SHOTS_DIR ?? '../.superpowers/shots'

test('screens', async ({ page, request }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/')
  await page.waitForTimeout(800)
  await page.screenshot({ path: `${OUT}/public.png`, fullPage: true })
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  const { link } = await staffLink(request, drill_run_id)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(link)
  await page.getByText(/Kode balasan SMS/).first().waitFor()
  await page.getByRole('button', { name: /Rekomendasi PVMBG/ }).first().click()
  await page.screenshot({ path: `${OUT}/petugas.png`, fullPage: false })
})

test('dashboard screen', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.goto('/bpbd')
  await page.getByLabel('Nama pengguna').fill('juri')
  await page.getByLabel('Kata sandi').fill(process.env.E2E_JURI_PASSWORD ?? 'juri-e2e-123')
  await page.getByRole('button', { name: 'Masuk' }).click()
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  await page.getByTestId('village-row').first().click()
  await page.waitForTimeout(2500)
  await page.screenshot({ path: `${OUT}/dashboard.png` })
})
