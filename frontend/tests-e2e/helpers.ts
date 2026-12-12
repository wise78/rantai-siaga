import type { APIRequestContext } from '@playwright/test'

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
