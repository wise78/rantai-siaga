export type Volcano = {
  code: string
  name: string
  level: number
  status_text: string
  since: string
  fetched_at: string
  stale: boolean
  consistency_hold: boolean
  rekomendasi: string | null
  attribution: string
}

export type PublicStatus = {
  volcanoes: Volcano[]
  banyumas: { forecast_month: string | null; forecast_counts: Record<string, number> }
  credentials_expired: boolean
  replay: boolean
  disclaimer: string
}
