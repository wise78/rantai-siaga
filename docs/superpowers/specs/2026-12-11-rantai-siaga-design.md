# Rantai Siaga: Design Document

- **Date:** 11 Dec 2026 · **Team:** Magma Mia! (Unsoed) · **Status:** waiting for team lead approval
- **Event:** MAGMA API Hackathon 2026 (PVMBG). Deadline **13 Dec 2026 23:59 WIB**. Credentials valid until 14 Dec 07:00 WIB.
- **Context sources:** `../../../../` (Hackathon folder):
  - `Peraturan_MAGMA_API_Hack_2026.pdf`
  - `IDE_MAGMA_HACK_2026.md`
  - `SIAGA_DESA_BRIEF.md`
  - `MAGMA_API_RINGKASAN.md`
  - `magma_api_postman_collection.json`
  - the technical meeting transcript

---

## 1. Intent and the why

PVMBG's warnings are **sent**, but nobody knows whether they **reach the village and get acted on**:
- **Lewotobi 2024.** A village head deleted the PVMBG post "because his phone memory was full", and 10 people died.
- **Semeru 2021.** The warning stopped at a WhatsApp group, and 51 people died.

UU 24/2007 Pasal 46 says early warning only ends with action by the community.

**Rantai Siaga** turns official MAGMA data into **an action card for each role in each village**. It sends the cards by app, notification and SMS, **collects confirmations (1/2/3/9)**, **escalates** when a village doesn't answer, and shows BPBD **which villages have received and acted, and how many minutes it took**. Last-mile delay has never been measured; this is the first time it would be.

What makes it different from MAGMA, SNPDK and inaRISK, which are all one-way:

| Feature | MAGMA / SNPDK / inaRISK | Rantai Siaga |
|---|---|---|
| Delivery confirmation | No | Yes |
| Tasks per role per village | No | Yes |
| Escalation when there's no reply | No | Yes |
| Measured last-mile delay | No | Yes |

Pitch: *"For the first time PVMBG and BPBD can know which village a warning reached, how many minutes it took, and whether it has been acted on."*

What the judges want (from the head of PVMBG at the technical meeting):
- Real benefit, not sophisticated technology.
- Easy for ordinary people to understand.
- Effective, location-based notifications.
- Can be developed further.

## 2. Goals, non-goals, anti-goals

**Goals**
1. A working end-to-end loop: MAGMA → village → role cards → delivery → confirmation → escalation → BPBD dashboard.
2. Every hazard display obeys rules 8.x (attribution, time, disclaimer, staleness, original recommendation shown).
3. Live on HTTPS (VPS), installable by judges on their own laptop (`uv` + `npm`, single-file DB), with a **Gladi** (drill) mode so judges can try the full loop at any time.
4. Strong security (7% of the score). Clean dependency and secret scans.
5. A 2–3 minute demo video and complete documentation as the rules require.

**Non-goals (this round)**
- An official warning channel, or replacing MAGMA, SNPDK or inaRISK.
- A native Android/iOS app (we use a PWA).
- A real resident registry. All personal data is **synthetic, labelled SIMULASI**.
- Coverage beyond the Merapi area and Banyumas, except where a real Gladi event sits in a neighbouring kabupaten (§10).
- WhatsApp or Telegram bots (proprietary, rule 10.5).

**Anti-goals: failure even if the code runs**
- Showing a status or level that differs from official MAGMA, or predicting a status (rules 8.3 and 8.6: disqualification).
- Showing old data as current (8.4).
- Hiding or paraphrasing PVMBG's recommendation without the original text (committee rule).
- An alert screen that looks playful or untrustworthy (no mascot on alert screens).
- Secrets ending up in the repo, frontend or logs (a second leak is a violation).
- Any language or logo that makes it look like an official PVMBG/ESDM service (8.5).
- An AI/LLM in the warning path.

## 3. Constraints

| Constraint | Consequence |
|---|---|
| One person (the team lead) builds it with Claude; teammates only test it | Scope is P0/P1/P2 (§13); no part depends on teammates |
| Zero budget | Free hosting (Azure for Students $100, no card), SMS only costs phone credit |
| Every runtime component open source with a clear licence (10.1–10.7) | Licence list in §12; proprietary hosting is disclosed |
| Credentials: login 1/hour; `/api/v2` 60/min and 5,000/day per app_id; polling ≥ 3 s; cache required | Single MAGMA client with guards (§6.1) |
| Calls to MAGMA only from the backend; Secret Key and token only on the server | The frontend never calls MAGMA directly |
| No undocumented endpoints | Only endpoints in the Postman collection |
| Docker not installed | Plain processes + systemd on the VPS; native on Windows for development |
| Python 3.12 (`uv python install 3.12`); Ubuntu 24.04 ships 3.12 | Same version for development and production |
| Deadline 13 Dec 23:59; WMS layer names haven't arrived yet | WMS layers / monthly forecast are P2 and optional |

## 4. Approaches considered

| | A. Lightweight monolith (**chosen**) | B. Full GIS | C. PocketBase + worker |
|---|---|---|---|
| Shape | FastAPI (`api` + `worker` processes), SQLite WAL, React PWA, self-hosted ntfy, Caddy, 1 VPS | FastAPI + PostgreSQL/PostGIS | PocketBase (Go, MIT) + Python worker |
| Reliability | Fewest components; ACID crash-safe DB; worker separate from API; persisted schedule and guards | One more server process that can fail; no functional gain at ~1,500 villages | Security rules and behaviour live outside our code |
| Efficiency | Spatial work done once in a prep script; runtime point-in-polygon in memory | Spatial SQL (overkill) | Fast CRUD; custom logic is awkward |
| Judges install it | `uv sync` + `npm ci`, 1 DB file | Must install PostGIS | 2 runtimes |
| Explaining the code at the final | All code is ours | All code is ours | Lots of hidden framework behaviour |

**Decision (team lead, 11 Dec):** A. The bar was "most functional, efficient and reliable", not "easiest". A wins because it has the fewest failure points and every safety behaviour is in our own code.

