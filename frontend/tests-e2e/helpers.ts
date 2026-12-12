import { type APIRequestContext, expect, type Page } from '@playwright/test'

const H = { 'X-Requested-With': 'rantai' }

export async function loginJuri(request: APIRequestContext) {
  const res = await request.post('/api/auth/login', { data: { username: 'juri', password: process.env.E2E_JURI_PASSWORD ?? 'juri-e2e-123' }, headers: H })
  if (!res.ok()) throw new Error(`login failed ${res.status()}`)
}

export async function startDrill(request: APIRequestContext, scenario = 'merapi_siaga') {
  const res = await request.post('/api/gladi/start', { data: { scenario_id: scenario }, headers: H })
  return (await res.json()) as { drill_run_id: number }
}

export async function staffLink(request: APIRequestContext, drill: number, role = 'RELAWAN') {
  const villages = (await (await request.get(`/api/gladi/${drill}/contacts`)).json()) as {
    kode: string
    nama: string
    contacts: { role: string; link: string }[]
  }[]
  const village = villages[0]
  return { village, link: village.contacts.find((c) => c.role === role)!.link }
}

export async function stopDrill(request: APIRequestContext, drill: number) {
  await request.post(`/api/gladi/${drill}/stop`, { headers: H })
}

/**
 * Every button and link a person can press must say so: a pointer cursor, and a visible change under the mouse.
 * Controls that share one look are checked once. The selected tab or row is skipped: it is already highlighted.
 */
export async function expectControlsRespond(page: Page, scope = 'body') {
  const targets = page.locator(`${scope} :is(button, a[href], summary):not(:disabled):not([aria-selected="true"]):not([aria-current="true"])`)
  const looks = await targets.evaluateAll((els) => {
    const seen = new Set<string>()
    const picked: { index: number; name: string }[] = []
    els.forEach((el, index) => {
      if (el.closest('.leaflet-container') || !(el as HTMLElement).offsetParent) return
      const key = `${el.tagName}.${el.className}`
      if (seen.has(key)) return
      seen.add(key)
      picked.push({ index, name: `${el.tagName.toLowerCase()} "${(el.textContent ?? '').trim().slice(0, 30)}"` })
    })
    return picked
  })
  expect(looks.length, 'found no controls to check').toBeGreaterThan(0)

  const problems: string[] = []
  const appearance = (el: Element) => {
    const s = getComputedStyle(el)
    return { cursor: s.cursor, look: [s.backgroundColor, s.color, s.borderTopColor, s.boxShadow, s.textDecorationLine, s.opacity, s.transform].join('|') }
  }
  for (const { index, name } of looks) {
    const el = targets.nth(index)
    await el.scrollIntoViewIfNeeded()
    await page.mouse.move(0, 0)
    await page.waitForTimeout(200)
    const idle = await el.evaluate(appearance)
    await el.hover()
    await page.waitForTimeout(200)
    const over = await el.evaluate(appearance)
    if (over.cursor !== 'pointer') problems.push(`${name}: cursor is ${over.cursor}`)
    if (over.look === idle.look) problems.push(`${name}: looks the same under the mouse`)
  }
  expect(problems, 'controls that do not respond').toEqual([])
}
