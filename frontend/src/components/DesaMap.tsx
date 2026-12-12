import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useCallback, useEffect, useRef, useState } from 'react'
import { STATUS_COLOR, type VillageRow } from '../lib/types'

const WMS_URL = 'https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms'
const SELECTED_COLOR = '#0f5c6e'

function forecastLayer() {
  const wib = new Date(Date.now() + 7 * 3600_000)
  return `pmbgi:prakiraan_${wib.getUTCFullYear()}_${wib.getUTCMonth() + 1}`
}

const OVERLAYS = [
  { id: 'krb', label: 'KRB gunung api', layer: 'pmbgi:KRB_GA_2023_KSP' },
  { id: 'prakiraan', label: 'Prakiraan gerakan tanah bulan ini', layer: forecastLayer() },
  { id: 'zkgt', label: 'Zona kerentanan gerakan tanah', layer: 'pmbgi:zkgt_indonesia' },
  { id: 'garek', label: 'Zona rekomendasi gunung api', layer: 'pmbgi:ga_rek' },
]

type Props = {
  villages: VillageRow[]
  selected: string | null
  onSelect: (kode: string) => void
  colors?: Record<string, string> // public map: fill colour per village instead of delivery status
  heightClass?: string
  focusKodes?: string[] // public map: frame these villages (a region button); must be a stable reference
}
type Loaded = 'loading' | 'ok' | 'error'