Weakness of A: one VPS is a single point of failure. Mitigations:
- systemd `Restart=always`
- `/healthz`
- daily DB backup
- a fallback demo through a laptop + tunnel (§11)

## 5. Architecture

```
                 ┌──────────────── VPS Azure B1s · Ubuntu 24.04 ─────────────────┐
 MAGMA API  ◄────┤ worker (Python)                                                │
 (vsi.esdm.go.id)│  ├─ MagmaClient: auth guard, rate limiter, 429/backoff, cache  │
 CAP feed public │  ├─ pollers → snapshots → hazard events (idempotent)           │
 my-location ◄───┤  ├─ targeting → alerts per village → deliveries per contact    │
                 │  ├─ dispatcher: PWA (SSE via DB), ntfy, SMS outbox             │
                 │  └─ escalation ticker (every 5 s)                              │
                 │            │  SQLite (WAL) rantai.db                           │
                 │ api (FastAPI, uvicorn 1 worker) ─ REST + SSE ─┐                │
                 │ ntfy (self-hosted)                            │                │
                 │ Caddy :443  /api → api · /ntfy → ntfy · / → frontend dist      │
                 └───────────────────────────────────────────────┬───────────────┘
        BPBD browser (dashboard)   ◄──── HTTPS ──────────────────┤
        Village staff (PWA /d/<token>, ntfy app) ◄──────────────┤
        SMS gateway (Android+Termux, P2) ── pulls outbox / pushes inbox over HTTPS
```

- **Two Python processes** share `rantai.db` (WAL).
  - `api` is stateless: it serves HTTP and SSE.
  - `worker` owns everything time-driven: polling, escalation, dispatch.
  - The `api` process may write confirmations; `worker` writes everything else.
  - SSE: `api` reads a monotonic `events_seq` table every 1 s and pushes changes to clients. This is simple and avoids IPC.
- **Frontend:** a static React/Vite PWA build served by Caddy.
- **Development on Windows:** the same two processes plus `vite dev`, with `MAGMA_MODE=replay` (§6.1).

### Repo structure
```
rantai-siaga/
  backend/        app/ (api, worker, magma, domain, cards, channels), tests/
  frontend/       src/ (routes: public, bpbd, petugas), public/ (icons), tests-e2e/
  data/           desa/*.geojson (prepared), profiles/*.json (my-location results + fetched_at),
                  cards/*.yaml (action templates), drills/*.yaml (Gladi scenarios),
                  fixtures/magma/ (real snapshots for replay)
  scripts/        prepare_desa.py, profile_desa.py, record_snapshots.py, seed_demo.py, sms_gateway_termux.py
  deploy/         Caddyfile, systemd/*.service, ntfy/server.yml, setup_vps.sh
  docs/           superpowers/specs, COMPONENTS.md (licences), AI_DISCLOSURE.md, SECURITY.md, DEMO.md
  .env.example    README.md
```

## 6. Data flow

### 6.1 MAGMA client (worker)

**Token**
- If `MAGMA_TOKEN` is set in `.env`, use it.
- Otherwise log in with `MAGMA_APP_ID` + `MAGMA_SECRET_KEY` and store the token in the `auth_state` table. On the VPS the DB file has mode 600 and is outside the web root.
- **Login guard:** `last_login_attempt_at` is persisted, and the client refuses to log in if it was less than 61 minutes ago. This survives restarts.
- On 401/403, mark the token invalid and stop polling `/api/v2` until the guard allows a login. The admin panel shows the cause.
- **Recommended flow:** the team lead runs `scripts/record_snapshots.py` once on the laptop (it logs in once), then copies the token into the VPS `.env` as `MAGMA_TOKEN`. That way the laptop and VPS never fight over the once-per-hour login.

**Rate limiting**
- Local token bucket: 50 requests/minute (safety margin) and a daily counter capped at 4,000, reset at 07:00 WIB.
- On 429, wait `Retry-After` with no retry loop. 5xx and timeouts use exponential backoff (max 10 minutes).
- Minimum interval per endpoint is ≥ 60 s, well above the 3 s floor.

**Modes**
- `MAGMA_MODE=live` (VPS).
- `MAGMA_MODE=replay` (laptop and automated tests): serves real snapshots from `data/fixtures/magma/`.
  - The fixtures come from `record_snapshots.py` plus the examples in the Postman collection.
  - Committee basis: the technical meeting allowed local snapshots.

**Pollers (live)**

| Job | Endpoint | Interval | Note |
|---|---|---|---|
| `cap_feed` | `GET /api/public/cap/feed` (no token) | 60 s | New VEN/VONA for a watched volcano (MER, SLA) → fetch details (`/api/v2/volcano/ven/:id`) |
| `volcano_status` | `GET /api/v2/volcano/list/status-date` | 5 min | **Canonical status source** + effective date |
| `var_<code>` | `GET /api/v2/volcano/var/MER` and `/var/SLA` | 15 min each | Recommendation text + visual/seismic for the info page. Watched volcanoes are a config list (`WATCHED_VOLCANOES=MER,SLA`), so the pipeline is generic |
| `bmkg_nowcast` (P1) | BMKG CAP nowcast feed (public, `bmkg.go.id/alerts/nowcast/id`; terms: attribution, 60 requests/min/IP) | 5 min | Not MAGMA quota. Only warnings whose area covers a Banyumas kecamatan are processed (§6.3) |
| `earthquake` | `GET /api/v2/earthquake-tsunami/latest` | 10 min | |
| `ground_movement` | `GET /api/v2/ground-movement/latest` | 10 min | Backfill on start: `/filter?city_id=<Banyumas>` (area id looked up once via `/api/v2/area`) |
| `rektek` | `GET /api/v2/geohazard-dashboard/rektek` | 30 min | Information panel |
| `volcano_list` | `GET /api/v2/volcano/list` | 24 h | Reference coordinates and codes |

