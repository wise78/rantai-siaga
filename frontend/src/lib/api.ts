export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type Opts = { petugasToken?: string }

function headers(opts: Opts, json = false): HeadersInit {
  const h: Record<string, string> = { 'X-Requested-With': 'rantai' }
  if (json) h['Content-Type'] = 'application/json'
  if (opts.petugasToken) h['X-Petugas-Token'] = opts.petugasToken
  return h
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Permintaan gagal (${res.status})`
    try {
      const body = await res.json()
      if (typeof body?.detail === 'string') message = body.detail
    } catch {
      /* keep default */
    }
    throw new ApiError(res.status, message)
  }
  return res.json() as Promise<T>
}

export async function apiGet<T>(path: string, opts: Opts = {}): Promise<T> {
  return handle<T>(await fetch(path, { credentials: 'include', headers: headers(opts) }))
}

export async function apiPost<T>(path: string, body: unknown = {}, opts: Opts = {}): Promise<T> {
  return handle<T>(
    await fetch(path, { method: 'POST', credentials: 'include', headers: headers(opts, true), body: JSON.stringify(body) }),
  )
}