export function DesaMap({ villages, selected, onSelect, colors, heightClass = 'h-[440px] lg:h-[560px]', focusKodes }: Props) {
  const el = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const geo = useRef<L.GeoJSON | null>(null)
  const wms = useRef<Record<string, L.TileLayer.WMS>>({})
  const fitted = useRef('')
  const [active, setActive] = useState<string[]>([])
  const [loaded, setLoaded] = useState<Loaded>('loading')
  const byKode = useRef<Record<string, VillageRow>>({})
  byKode.current = Object.fromEntries(villages.map((v) => [v.kode, v]))
  const selectedRef = useRef<string | null>(selected)
  selectedRef.current = selected
  const colorsRef = useRef(colors)
  colorsRef.current = colors
  const onSelectRef = useRef(onSelect)
  onSelectRef.current = onSelect

  function style(kode?: string): L.PathOptions {
    const v = kode ? byKode.current[kode] : undefined
    const tint = kode ? colorsRef.current?.[kode] : undefined
    const base: L.PathOptions = v
      ? { color: '#1c2629', weight: 0.8, fillColor: STATUS_COLOR[v.status], fillOpacity: 0.65 }
      : tint
        ? { color: '#1c2629', weight: 0.5, fillColor: tint, fillOpacity: 0.6 }
        : { color: '#9aa5a8', weight: 0.5, fillOpacity: 0.03 }
    // The chosen village gets a thick teal outline and a stronger fill so it is clear which one is open.
    if (kode && kode === selectedRef.current) return { ...base, color: SELECTED_COLOR, weight: 4, fillOpacity: v ? 0.9 : 0.25, fillColor: v ? base.fillColor : SELECTED_COLOR }
    return base
  }

  const loadGeo = useCallback(() => {
    const m = map.current
    if (!m) return
    setLoaded('loading')
    fetch('/api/public/desa.geojson')
      .then((r) => {
        if (!r.ok) throw new Error(String(r.status))
        return r.json()
      })
      .then((data) => {
        if (map.current !== m) return // unmounted (StrictMode double mount)
        geo.current?.remove()
        geo.current = L.geoJSON(data, {
          style: (f) => style(f?.properties?.kode),
          onEachFeature: (f, layer) => {
            const path = layer as L.Path
            layer.on('click', () => onSelectRef.current(f.properties.kode))
            layer.on('mouseover', () => {
              if (f.properties.kode !== selectedRef.current) path.setStyle({ weight: 2.5, color: SELECTED_COLOR })
            })
            layer.on('mouseout', () => geo.current?.resetStyle(path))
            layer.bindTooltip(() => {
              const v = byKode.current[f.properties.kode]
              return `${f.properties.nama} (${f.properties.kecamatan})${v ? ` — ${v.status}` : ''}`
            }, { sticky: true })
          },
        }).addTo(m)
        setLoaded('ok')
      })
      .catch(() => {
        if (map.current === m) setLoaded('error')
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!el.current || map.current) return
    const m = L.map(el.current, { zoomControl: true, attributionControl: true }).setView([-7.5, 109.8], 9)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 17,
      attribution: '© kontributor OpenStreetMap',
    }).addTo(m)
    map.current = m
    loadGeo()
    return () => {
      m.remove()
      map.current = null
    }
  }, [loadGeo])

  useEffect(() => {
    geo.current?.setStyle((f) => style(f?.properties?.kode))
    const key = colors ? 'all' : villages.map((v) => v.kode).join(',')
    if (geo.current && map.current && (villages.length || colors) && fitted.current !== key && !selectedRef.current) {
      const layers = geo.current.getLayers().filter((l) => {
        const f = (l as L.Polygon).feature as GeoJSON.Feature | undefined
        return Boolean(f && (colors || byKode.current[f.properties?.kode]))
      })
      if (layers.length) map.current.fitBounds(L.featureGroup(layers).getBounds(), { padding: [20, 20], animate: false })
      fitted.current = key
    }
  })

  // Selecting a village (from the map or the list) outlines it, brings it to the front and shows it on the map.
  useEffect(() => {
    const m = map.current
    if (!m || !geo.current || !selected) return
    const layer = geo.current.getLayers().find((l) => (l as L.Polygon).feature?.properties?.kode === selected) as
      | L.Polygon
      | undefined
    if (!layer) return
    geo.current.setStyle((f) => style(f?.properties?.kode))
    layer.bringToFront()
    const bounds = layer.getBounds()
    const view = m.getBounds()
    const tooSmall = bounds.getEast() - bounds.getWest() < (view.getEast() - view.getWest()) * 0.08
    if (!view.contains(bounds) || tooSmall) m.flyToBounds(bounds, { maxZoom: 12, padding: [40, 40], duration: 0.6 })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected, loaded])

  useEffect(() => {
    const m = map.current
    if (!m || !geo.current || !focusKodes?.length) return
    const wanted = new Set(focusKodes)
    const layers = geo.current.getLayers().filter((l) => wanted.has((l as L.Polygon).feature?.properties?.kode))
    if (layers.length) m.fitBounds(L.featureGroup(layers).getBounds(), { padding: [20, 20] })
  }, [focusKodes, loaded])

  function toggle(id: string, layer: string) {
    const m = map.current
    if (!m) return
    if (wms.current[id]) {
      m.removeLayer(wms.current[id])
      delete wms.current[id]
      setActive((a) => a.filter((x) => x !== id))
    } else {
      wms.current[id] = L.tileLayer
        .wms(WMS_URL, { layers: layer, format: 'image/png', transparent: true, version: '1.1.1', opacity: 0.6, attribution: 'Peta: MAGMA Indonesia, PVMBG' })
        .addTo(m)
      setActive((a) => [...a, id])
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="relative">
        <div ref={el} className={`${heightClass} rounded-lg border border-line`} role="region" aria-label="Peta desa berwarna menurut status; daftar desa di panel kanan berisi informasi yang sama" />
        {loaded !== 'ok' && (
          <div role={loaded === 'error' ? 'alert' : 'status'} className="absolute inset-x-0 top-3 z-[1000] mx-auto flex w-fit max-w-[90%] items-center gap-3 rounded-lg bg-surface px-4 py-2 text-sm font-semibold shadow">
            {loaded === 'loading' ? 'Memuat batas desa…' : 'Batas desa gagal dimuat.'}
            {loaded === 'error' && (
              <button type="button" onClick={loadGeo} className="rounded-md border border-primary px-2 py-0.5 text-primary">Coba lagi</button>
            )}
          </div>
        )}
      </div>
      <p className="mt-2 text-xs text-muted">Klik desa di peta atau di daftar untuk melihat detailnya. Desa terpilih diberi garis tebal.</p>
      <fieldset className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm">
        <legend className="sr-only">Lapisan peta MAGMA</legend>
        {OVERLAYS.map((o) => (
          <label key={o.id} className="flex items-center gap-2">
            <input type="checkbox" checked={active.includes(o.id)} onChange={() => toggle(o.id, o.layer)} />
            {o.label}
          </label>
        ))}
      </fieldset>
      {active.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-3">
          {OVERLAYS.filter((o) => active.includes(o.id)).map((o) => (
            <img
              key={o.id}
              alt={`Legenda ${o.label}`}
              className="max-h-40 rounded border border-line bg-surface"
              src={`${WMS_URL}?service=WMS&version=1.1.1&request=GetLegendGraphic&layer=${o.layer}&format=image/png`}
            />
          ))}
          <p className="w-full text-xs text-muted">Peta: MAGMA Indonesia, PVMBG. Bukan kanal peringatan resmi PVMBG.</p>
        </div>
      )}
    </div>
  )
}