Budget: about 816 `/api/v2` requests per day (16% of 5,000), with a peak of 7 per minute. The CAP feed and BMKG don't use MAGMA quota.

**When the credentials expire** (14 Dec 07:00 WIB; finalists are extended under rule 2.10). *My call, derived from rule 8.4:*
- The `/api/v2` pollers stop cleanly, with no repeated login attempts.
- The last known status stays visible **with a KEDALUWARSA badge and the last fetch time**, plus a banner: "Kredensial hackathon berakhir; status tidak lagi diperbarui. Rujuk magma.esdm.go.id."
- Public data (CAP feed, `my-location`) stays live.
- Gladi is unaffected because it runs on real snapshots, so judges can still try the whole loop.

**Storage**
- Every response is stored in `magma_snapshot`: endpoint, params, `payload` (JSON/XML), `sha256`, `fetched_at`, `source_published_at` (where available).
- Change detection is by hash, so events are created idempotently.

**Status consistency**
- The level and string shown come **only** from `status-date`, verbatim, e.g. `"Level III (Siaga)"` with the effective date.
- If the VAR's `gunung_api.status` differs from `status-date`, show a "Data sedang diperbarui, rujuk magma.esdm.go.id" banner next to the status (with both times), and **don't** create a level-change event until the two agree or 30 minutes have passed since the change in `status-date`.

### 6.2 Village data and hazard profiles (one-off prep, results committed)

1. **`prepare_desa.py`**
   - Reads cahyadsn/wilayah_boundaries (MIT) for Sleman 34.04, Magelang 33.08, Boyolali 33.09, Klaten 33.10 and Banyumas 33.02.
   - Converts each to GeoJSON: kode Kemendagri, nama, kecamatan, kabupaten, centroid, polygon.
   - Merapi: keep only villages whose polygon is within **20 km** of the summit (coordinates from `volcano/list`; this number is our call). Banyumas: all 331 villages.
   - Kecamatan names come from cahyadsn/wilayah (MIT).
2. **`profile_desa.py`** calls `my-location` (public, 60 requests/s per IP; we go at **≤ 3 requests/s**).
   - **5 sample points per village:** a representative point, the vertex nearest the summit of the closest watched volcano (Merapi or Slamet) moved 50 m inwards, and 3 deterministic interior points.
   - Stored per village:
     - `krb` = map `{volcano name from namobj: highest indga across samples}`. For example, a Banyumas village can get `{SLAMET: 2}`; a Merapi village `{MERAPI: 3}`.
     - `krb_by_sample`
     - `gm_max` (highest ground-movement vulnerability: Sangat Rendah < Rendah < Menengah < Tinggi)
     - `eq_class`
     - `fetched_at`
   - The UI says: "Zona tertinggi dari 5 titik sampel layanan Geohazard Location Awareness MAGMA, diambil <tanggal>".
   - Measured evidence: the Kepuharjo centroid is KRB III, and a point ±2 km south of it is KRB II.
   - Results are saved to `data/profiles/*.json` so judges can run offline. They can be refreshed by rerunning the script.
   - **Monthly landslide forecast (WMS, added 11 Dec after the committee sent the layer list):**
     - Source: `GetFeatureInfo` on the public WMS `https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms`, layer **`pmbgi:prakiraan_{YYYY}_{M}`** (month without leading zero; e.g. `pmbgi:prakiraan_2026_12`).
     - Request: version 1.1.1, EPSG:3857, bbox = the zoom-14 tile containing the point, `info_format=application/json`.
     - The property **`zona_perki`** (e.g. `"Tinggi"`) is the official forecast class. Verified live on 11 Dec: a Banyumas point gave `zona_perki: "Tinggi"`.
     - Per village we store `gm_forecast = {month: "2026-12", zona_perki_max, fetched_at}` from **3 sample points** (representative point + 2 interior points).
     - Refreshed once per month by the worker job `gm_forecast` (≈1,000 GetFeatureInfo calls/month at ≤ 3/s). This is not tile pulling, and is within the committee's "cache, don't pull in bulk" guidance.
   - **Committee WMS guidance (WhatsApp, 11 Dec):**
     - The WMS is public, with no token, and may be called directly from Leaflet.
     - GetMap, GetFeatureInfo and GetLegendGraphic are enabled; GetCapabilities returns 403.
     - Layer names must include the workspace.
     - Don't pull tiles in bulk. Cache.
     - Stored data must carry "MAGMA Indonesia, PVMBG" plus the update time and must not be shown as current once stale.
   - **Layers in workspace `pmbgi`:** `KRB_GA_2023_KSP`, `ga_rek` (volcano recommendation zones), `zkgt_indonesia`, `krb_gempa_bumi_indonesia`, `krb_tsunami_indonesia`, `peta_potensi_tsunami_indonesia`, `prakiraan_{year}_{month}`. `ga_rek` returned no feature at two test points near Merapi, so it is a **display layer only**, never used for targeting.
3. **Sister villages (Desa Bersaudara)** go in `data/desa/bersaudara.yaml`.
   - Source: public Pemkab Magelang/Klaten/Boyolali documents, with a URL per pair.
   - Only pairs with a source are included. If there aren't enough, the feature stays P1 with a few pairs that have sources.

### 6.3 Events → village targeting (our rules, labelled "Aturan penargetan Rantai Siaga")

