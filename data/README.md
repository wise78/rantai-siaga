# Data

| Path | Source | Licence | Notes |
|---|---|---|---|
| `desa/*.geojson` | [cahyadsn/wilayah_boundaries](https://github.com/cahyadsn/wilayah_boundaries) (village polygons) + [cahyadsn/wilayah](https://github.com/cahyadsn/wilayah) (Kemendagri codes/names) | MIT | Coordinates swapped to GeoJSON `[lng, lat]`, rounded to 5 decimals. Merapi area = villages of Sleman, Magelang, Boyolali, Klaten within 20 km of the summit. Upstream does not state the original survey source; boundaries are simplified. |
| `profiles/profiles.json` | MAGMA Indonesia, PVMBG: public Geohazard Location Awareness (`my-location`) and WMS `pmbgi:prakiraan_{Y}_{M}` | Data remains MAGMA/PVMBG's; shown with attribution | Built by `scripts/profile_desa.py`: 5 sample points per village, highest zone kept; `fetched_at` recorded per village. |
| `fixtures/magma/` | MAGMA API responses, recorded live on 11 Dec 2026 with the team credentials (`scripts/record_snapshots.py`) | MAGMA/PVMBG | Used by replay mode, tests and Gladi. Never edited. The committee's API documentation (Postman collection) is not part of this repository. `api_v2_ground-movement.json` is the recording `api_v2_ground-movement__page-1.json` kept under the name the worker requests. |
