import { expect, test } from '@playwright/test'
import { loginJuri, staffLink, startDrill } from './helpers'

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
