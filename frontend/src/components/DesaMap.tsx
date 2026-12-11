import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef, useState } from 'react'
import { STATUS_COLOR, type VillageRow } from '../lib/types'

const WMS_URL = 'https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms'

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

type Props = { villages: VillageRow[]; onSelect: (kode: string) => void }

export function DesaMap({ villages, onSelect }: Props) {
  const el = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const geo = useRef<L.GeoJSON | null>(null)
  const wms = useRef<Record<string, L.TileLayer.WMS>>({})
  const fitted = useRef('')
  const [active, setActive] = useState<string[]>([])
  const byKode = useRef<Record<string, VillageRow>>({})
  byKode.current = Object.fromEntries(villages.map((v) => [v.kode, v]))

  useEffect(() => {
    if (!el.current || map.current) return
    const m = L.map(el.current, { zoomControl: true, attributionControl: true }).setView([-7.5, 109.8], 9)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 17,
      attribution: '© kontributor OpenStreetMap',
    }).addTo(m)
    map.current = m
    fetch('/api/public/desa.geojson')
      .then((r) => r.json())
      .then((data) => {
        if (map.current !== m) return // unmounted (StrictMode double mount)
        geo.current = L.geoJSON(data, {
          style: (f) => style(f?.properties?.kode),
          onEachFeature: (f, layer) => {
            layer.on('click', () => onSelect(f.properties.kode))
            layer.bindTooltip(() => {
              const v = byKode.current[f.properties.kode]
              return `${f.properties.nama} (${f.properties.kecamatan})${v ? ` — ${v.status}` : ''}`
            })
          },
        }).addTo(m)
      })
    return () => {
      m.remove()
      map.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function style(kode?: string): L.PathOptions {
    const v = kode ? byKode.current[kode] : undefined
    if (!v) return { color: '#9aa5a8', weight: 0.5, fillOpacity: 0.03 }
    return { color: '#1c2629', weight: 0.8, fillColor: STATUS_COLOR[v.status], fillOpacity: 0.65 }
  }

  useEffect(() => {
    geo.current?.setStyle((f) => style(f?.properties?.kode))
    const key = villages.map((v) => v.kode).join(',')
    if (geo.current && map.current && villages.length && fitted.current !== key) {
      const layers = geo.current.getLayers().filter((l) => {
        const f = (l as L.Polygon).feature as GeoJSON.Feature | undefined
        return Boolean(f && byKode.current[f.properties?.kode])
      })
      if (layers.length) map.current.fitBounds(L.featureGroup(layers).getBounds(), { padding: [20, 20] })
      fitted.current = key
    }
  })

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
      <div ref={el} className="h-[440px] rounded-xl border border-line lg:h-[560px]" role="region" aria-label="Peta desa berwarna menurut status; daftar desa di panel kanan berisi informasi yang sama" />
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
