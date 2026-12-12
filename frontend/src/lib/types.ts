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
  rekomendasi_stale: boolean
  var_published_at: string | null
  attribution: string
}

export type TerbaruBase = { id: string; published_at: string; fetched_at: string; stale: boolean; attribution: string; url: string | null }
export type Terbaru = {
  gempa: (TerbaruBase & { judul: string; magnitude: number; kedalaman: string | null; lokasi: string | null; berpotensi_tsunami: boolean; rekomendasi: string }) | null
  gerakan_tanah: (TerbaruBase & { judul: string; kabupaten: string; kecamatan: string; provinsi: string | null; rekomendasi: string })[]
  ven: (TerbaruBase & { gunung: string; status_text: string; deskripsi: string; rekomendasi: string })[]
}

export type PublicStatus = {
  volcanoes: Volcano[]
  banyumas: { forecast_month: string | null; forecast_counts: Record<string, number> }
  credentials_expired: boolean
  replay: boolean
  terbaru?: Terbaru
  glossary: { sumber: string; sumber_url: string; level: { level: number; nama: string; arti: string }[] }
  disclaimer: string
}

export type VillageRow = {
  kode: string
  nama: string
  kecamatan: string
  zone: string
  status: 'HIJAU' | 'KUNING' | 'MERAH' | 'UNGU' | 'ABU' | 'TANPA_KONTAK'
  alert_id: number
  event_id: number
  escalation_level: number
  tidak_terjangkau: boolean
  demo_hold: boolean
  no_contact: boolean
  phone_confirmed: boolean
  call_count: number
  last_call: { outcome: CallOutcome; at: string } | null
}

export type CallOutcome = 'TERSAMBUNG' | 'TIDAK_DIANGKAT' | 'NOMOR_SALAH'
export const CALL_LABEL: Record<CallOutcome, string> = {
  TERSAMBUNG: 'Tersambung',
  TIDAK_DIANGKAT: 'Tidak diangkat',
  NOMOR_SALAH: 'Nomor salah',
}

export type EventView = {
  id: number
  kind: string
  title: string | null
  status_text: string | null
  level: number | null
  rekomendasi_asli: string | null
  published_at: string | null
  fetched_at: string
  is_drill: boolean
  stale: boolean
  attribution: string
}

export type GladiRun = { id: number; scenario_id: string; judul: string; started_at: string; ended_at: string | null }

export type Overview = {
  drill_run_id: number
  clock_factor: number
  kpi: {
    villages_targeted: number
    reached_villages: number
    reached_pct: number
    median_ack_s: number | null
    p90_ack_s: number | null
    acked_villages: number
    escalations: number
    escalated_villages: number
    phone_confirmed: number
    help_requests: number
  }
  villages: VillageRow[]
  phone_queue: (VillageRow & { contacts: { role: string; nama: string; phone: string }[] })[]
  help_queue: (VillageRow & { role: string; at: string })[]
  events: EventView[]
}

export const STATUS_LABEL: Record<VillageRow['status'], string> = {
  HIJAU: 'Diterima',
  KUNING: 'Menunggu jawaban',
  MERAH: 'Belum menjawab',
  UNGU: 'Butuh bantuan',
  ABU: 'Ditahan (mode demo)',
  TANPA_KONTAK: 'Belum ada kontak petugas',
}

export const STATUS_COLOR: Record<VillageRow['status'], string> = {
  HIJAU: '#2e7d32',
  KUNING: '#f2b400',
  MERAH: '#c62828',
  UNGU: '#6a1b9a',
  ABU: '#9aa5a8',
  TANPA_KONTAK: '#c9d1d3',
}
