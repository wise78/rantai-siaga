import { expect, test } from '@playwright/test'
import { expectControlsRespond, loginJuri, staffLink, stopDrill } from './helpers'

// The API allows 10 logins a minute per client: sign in once, then hand the session to the other tests.
let session: Awaited<ReturnType<import('@playwright/test').BrowserContext['cookies']>> | null = null
async function signIn(page: import('@playwright/test').Page) {
  if (session) return page.context().addCookies(session)
  await loginJuri(page.request)
  session = await page.context().cookies()
}

// The dashboard only follows a Gladi that its own tab started, so start it the way a person does.
async function startFromDashboard(page: import('@playwright/test').Page, button: RegExp) {
  await page.getByRole('button', { name: button }).click()
  await expect(page.getByRole('tab', { name: /Petugas desa/ })).toBeVisible()
  return Number(await page.evaluate(() => sessionStorage.getItem('rantai.drillId')))
}

test('buttons and links respond to the mouse on every screen', async ({ page }) => {
  await page.goto('/')
  await expectControlsRespond(page)

  await page.goto('/bpbd')
  await expectControlsRespond(page) // the sign-in form

  await signIn(page)
  await page.goto('/bpbd')
  await expect(page.getByRole('heading', { name: 'Dashboard BPBD' })).toBeVisible()
  await expectControlsRespond(page)

  const drill_run_id = await startFromDashboard(page, /Mulai Gladi: Gunung Merapi/)
  try {
    for (const tab of ['Status desa', 'Petugas desa', 'Simulator SMS']) {
      await page.getByRole('tab', { name: new RegExp(tab) }).click()
      await expect(page.getByRole('tabpanel')).toBeVisible()
      await expectControlsRespond(page)
    }
    const events = (await (await page.request.get(`/api/bpbd/overview?drill_run_id=${drill_run_id}`)).json()).events as { id: number }[]
    await page.goto(`/bpbd/laporan/${events[0].id}`)
    await expect(page.getByRole('button', { name: /Cetak|PDF|print/i }).first()).toBeVisible()
    await expectControlsRespond(page)

    const { link } = await staffLink(page.request, drill_run_id)
    await page.goto(link)
    await expect(page.getByRole('button', { name: /Diterima/ }).first()).toBeVisible()
    await expectControlsRespond(page)

    await page.goto((await staffLink(page.request, drill_run_id, 'TAKMIR')).link) // the announcement script is a takmir's page
    await page.getByRole('link', { name: /naskah pengumuman/ }).first().click() // other specs leave their Gladi running
    await expectControlsRespond(page)
  } finally {
    await stopDrill(page.request, drill_run_id)
  }
})

test('a long list on the right scrolls inside its own pane instead of stretching the page', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await signIn(page)
  await page.goto('/bpbd')
  const drill_run_id = await startFromDashboard(page, /Mulai Gladi: Gunung Merapi/)
  try {
    await page.getByRole('tab', { name: /Petugas desa/ }).click()
    await expect(page.getByTestId('gladi-village').first()).toBeVisible()

    const m = await page.evaluate(() => {
      const side = document.querySelector('main > section:nth-of-type(2)') as HTMLElement
      const left = document.querySelector('main > section:nth-of-type(1)') as HTMLElement
      return {
        pageHeight: document.documentElement.scrollHeight,
        leftBottom: left.getBoundingClientRect().bottom + window.scrollY,
        sideHeight: side.getBoundingClientRect().height,
        sideScrolls: side.scrollHeight > side.clientHeight,
        viewport: window.innerHeight,
      }
    })
    expect(m.sideHeight, 'the pane fits the screen').toBeLessThanOrEqual(m.viewport)
    expect(m.sideScrolls, 'the long list scrolls inside the pane').toBe(true)
    expect(m.pageHeight, 'the page is only as tall as the map side, no empty hole beside it').toBeLessThanOrEqual(Math.max(m.leftBottom + 100, m.viewport))

    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
    const box = (await page.locator('main > section:nth-of-type(2)').boundingBox())!
    expect(box.y, 'the pane stays in view while the page scrolls').toBeGreaterThanOrEqual(0)
    expect(box.y + box.height).toBeLessThanOrEqual(m.viewport)
  } finally {
    await stopDrill(page.request, drill_run_id)
  }
})

test('the Gladi-only tabs say so, and do not exist outside a Gladi', async ({ page }) => {
  await signIn(page)
  await page.goto('/bpbd')
  await expect(page.getByRole('heading', { name: 'Dashboard BPBD' })).toBeVisible()
  await expect(page.getByRole('tab')).toHaveCount(1) // real events: only the village status
  await expect(page.getByRole('tab', { name: /Simulator SMS/ })).toHaveCount(0)

  const drill_run_id = await startFromDashboard(page, /Mulai Gladi: Hujan lebat/)
  try {
    for (const name of ['Petugas desa', 'Simulator SMS']) {
      await expect(page.getByRole('tab', { name: new RegExp(name) })).toContainText('Gladi')
    }
    await expect(page.getByRole('tab', { name: /Status desa/ })).not.toContainText('Gladi')
  } finally {
    await stopDrill(page.request, drill_run_id)
  }
})

test('the village list and the pane around it never both scroll', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await signIn(page)
  // The live site shows several events at once; make the local overview do the same.
  await page.route('**/api/bpbd/overview*', async (route) => {
    const body = await (await route.fetch()).json()
    const first = body.events[0]
    if (first) body.events = Array.from({ length: 5 }, (_, i) => ({ ...first, id: first.id + i }))
    await route.fulfill({ json: body })
  })
  await page.goto('/bpbd')
  await expect(page.getByTestId('event-list').getByRole('listitem')).toHaveCount(5)
  await expect(page.getByTestId('village-row').first()).toBeVisible()

  const m = await page.evaluate(() => {
    const pane = document.querySelector('main > section:nth-of-type(2)') as HTMLElement
    const list = document.querySelector('[data-testid=village-row]')!.closest('ul') as HTMLElement
    return { pane: pane.scrollHeight > pane.clientHeight + 1, list: list.scrollHeight > list.clientHeight + 1 }
  })
  expect(m.pane || m.list, 'the long list can be reached by scrolling').toBe(true)
  expect(m.pane && m.list, 'one scrollbar inside another').toBe(false)
  await page.unrouteAll({ behavior: 'ignoreErrors' }) // a refresh still in flight must not fail the test after it ended
})