| Event (source) | Targeted villages | Zone label per village |
|---|---|---|
| Level change of a watched volcano V (MER/SLA; status-date, verified §6.1) | Every village with `krb[V] ≥ 1` (KRB III/II/I) | `KRB3` / `KRB2` / `KRB1` |
| VEN for volcano V (CAP feed → ven/:id) | Villages with `krb[V] ≥ 2` | `KRB3` / `KRB2` |
| **Monthly landslide forecast (P0, MAGMA WMS):** a new month's `prakiraan` fetched, or Gladi/activation | Banyumas villages with `zona_perki_max` ∈ {Tinggi, Menengah} | `GT_PRAKIRAAN`: monthly preparedness card. Shows the official class verbatim ("Prakiraan gerakan tanah Desember 2026: Tinggi") + MAGMA attribution + month. Actions follow PVMBG's standard advice (watch slopes, patrol when rain lasts > 2 hours, prepare evacuation routes) |
| **BMKG nowcast (P1):** heavy-rain / extreme-weather warning whose area covers a Banyumas kecamatan | Villages in that kecamatan whose **current monthly forecast** is Tinggi/Menengah (fallback: static `gm_max` if the forecast is missing) | `GT_HUJAN`: card "Ronda lereng, siapkan evakuasi". Shows the original BMKG warning text + "Sumber: BMKG" attribution and the MAGMA vulnerability zone (with its MAGMA attribution) side by side. This is **not** a PVMBG landslide forecast; the UI says so |
| Sister village of a targeted `KRB3` village | Its host village | `PENERIMA` |
| Ground-movement response with a point inside a demo-area village polygon | The village containing the point + villages sharing a border | `GT_LOKASI` / `GT_SEKITAR` |
| PVMBG earthquake analysis, epicentre ≤ 100 km from the demo area and M ≥ 5.0 | Demo-area villages with `eq_class` ≥ Menengah | `GEMPA` (P1) |
| Activation / "Status saat ini" | When a village joins the network or when Gladi starts: a standing card for the current official level | As above |

- **Ground-movement responses are follow-up, not early warning.** MAGMA responses are investigation reports published days to months after the event, so `GT_LOKASI`/`GT_SEKITAR` cards are framed as "Tindak lanjut rekomendasi PVMBG" (relocation, slope monitoring, etc.). They are not "terkini" if the event is more than 24 hours old. **Early warning for Banyumas** comes from the **official MAGMA monthly forecast** (`GT_PRAKIRAAN`, P0). The BMKG heavy-rain trigger (`GT_HUJAN`, P1) sharpens it into "act now" for villages with a Tinggi/Menengah forecast.
- **Slamet scope:** only demo-area villages (all of Banyumas) inside Slamet's KRB, taken from the `krb` profile. Other kabupaten around Slamet are out of scope.
- These rules decide **who gets a card**. They never change or predict a status.
- The cards show *why the village was chosen* (e.g. "Desa Anda memiliki wilayah di KRB III").

### 6.4 Action cards per role

- **Roles:** `KADES`, `RELAWAN` (KSB/Destana/Linmas), `NAKES`, `TAKMIR` (the mosque loudspeaker), `CADANGAN` (sekdes; escalation only), `CAMAT` (escalation only). BPBD users are dashboard accounts.
- **Template keys are condensed** so card content doesn't become the critical path. *My call.*
  - Volcano: level II/III/IV × zone {`KRB3`, `KRB2_1` (KRB II and I merged), `PENERIMA`} × 4 roles = 36 cards. Level I sends no card (info only).
  - VEN reuses the card for the current level, with an "Erupsi terjadi <time>" header.
  - Ground movement: 2 zones × 4 roles = 8 cards, plus `GT_PRAKIRAAN` (MAGMA forecast, P0) × 4 roles = 4, plus `GT_HUJAN` (BMKG, P1) × 4 roles = 4. **Total ±52 cards.**
  - Templates are generic per volcano (the volcano name comes from the data), so they also work for any other volcano that gets enabled.
  - Sources: Renkon Erupsi Merapi Sleman 2020, Renkon Merapi Prov. DIY 2019, Renkon Merapi Jateng 2020–2023, Kepmendesa 71/2021, and PVMBG's standard ground-movement recommendations.
- **Ground-movement event with `rekomendasi: null`:** the card says "PVMBG belum menerbitkan rekomendasi untuk kejadian ini" and links to the report. We never write a recommendation in PVMBG's name. *My call.*
- **Templates:** `data/cards/*.yaml`.
  - Key: `(hazard, trigger_level/kind, zone, role)`.
  - Fields: `judul`, `aksi[]` (3–5 points, ≤ 90 characters each), `sms_ringkas` (≤ 70 characters), `sumber_panduan` (document + page: e.g. Renkon Erupsi Merapi Sleman 2020, Kepmendesa 71/2021).
  - The content is plain Bahasa Indonesia. Example for Siaga KRB III / RELAWAN: "Data dan siapkan evakuasi kelompok rentan (lansia, ibu hamil, difabel) ke titik kumpul".
- **Card layout (top to bottom):**
  1. Status block: official MAGMA string + effective/published date.
  2. "Rekomendasi PVMBG (teks asli)": verbatim, collapsible, never paraphrased.
  3. "Panduan tindakan lokal untuk peran Anda": the template, with the label "disusun dari dokumen Renkon/SOP, bukan rekomendasi PVMBG".
  4. Why this village was targeted.
  5. Buttons: **Diterima (1) · Sedang dikerjakan (2) · Selesai (3) · Butuh bantuan (9)**.
  6. Attribution footer (§8).
