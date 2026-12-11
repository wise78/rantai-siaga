# Data

| Path | Source | Licence | Notes |
|---|---|---|---|
| `desa/*.geojson` | [cahyadsn/wilayah_boundaries](https://github.com/cahyadsn/wilayah_boundaries) (village polygons) + [cahyadsn/wilayah](https://github.com/cahyadsn/wilayah) (Kemendagri codes/names) | MIT | Coordinates swapped to GeoJSON `[lng, lat]`, rounded to 5 decimals. Merapi area = villages of Sleman, Magelang, Boyolali, Klaten within 20 km of the summit. Upstream does not state the original survey source; boundaries are simplified. |
| `profiles/profiles.json` | MAGMA Indonesia, PVMBG: public Geohazard Location Awareness (`my-location`) and WMS `pmbgi:prakiraan_{Y}_{M}` | Data remains MAGMA/PVMBG's; shown with attribution | Built by `scripts/profile_desa.py`: 5 sample points per village, highest zone kept; `fetched_at` recorded per village. |
| `fixtures/magma/` | MAGMA API responses (official Postman examples + recorded snapshots) | MAGMA/PVMBG | Used by replay mode and Gladi. Never edited. |
