import { expect, test } from '@playwright/test'

const JURI = process.env.E2E_JURI_PASSWORD ?? 'juri-e2e-123'

// The API allows 10 logins a minute per client, so the first test logs in through the form and the rest reuse that
// session (cookies). Without this the suite itself trips the limiter once it has more than 10 tests.
let session: Awaited<ReturnType<import('@playwright/test').BrowserContext['cookies']>> | null = null

async function loginUi(page: import('@playwright/test').Page) {
  if (session) {
    await page.context().addCookies(session)
    await page.goto('/bpbd')
  } else {
    await page.goto('/bpbd')
    await page.getByLabel('Nama pengguna').fill('juri')
    await page.getByLabel('Kata sandi').fill(JURI)
    await page.getByRole('button', { name: 'Masuk' }).click()
  }
  await expect(page.getByRole('heading', { name: 'Dashboard BPBD' })).toBeVisible()
  session ??= await page.context().cookies()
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
  await page.getByPlaceholder('Cari desa atau kecamatan').fill(villageName) // the list shows the most urgent villages first
  const row = page.getByTestId('village-row').filter({ hasText: villageName })
  await expect(row.getByText('Diterima')).toBeVisible({ timeout: 5000 })
})

test('reloading the dashboard keeps the running Gladi; ending it clears it', async ({ page }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Dashboard BPBD' })).toBeVisible()
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Akhiri Gladi' })).toBeVisible()
  await page.getByRole('button', { name: 'Akhiri Gladi' }).click()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Dashboard BPBD' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Akhiri Gladi' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ })).toBeVisible()
})

test('starting a Gladi shows it is working, and a failure is reported and recoverable', async ({ page }) => {
  await loginUi(page)
  const start = page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ })
  // 1. slow server: the button must say so and block a second click instead of looking dead
  await page.route('**/api/gladi/start', async (route) => {
    await new Promise((r) => setTimeout(r, 1500))
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Server sedang sibuk' }) })
  })
  await start.click()
  await expect(start).toBeDisabled()
  await expect(start).toHaveText('Memulai…')
  await expect(page.getByRole('status').filter({ hasText: 'Menyiapkan latihan' })).toBeVisible()
  // 2. failure: said out loud, and the button works again
  await expect(page.getByRole('alert').filter({ hasText: 'Server sedang sibuk' })).toBeVisible()
  await expect(start).toBeEnabled()
  await expect(start).toHaveText('Mulai latihan')
  // 3. a retry with the real server works
  await page.unroute('**/api/gladi/start')
  await start.click()
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
})

test('choosing a village outlines it on the map, marks the list row and opens its panel', async ({ page }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  await expect(page.getByTestId('village-row').first()).toBeVisible()
  const selectedOutline = page.locator('path.leaflet-interactive[stroke="#0f5c6e"][stroke-width="4"]')
  await expect(selectedOutline).toHaveCount(0)
  // from the list
  const row = page.getByTestId('village-row').nth(1)
  await row.getByRole('button').click()
  await expect(page.getByTestId('village-drawer')).toBeVisible()
  await expect(row.getByRole('button')).toHaveAttribute('aria-current', 'true')
  await expect(selectedOutline).toHaveCount(1)
  // from the map: a different village becomes the only outlined one
  const first = await selectedOutline.getAttribute('d')
  await page.locator('path.leaflet-interactive[fill="#f2b400"]').nth(5).dispatchEvent('click')
  await expect(selectedOutline).toHaveCount(1)
  await expect.poll(async () => selectedOutline.getAttribute('d')).not.toBe(first)
  await expect(page.getByTestId('village-row').filter({ has: page.locator('[aria-current="true"]') })).toHaveCount(1)
})

test('sms reply that fails is reported next to the thread', async ({ page }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Prakiraan gerakan tanah/ }).click()
  await page.getByRole('tab', { name: 'Simulator SMS' }).click()
  const thread = page.getByTestId('sms-thread').first()
  await page.route('**/api/sim/sms/reply', (route) =>
    route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'Gateway SMS tidak menjawab' }) }))
  await thread.getByLabel('Balasan SMS').fill('1')
  await thread.getByRole('button', { name: 'Kirim balasan' }).click()
  await expect(thread.getByRole('alert')).toHaveText('Gateway SMS tidak menjawab')
  await expect(thread.getByLabel('Balasan SMS')).toHaveValue('1') // the typed reply is kept so it can be resent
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

test('a Gladi started elsewhere can be followed from a fresh tab', async ({ page, request }) => {
  const { loginJuri, startDrill } = await import('./helpers')
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  await loginUi(page)
  await page.getByRole('button', { name: `Pantau Gladi #${drill_run_id}` }).click()
  await expect(page.getByText('SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA')).toBeVisible()
  await expect(page.getByTestId('village-row').first()).toBeVisible()
  await expect(page.getByRole('button', { name: 'Akhiri Gladi' })).toBeVisible()
})

test('status chips filter the village list and name what they count', async ({ page }) => {
  await loginUi(page)
  await page.getByRole('button', { name: /Mulai Gladi: Gunung Merapi/ }).click()
  await expect(page.getByTestId('village-row').first()).toBeVisible()
  const chips = page.getByRole('group', { name: 'Saring desa menurut status' }).getByRole('button')
  const all = await page.getByTestId('village-row').count()
  const chip = chips.nth(1)
  const label = (await chip.innerText()).replace(/\s*\d+\s*$/, '').trim()
  await chip.click()
  await expect(chip).toHaveAttribute('aria-pressed', 'true')
  const rows = page.getByTestId('village-row')
  expect(await rows.count()).toBeLessThanOrEqual(all)
  for (const row of await rows.all()) await expect(row).toContainText(label)
  await chips.first().click() // "Semua" brings every village back
  await expect(rows).toHaveCount(all)
})

test('a village BPBD reached by phone shows as confirmed by phone, and the report says so', async ({ page, request }) => {
  const { loginJuri, startDrill } = await import('./helpers')
  await loginJuri(request)
  const { drill_run_id } = await startDrill(request)
  const overview = await (await request.get(`/api/bpbd/overview?drill_run_id=${drill_run_id}`)).json()
  const target = overview.villages[0]
  const res = await request.post(`/api/bpbd/alerts/${target.alert_id}/call`, { data: { outcome: 'TERSAMBUNG' }, headers: { 'X-Requested-With': 'rantai' } })
  expect(res.ok()).toBeTruthy()
  await loginUi(page)
  await page.getByRole('button', { name: `Pantau Gladi #${drill_run_id}` }).click()
  await page.getByPlaceholder('Cari desa atau kecamatan').fill(target.nama)
  const row = page.getByTestId('village-row').filter({ hasText: target.nama }).first()
  await expect(row).toContainText('Diterima')
  await expect(row).toContainText('dikonfirmasi lewat telepon')
  await page.goto(`/bpbd/laporan/${target.event_id}`)
  await expect(page.getByTestId('confirm-chart')).toBeVisible()
  await expect(page.getByTestId('report-village').filter({ hasText: target.nama })).toContainText('lewat telepon')
})
