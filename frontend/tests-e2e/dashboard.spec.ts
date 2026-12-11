import { expect, test } from '@playwright/test'

const JURI = process.env.E2E_JURI_PASSWORD ?? 'juri-e2e-123'

async function loginUi(page: import('@playwright/test').Page) {
  await page.goto('/bpbd')
  await page.getByLabel('Nama pengguna').fill('juri')
  await page.getByLabel('Kata sandi').fill(JURI)
  await page.getByRole('button', { name: 'Masuk' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard BPBD' })).toBeVisible()
}

test('dashboard turns village green after petugas confirms', async ({ page, context }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
  await page.getByRole('tab', { name: 'Petugas desa' }).click()
  const first = page.getByTestId('gladi-village').first()
  const villageName = (await first.getByTestId('village-name').innerText()).trim()
  const [staff] = await Promise.all([
    context.waitForEvent('page'),
    first.getByRole('link', { name: /Buka sebagai Relawan/ }).click(),
  ])
  await staff.getByRole('button', { name: /Diterima/ }).first().click()
  await expect(staff.getByText('Status Anda: Diterima').first()).toBeVisible()
  await page.getByRole('tab', { name: 'Status desa' }).click()
  const row = page.getByTestId('village-row').filter({ hasText: villageName })
  await expect(row.getByText('Diterima')).toBeVisible({ timeout: 5000 })
})

test('sms simulator reply 9 lands in help queue', async ({ page }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Prakiraan gerakan tanah/ }).click()
  await page.getByRole('tab', { name: 'Simulator SMS' }).click()
  const thread = page.getByTestId('sms-thread').first()
  await expect(thread.getByText(/\[LATIHAN\] \[RANTAI SIAGA\]/).first()).toBeVisible()
  await thread.getByLabel('Balasan SMS').fill('9')
  await thread.getByRole('button', { name: 'Kirim balasan' }).click()
  await expect(page.getByTestId('help-queue').getByRole('listitem').first()).toBeVisible({ timeout: 5000 })
})

test('post-event report and TOA script open', async ({ page, request }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  await page.getByRole('link', { name: 'Laporan' }).first().click()
  await expect(page.getByRole('heading', { name: 'Laporan pasca-kejadian' })).toBeVisible()
  await expect(page.getByText(/MAGMA diambil oleh Rantai Siaga|Data rekaman diputar ulang untuk latihan/)).toBeVisible()
  const { loginJuri, staffLink } = await import('./helpers')
  await loginJuri(request)
  const runs = (await (await request.get('/api/gladi/runs')).json()) as { id: number }[]
  const { link } = await staffLink(request, runs[0].id, 'TAKMIR')
  await page.goto(link)
  await page.getByRole('link', { name: /naskah pengumuman/ }).first().click()
  await expect(page.getByText('Perhatian, perhatian.')).toBeVisible()
})

test('dashboard events and village drawer carry source, time and the replay label (rule 8.x)', async ({ page }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  const events = page.getByTestId('event-list')
  await expect(events.getByText(/Sumber: MAGMA Indonesia, PVMBG \(data rekaman\)/).first()).toBeVisible()
  await expect(events.getByText(/diputar ulang/).first()).toBeVisible()
  await page.getByTestId('village-row').first().getByRole('button').click()
  const drawer = page.getByTestId('village-drawer')
  await expect(drawer.getByText(/bukan kanal peringatan resmi PVMBG/)).toBeVisible()
})
