import { expect, test } from '@playwright/test'
import { loginJuri, staffLink, startDrill, stopDrill } from './helpers'

test('petugas sees card with attribution and can confirm', async ({ page, request }) => {
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  const { link } = await staffLink(request, drill_run_id)

  await page.goto(link)
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
  await expect(page.getByText('Level III (Siaga)').first()).toBeVisible()
  await expect(page.getByText(/Sumber: MAGMA Indonesia, PVMBG/).first()).toBeVisible()
  await expect(page.getByText(/bukan kanal peringatan resmi PVMBG/).first()).toBeVisible()
  await page.getByRole('button', { name: /Diterima/ }).first().click()
  await expect(page.getByText('Status Anda: Diterima').first()).toBeVisible()
})

test('the confirmation sits beside the guidance on a wide screen and below it on a phone', async ({ browser, request }) => {
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  const { link } = await staffLink(request, drill_run_id)

  for (const [viewport, beside] of [[{ width: 1440, height: 900 }, true], [{ width: 390, height: 844 }, false]] as const) {
    const page = await (await browser.newContext({ viewport })).newPage()
    await page.goto(link)
    const guide = (await page.getByText('Panduan tindakan lokal untuk peran Anda').first().boundingBox())!
    const confirm = (await page.getByRole('button', { name: /Diterima/ }).first().boundingBox())!
    if (beside) {
      expect(confirm.x).toBeGreaterThanOrEqual(guide.x + guide.width) // the right-hand pane, not the same column
      const card = (await page.locator('article').first().boundingBox())!
      expect(card.width).toBeGreaterThan(900) // the card uses the page; no empty strips on both sides
    } else {
      expect(confirm.y).toBeGreaterThan(guide.y) // one column: guidance first, then the buttons
      expect(confirm.x).toBeLessThan(guide.x + guide.width)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true) // no sideways scroll
  }
})

test('a drill that has ended leaves no card behind on the petugas page', async ({ page, request }) => {
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  const { link } = await staffLink(request, drill_run_id)
  await stopDrill(request, drill_run_id)

  // Other drills may still be running (and the same simulated contact belongs to them): look only at this one.
  const answer = page.waitForResponse((r) => r.url().includes('/api/petugas/me'))
  await page.goto(link)
  const me = (await (await answer).json()) as { deliveries: { drill_run_id: number }[]; ended_drills: number }
  expect(me.deliveries.map((d) => d.drill_run_id)).not.toContain(drill_run_id)
  expect(me.ended_drills).toBeGreaterThanOrEqual(1)
  await expect(page.getByText(/Kode balasan SMS/)).toHaveCount(me.deliveries.length)
})