- **Level explanations:** the official definitions of levels I–IV (Permen ESDM 15/2011, from MAGMA's education material), shown as a glossary and quoted as is. This covers "easy for ordinary people to understand".

### 6.5 Delivery

| Channel | Priority | Mechanism |
|---|---|---|
| PWA (in-app) | P0 | `/d/<token>`: inbox of cards, live SSE, offline service worker (last cards cached with their `fetched_at`), buttons 1/2/3/9 |
| SMS simulator | P0 | BPBD/demo page showing exactly what is sent (text, segment count) and a reply box. Replies go through **the same parser** as real SMS |
| ntfy | P1 | One unguessable topic per contact (≥ 128-bit random). Notification with **HTTP action button "Diterima"** → `POST /api/ack/<one-time token>`, plus a "Buka kartu" link. Self-hosted on the VPS (`auth-default-access: deny-all`, our backend's write user, anonymous read only on `rs_*` topics) |
| Real SMS | P2 | Android + Termux + Termux:API running `scripts/sms_gateway_termux.py`: `GET /api/sms-gateway/outbox` and `POST /api/sms-gateway/inbox` (Bearer `SMS_GATEWAY_TOKEN` from `.env`) |

- **SMS format** (≤ 3 segments, attribution included):
  `[RANTAI SIAGA] G.Merapi Level III (Siaga) sjk 05/11/20. Desa Kepuharjo-RELAWAN: Data & siapkan evakuasi kel. rentan. Balas 1=terima 2=proses 3=selesai 9=bantuan (ref K7Q). Sumber: MAGMA Indonesia, PVMBG 11/12 14:05. Bukan kanal resmi.`
  Gladi messages start with `[LATIHAN]`.
- **Reply parser:** `^\s*([1239])(?:\s+([A-Z0-9]{3}))?\s*$`, case-insensitive.
  - Without a ref, the reply applies to that contact's most recent open delivery.
  - Invalid replies get a usage SMS back (rate-limited).

### 6.6 Confirmation and escalation

- **Delivery status:** `ANTRE → TERKIRIM → DITERIMA(1) → DIKERJAKAN(2) → SELESAI(3)`. `BUTUH_BANTUAN(9)` is a flag that can be set at any time and opens an item in the BPBD queue. Transitions are idempotent and append to `delivery_log`.
- **Village status:**
  - 🟢 at least one *core role* (KADES or RELAWAN) is DITERIMA or later
  - 🟡 sent, no reply yet, before T1
  - 🔴 past T2 with no reply
  - 🟣 someone asked for help
  - ⚪ not targeted
- **Escalation** (worker ticker every 5 s, `next_escalation_at` stored in the DB):
  - **T1 = 15 minutes** with no core-role confirmation → resend on every channel + send to `CADANGAN`.
  - **T2 = 30 minutes** → send to `CAMAT` + the dashboard shows "TELEPON SEKARANG" with `tel:` links.
  - **T3 = 60 minutes** → "TIDAK TERJANGKAU" (stays open, goes into the report).
  - In Gladi the timers run on the drill clock (§10).
- **Metrics per event:**
  - % of villages reached
  - **median and p90 time-to-acknowledge**
  - time until 90% of villages have confirmed
  - number of escalations
  - help requests

### 6.6b Real events vs synthetic contacts (*my call*)

Every contact on the demo instance is synthetic.
- **Real** MAGMA events are still processed all the way to per-village cards, visible on the dashboard and in the PWA.
- But deliveries to synthetic contacts get the state **"Siap kirim — mode demo (penerima sintetis)"**: no SMS or ntfy goes out, no escalation, and nothing counts towards the metrics.
- A BPBD **"Jalankan sebagai Gladi"** button copies that event into a LATIHAN-labelled drill.
- For real BPBD use with real contacts, this mode is switched off in `.env` (`DELIVERY_MODE=live`).

### 6.6c Judge access on the live instance (*my call*)

- **`juri` account.** Its credentials go in the submission document, not the repo. Role `demo`:
  - Can see everything, start and stop their own Gladi, and open the synthetic staff links.
  - **Cannot** edit contacts or templates, delete data, or see anything about the token beyond "active/inactive".
- **Gladi is isolated per session.** Each Gladi has its own `drill_run_id` and the dashboard shows only that session's Gladi, so two judges can try it at the same time without interfering. A Gladi ends automatically after 30 minutes, and its data is cleaned up after 24 hours.
- **The Gladi panel** lists synthetic staff per village with an **"Buka sebagai petugas"** button (opens `/d/<token>` in a new tab or as a QR code), plus the SMS simulator. Judges can play both sides.
- **Resetting the demo data:** `uv run rantai-seed --reset` (admin only, via CLI).

### 6.7 BPBD dashboard and public page

- **`/` (public):**
  - Current status of Merapi and the latest information for Banyumas, with attribution (§8).
  - Level explanations.
  - What Rantai Siaga is (the problem, with sources).
  - "Masuk BPBD" link.
  - About & licences page.
- **`/bpbd` (login):**
  - **Map:** Leaflet + OSM; village polygons coloured by status. MAGMA WMS overlays loaded straight from Leaflet (P1): `pmbgi:KRB_GA_2023_KSP`, `pmbgi:prakiraan_{current month}`, `pmbgi:zkgt_indonesia`, `pmbgi:ga_rek`. Each has a GetLegendGraphic legend and the attribution "Peta: MAGMA Indonesia, PVMBG · bulan/tahun". The browser cache is respected (max-age 3600), and no tiles are prefetched.
  - **Live board (SSE):** active events, KPIs, a "Telepon sekarang" queue, and a help-request queue.
  - **Village panel:** roles, statuses, timestamps, delivery history, the card that was sent.
  - **Gladi:** choose a scenario → start/stop → report.
  - **SMS simulator.**
  - **Post-event report:** printable page with the timeline from MAGMA publication → sent → each village's confirmation, plus metrics.
  - **Status data:** last fetch time per poller, data age, token guard status (without showing the token).
- **`/d/<token>` (village staff, mobile-first PWA):** card inbox, buttons, offline mode, install instructions, ntfy subscription (P1), TOA script for `TAKMIR`.
- **`/toa/<alert>` (P1):** announcement script built from a template that includes the official status and recommendation (read verbatim) plus local actions. Printable A4. Audio via espeak-ng is P2.

## 7. Data model (SQLite, SQLModel)

| Table | Contents |
|---|---|
| `desa` | kode (PK, Kemendagri), nama, kecamatan, kabupaten, centroid lat/lng, polygon (GeoJSON text), area (merapi/banyumas) |
| `desa_profile` | kode, krb (JSON `{volcano: max indga}`), krb_by_sample (JSON), gm_max, eq_class, fetched_at |
| `bmkg_warning` (P1) | identifier (CAP), event, severity, area descriptions, kecamatan matched, effective/expires, raw XML, fetched_at |
| `bersaudara` | kode_asal, kode_penerima, sumber_url |
| `contact` | id, kode_desa, role, nama (synthetic), phone (synthetic for the demo), channels (JSON), access_token_hash, ntfy_topic, active, is_simulated |
| `admin_user` | id, username, password_hash (argon2id), role (bpbd/admin), failed_attempts, locked_until |
| `magma_snapshot` | id, endpoint, params, payload, sha256, fetched_at, source_published_at |
| `auth_state` | single row: token (on the server only), token_expires_at, last_login_attempt_at, last_error |
| `poll_job` | name, interval_s, next_run_at, last_ok_at, last_error, consecutive_failures |
| `hazard_event` | id, kind (VOLCANO_LEVEL, VEN, GROUND_MOVEMENT, EARTHQUAKE), source_ref (uuid/noticenumber), status_text, level, rekomendasi_asli, published_at, fetched_at, lat/lng, drill_run_id (nullable) |
| `alert` | id, event_id, kode_desa, zone, created_at, drill_run_id |
| `delivery` | id, alert_id, contact_id, channel(s), state, ref_code, ack_token_hash (one-time), sent_at, ack_at, progress_at, done_at, help_at, next_escalation_at, escalation_level |
| `delivery_log` | delivery_id, from_state, to_state, via (pwa/ntfy/sms/sim), at |
| `sms_outbox` / `sms_inbox` | id, phone, body, segments, status, created_at, sent_at / received_at, parsed |
| `drill_run` | id, scenario_id, started_by, started_at, ended_at, clock_factor |
| `events_seq` | seq (autoincrement), topic, payload (JSON, without secrets), at |
| `audit_log` | at, actor, action, target, ip (truncated) |

- Times are stored in UTC and shown in WIB, with the time-zone label taken from the source (WIB/WITA).

## 8. Compliance with rules 8.x (each item has an automated test)

0. **Other sources get their own attribution.** BMKG data (P1) carries "Sumber: BMKG · <time>". It is never mixed into or presented as MAGMA data, and the MAGMA disclaimer still appears.
1. **Attribution on every hazard display:** a single `<SumberMagma>` component (frontend) and a `attribution()` helper (backend, for SMS/ntfy/TOA) with the format:
   `Sumber: MAGMA Indonesia, PVMBG · Diterbitkan: <source time> · Diambil: <fetched_at> · Aplikasi ini bukan kanal peringatan resmi PVMBG.`
   Tests check that every page and message template carries it.
2. **Status matches official data:** the string comes verbatim from `status-date` and is never derived from text, colours or AI. The consistency check is in §6.1. An e2e test compares what is displayed with the snapshot.
3. **No predicting or reinterpreting status:** targeting rules (§6.3) only choose recipients; the UI labels them "Aturan penargetan Rantai Siaga". Panduan lokal is clearly separated from the PVMBG recommendation.
4. **Staleness:** per data type a `max_age` (status 30 minutes; VAR 7 hours at Level III/IV and 26 hours at I/II; events 24 hours for "terkini").
   - When exceeded: a grey **KEDALUWARSA** badge, the "terkini" wording removed, and the last fetch time shown.
   - The PWA's offline cache shows "Tersimpan offline: <time>".
5. **Original recommendation always shown** (committee rule): visualisations or summaries may only appear *next to* the original text.
6. **No PVMBG/Badan Geologi/ESDM logos.** Our own icon and name.
7. **Gladi labels everywhere:** "SIMULASI / LATIHAN, BUKAN KEJADIAN NYATA" banner, `[LATIHAN]` prefix, original MAGMA times plus "diputar ulang <time>".

## 9. Security (counts for 7% of the score)

- **Secrets:**
  - Only in `.env` (filled in by the team lead) plus `.env.example`.
  - `.gitignore` covers `.env`, `*.db` and `data/fixtures/private/`.
  - **gitleaks** runs over the whole git history before submission.
  - The token never goes to the client or the logs (log redaction filter).
- **BPBD auth:**
  - argon2id passwords.
  - Short-lived JWT (PyJWT) in an **httpOnly + Secure + SameSite=Strict** cookie.
  - CSRF: mutating endpoints require the `X-Requested-With` header + Origin check.
  - Lockout after 5 failures.
  - Admin endpoints require role `admin`.
- **Village-staff auth:**
  - Access token ≥ 128-bit random; stored as a SHA-256 hash; revocable.
  - Scope: only that contact's deliveries.
  - Ack tokens are one-time and tied to a single delivery.
- **Rate limits (slowapi):**
  - login 5/minute/IP
  - ack 30/minute/token
  - sms-gateway 60/minute
  - public 120/minute/IP
- **Input validation:** Pydantic on every input; a strict regex for SMS replies; lengths capped. **No file uploads** (contacts are imported through a CLI script).
- **HTTP (Caddy):**
  - HTTPS and HSTS.
  - Strict CSP: `default-src 'self'`; img/tile from OSM and the MAGMA WMS; connect to self.
  - `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors 'none'`.
  - CORS limited to our own origin.
- **VPS:**
  - SSH key only.
  - ufw allows 22/80/443.
  - The app runs as a non-root user.
  - DB file mode 600.
  - Unattended security upgrades.
- **Privacy (UU PDP):** the demo uses synthetic data only. Vulnerable-group data (P2) stays per village; BPBD sees only aggregates.
- **Scans attached to the docs:** `pip-audit`, `npm audit --omit=dev`, gitleaks, `ruff check`, bandit (optional).

## 10. Gladi mode (replaying historical events)

- **Scenarios** in `data/drills/*.yaml`. Each points to **real MAGMA records** (by id/noticenumber) stored unchanged as fixtures, with their original times. Planned scenarios (final records chosen once the token is used for `record_snapshots`):
  1. **Merapi, Level III (Siaga):** the real `status-date` record for Merapi (current level and effective date) + one real Merapi VAR (with its recommendation). Then, if Merapi has a VEN record, a real one.
  2. **Ground movement:**
     - Primary: a real ground-movement response in **Banyumas** (via `/ground-movement/filter?city_id=…`).
     - If there isn't one, use a real response from the nearest kabupaten (e.g. Banjarnegara/Purbalingga/Cilacap) **at its original location**. That kabupaten's villages are then added to the data (`prepare_desa.py` is parameterised).
     - The data is **never moved** to Banyumas.
  3. (P1) **Earthquake:** a real PVMBG earthquake analysis near the demo area.
  4. (P1) **Heavy rain in Banyumas:** a real BMKG nowcast warning recorded while it was active (December is rainy season), stored unchanged, then combined with the MAGMA vulnerability zones. If none was recorded by 13 Dec, this scenario is dropped. We never write fake BMKG warnings.
  5. (optional) **Slamet:** a real Slamet VAR/status record (the generic pipeline proves it works for a second volcano).
- **Run:**
  - BPBD starts a Gladi → `drill_run` (clock factor, e.g. **1 drill minute = 2 real seconds**, shown on screen).
  - Events are created with `drill_run_id`, and all channels use the `[LATIHAN]` prefix.
  - Drill metrics are kept separate from real metrics.
  - At the end, a report is produced and the drill data can be deleted.
- **Committee basis:** the technical meeting allowed historical/simulation data as long as it isn't altered and is labelled.

## 11. Deployment and operations

- **State on 11 Dec:**
  - The Azure VM isn't provisioned yet (the team lead has a student account).
  - `record_snapshots` (the single login) hasn't been run yet.
  - The plan does both on day 1, so P0 #10 doesn't pile up at the end.
- **Azure for Students:**
  - B1s VM, Ubuntu 24.04.
  - Public IP with a DNS label → `https://<label>.<region>.cloudapp.azure.com`.
  - Caddy gets a Let's Encrypt certificate automatically.
- **systemd:** `rantai-api` (uvicorn 1 worker), `rantai-worker`, `ntfy`, `caddy`. All `Restart=always`.
- **Monitoring:** `/healthz` reports DB OK, last poll OK and token guard state.
- **Deploy:** `deploy/setup_vps.sh` (idempotent): user, ufw, Caddy, ntfy, uv, Python 3.12, systemd. Updates go out by `git pull` + `uv sync --frozen` + uploading the frontend `dist`.
- **Backup:** `sqlite3 rantai.db ".backup"` daily (cron), keeping 3 copies.
- **Fallback:** laptop + Cloudflare quick tunnel for recording the demo if the VPS has a problem. Disclosed as proprietary infrastructure in the docs.
- **Judges' local setup:**
  - `uv sync` → `uv run rantai-init` (DB + seed demo + replay).
  - `npm ci && npm run dev`.
  - Or `scripts/run_local.ps1` / `run_local.sh`.

## 12. Components and licences (10.x)

| Component | Licence | Role |
|---|---|---|
| Python 3.12 | PSF | runtime |
| FastAPI, Pydantic, SQLModel/SQLAlchemy, httpx, uvicorn, PyJWT, argon2-cffi, slowapi | MIT/BSD | backend |
| Shapely (GEOS LGPL, as a wheel) | BSD-3 | prep + point-in-polygon |
| SQLite | Public domain | DB |
| React, Vite, TypeScript, Tailwind CSS, vite-plugin-pwa (Workbox), react-router | MIT/Apache-2.0 | frontend |
| Leaflet | BSD-2 (**not** react-leaflet, which is Hippocratic) | map |
| Lucide | ISC | UI icons |
| Recharts (P2, optional) | MIT | chart |
| ntfy | Apache-2.0/GPL-2.0 | push |
| Caddy | Apache-2.0 | HTTPS reverse proxy |
| espeak-ng (P2, separate process) | GPL-3.0 | TTS |
| Termux + Termux:API (P2) | GPL-3.0 | SMS gateway |
| Dev tools: uv, pytest, Playwright, ruff, eslint, pip-audit, gitleaks | MIT/Apache | not runtime |
| Data: cahyadsn/wilayah + wilayah_boundaries | MIT (provenance stated in the docs) | villages |
| Data: OpenStreetMap tiles | ODbL + tile policy (attribution, light traffic) | basemap |
| Data: MAGMA API | MAGMA/PVMBG rights, attribution | primary source |
| Data: BMKG CAP nowcast (P1) | BMKG terms: attribution "Sumber: BMKG", 60 requests/min/IP | heavy-rain trigger (supporting source; committee allows it as long as MAGMA stays primary) |
| Infrastructure: Azure VM, Let's Encrypt | proprietary / free | hosting, disclosed |

- **Disclosure for the browser Web Push service (if Web Push is used):** proprietary, with ntfy as the open alternative already integrated (rule 10.5).
- `docs/COMPONENTS.md` lists names, versions, sources and licences generated from `uv pip list` / `npm ls`, plus the items above.

## 13. MVP priorities (one person)

**P0: must work (end of 12 Dec)**
1. MAGMA client (guard, limiter, live/replay), pollers, snapshots, events, consistency check.
2. Prepared village data + `my-location` profiles (Merapi ≤ 20 km + Banyumas) + **monthly landslide forecast per village (WMS `prakiraan`) → `GT_PRAKIRAAN` cards for Banyumas**.
3. Targeting volcano + ground movement; card templates for Merapi I–IV × KRB1–3 × 4 roles, and ground-movement location/surroundings × 4 roles.
4. Staff PWA: inbox, card, buttons 1/2/3/9, offline.
5. SMS simulator + parser.
6. Escalation engine T1/T2/T3 + statuses.
7. BPBD dashboard: map, live board, village panel (SSE).
8. Gladi mode with scenarios 1–2.
9. All 8.x components; BPBD auth + staff tokens; HTTP security.
10. Deployed over HTTPS on Azure.

**P1: important (morning of 13 Dec)**
- **BMKG nowcast trigger → `GT_HUJAN` card "Ronda lereng, siapkan evakuasi"** for Banyumas villages with Tinggi/Menengah vulnerability. Can be dropped if time runs out without breaking anything else.
- ntfy with the "Diterima" button
- earthquake trigger
- post-event report
- TOA script page
- sister-village recipients
- app icon + mascot (our own SVG in the SDYMOON style, used on the public page and the app icon, not on alert screens)
- level explanations

**P2: if time allows**
- espeak-ng audio
- real SMS gateway via Termux
- (moved up: the monthly landslide forecast is now P0, WMS overlays P1)
- Recharts timeline
- vulnerable-group checks per person

## 14. Testing and verification

- **pytest:**
  - Auth guard (no login < 61 minutes, survives restarts).
  - Token bucket and 429 Retry-After.
  - Snapshot hash idempotency.
  - Consistency check.
  - Staleness.
  - SMS parser (valid and invalid cases).
  - Targeting per zone.
  - Card selection.
  - Escalation timing with a fake clock.
  - The delivery state machine.
  - Attribution present in every SMS/ntfy/TOA template.
  - Security: auth, CSRF header, rate limits, tokens out of scope.
- **Contract tests:** parsers against the Postman examples + recorded real snapshots.
- **Playwright e2e:** BPBD login → start Gladi → staff PWA acknowledges → dashboard turns green within ≤ 3 s (SSE) → SMS simulator reply "9" goes to the help queue → report shows the metrics. Also: attribution and the LATIHAN banner are visible.
- **Quality gates before submitting:** ruff, eslint, `tsc --noEmit`, pytest, Playwright, pip-audit, npm audit, gitleaks. All green, with output attached to the docs.

## 15. Demo video scenario (2–3 minutes)

1. **0:00–0:20 Problem.** Lewotobi 2024 (the village head deleted the post), Semeru 2021 (stopped at the WhatsApp group). "Peringatan terkirim ≠ sampai ≠ ditindaklanjuti."
2. **0:20–0:40 Real data.** Public page: Merapi's official status from MAGMA with attribution, time and disclaimer; the village map with KRB profiles (5 sample points).
3. **0:40–1:20 Gladi Merapi.**
   - BPBD starts the drill. The real Merapi record is replayed, labelled LATIHAN.
   - Villages light up 🟡.
   - On a phone (device frame) the RELAWAN at Kepuharjo receives a card: the official status, the PVMBG recommendation verbatim, and local actions. They tap "Diterima".
   - The dashboard turns 🟢 live.
4. **1:20–1:50 SMS and escalation.**
   - The SMS simulator shows the SMS to a village without internet. The reply "1" is accepted.
   - Another village doesn't answer → T1 resend → T2 "TELEPON SEKARANG" with the camat's number.
   - A sister village gets "siapkan penerimaan pengungsi".
5. **1:50–2:15 Banyumas landslide.** A real MAGMA landslide record: the village at the point plus its neighbours get cards. One village replies "9 butuh bantuan" and it appears in the BPBD queue.
6. **2:15–2:40 Metrics + report.** Median time-to-acknowledge, % reached, escalations. "Pertama kalinya keterlambatan mil terakhir terukur."
7. **2:40–3:00 Reliability and compliance.** Live on HTTPS; open source; security scans clean; "bukan kanal resmi PVMBG, melengkapi MAGMA".

Recording: Playwright (script) + a device frame for the phone shots. Narrated by the team lead.

## 16. Decided by the team lead vs. my calls

**Decided by the team lead:**
- Name: Rantai Siaga.
- Demo area: Merapi + Banyumas.
- Zero cost, open source.
- Built solo with Claude; teammates test.
- Approach A (chosen as the most functional, efficient and reliable).
- Hosting: Azure for Students (has a student account).
- Banyumas landslide: option (b). Add the BMKG nowcast trigger → "Ronda lereng, siapkan evakuasi" card for villages with Tinggi/Menengah vulnerability (MAGMA). P1, can be dropped if time runs out.
- Slamet included through the generic volcano pipeline, with a Slamet VAR poller.
- Approved my calls: behaviour after credentials expire, demo mode for synthetic contacts, the `juri` account + per-session Gladi, condensed cards, empty recommendations.
- No Docker.
- Secrets only in `.env`, filled in by the team lead.
- Proposed stack (with the changes below).
- UI: Lucide; icon and mascot drawn ourselves; alert screens serious.

**My calls (open to correction):**
- APScheduler removed (worker loop with a persisted schedule).
- SSE.
- Passwordless village staff (personal links).
- No file uploads.
- gitleaks.
- 5 sample points per village, Merapi radius 20 km.
- Escalation T1/T2/T3 at 15/30/60 minutes.
- Gladi clock 1 minute = 2 seconds.
- Copying `MAGMA_TOKEN` to the VPS so there's a single login.
- Earthquake ≤ 100 km and M ≥ 5.0.
- Recharts optional.
- Repo **private** on GitHub + ZIP for submission; no open-source licence file. Instead a `NOTICE` explaining that the economic rights pass to PVMBG (Rule 9) and the third-party licences.

## 17. Left to the builder

- Internal module names, folder layout within `backend/app` and `frontend/src`, API endpoint names.
- Detailed visual design within the constraints (via frontend-design + baseline-ui + fixing-accessibility).
- Template wording, as long as each line has a source in `sumber_panduan`.
- Which real records are used for Gladi (chosen from the snapshot recording).

## 18. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Login collision or token invalid | Single login + `MAGMA_TOKEN` copied over; persisted guard; replay mode for development |
| No Banyumas ground-movement record in MAGMA | Use a real record from a neighbouring kabupaten at its original location (§10) |
| Azure email verification fails or is slow | Laptop + tunnel fallback for demo and recording; app runs locally |
| WMS GetFeatureInfo returns nothing at some points, or the next month's `prakiraan` layer isn't published yet | Keep the last month's value labelled with its month (staleness rule). A missing value means "tidak ada data prakiraan", never a guess |
| BMKG CAP area format doesn't match kecamatan names, or no warnings while we build | Match by area description + polygon if present. Feature is P1 and can be dropped. Never fake a warning |
| Time runs out | Strict P0 list; P1/P2 can be dropped without breaking the demo |
| Operator blocks bulk SMS | Real SMS is P2; the simulator is the main channel in the demo |
