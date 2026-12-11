# Rantai Siaga Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship Rantai Siaga for the MAGMA API Hackathon 2026: MAGMA events → per-village role action cards → PWA/SMS(-simulator)/ntfy delivery → 1/2/3/9 confirmations → escalation → live BPBD dashboard, with Gladi replay. Deployed on HTTPS and submitted before **13 Dec 2026 23:59 WIB**.

**Architecture:** Two Python 3.12 processes (`api` = FastAPI + SSE, `worker` = MAGMA pollers + escalation + dispatch) share one SQLite WAL file. A React/Vite PWA is served statically by Caddy on an Azure B1s VM. All spatial work is precomputed by scripts into `data/`, and runtime point-in-polygon uses Shapely in memory.

**Tech Stack:**
- Backend: uv, FastAPI, SQLModel/SQLite, httpx, Shapely, PyJWT, argon2-cffi, slowapi, pydantic-settings, PyYAML.
- Frontend: React + Vite + TypeScript + Tailwind, react-router, Leaflet, Lucide, vite-plugin-pwa.
- Services: ntfy, Caddy, systemd.
- Tooling: pytest, Playwright, ruff, eslint, pip-audit, npm audit, gitleaks.

**Spec:** `docs/superpowers/specs/2026-12-11-rantai-siaga-design.md` (read it first; section numbers below refer to it).

## Global Constraints

- Python **3.12** (`uv python install 3.12`); Node 24; TypeScript 5.9 (not 7).
- Every runtime dependency is open source with a clear licence. Never add react-leaflet (Hippocratic), FCM, Twilio, WhatsApp, Google Maps, or hosted LLMs.
- MAGMA base URL `https://vsi.esdm.go.id/data`. Only endpoints from `magma_api_postman_collection.json`.
- `/api/v2` limits: local caps **50/min** and **4,000/day** (daily reset 00:00 UTC). Login at most **once per 61 minutes**, persisted. On 429, wait `Retry-After`. Minimum poll interval ≥ 60 s.
- `.env` only, filled in by the team lead. **Never write, print, log or commit the secret or token.** Commit `.env.example`. No `Co-Authored-By` trailers in commits.
- Attribution on every hazard output: `Sumber: MAGMA Indonesia, PVMBG · Diterbitkan: <source time> · Diambil: <fetched_at> · Aplikasi ini bukan kanal peringatan resmi PVMBG.` (SMS uses the short form in spec §6.5).
- Status text is copied **verbatim** from `status-date` (e.g. `"Level III (Siaga)"`). Never derived or predicted.
- The original PVMBG `rekomendasi` is always shown verbatim. Local guidance is labelled `Panduan tindakan lokal — disusun dari dokumen Renkon/SOP, bukan rekomendasi PVMBG`.
- Staleness `max_age`:
  - status: 30 min
  - VAR: 7 h at Level III/IV, 26 h at Level I/II
  - event "terkini": 24 h
- Escalation T1/T2/T3 = 15/30/60 min. Gladi clock: 1 drill minute = 2 real seconds.
- Gladi output always carries a `[LATIHAN]` prefix plus the banner `SIMULASI / LATIHAN — BUKAN KEJADIAN NYATA`.
- `DELIVERY_MODE=demo` (default): real events → `SIAP_KIRIM_DEMO`, no outbound messages, no escalation.
- MAGMA WMS (public, no token): `https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms`.
  - Layer names are always `pmbgi:<layer>`. The forecast is `pmbgi:prakiraan_{YYYY}_{M}` (no leading zero), read through GetFeatureInfo property `zona_perki`.
  - GetCapabilities is forbidden (403).
  - No bulk tile pulling.
- `WATCHED_VOLCANOES=MER,SLA`. Merapi village radius 20 km. Banyumas = all 331 villages. 5 sample points per village. Profiling ≤ 3 req/s.
- UI language Bahasa Indonesia. Icons: Lucide; app icon and mascot are our own SVG. No mascot on alert screens. No PVMBG/ESDM logos.
- Timestamps stored in UTC and shown in WIB/WITA with the source's label.

## Review Focus

1. **MAGMA goes away mid-run** (timeout, 5xx, 429, or 401 after the token expires on 14 Dec). The worker must keep running and the UI must show KEDALUWARSA with the last fetch time. Expect no crash, no login storm and no blank page. Tests: Task 2 (`test_429_sets_retry_after`, `test_401_marks_token_invalid_no_relogin_within_guard`), Task 5 (`test_job_failure_keeps_runner_alive`), Task 3 (`test_stale_status_after_30_min`).
2. **Messy SMS replies**:
   - `" 1 "`, `"1 k7q"`
   - a reply after SELESAI
   - an unknown ref
   - a contact with two open alerts
   - garbage text

   Expected: idempotent transitions, the latest open delivery wins, and garbage gets one rate-limited usage SMS. Tests: Task 8.
3. **Name mismatches between MAGMA endpoints.** `status-date` lists volcano *names* and VAR uses *codes*. Map through `volcano/list` with a case/space-insensitive name match; a name that doesn't match is logged and skipped, never guessed. Test: Task 4 (`test_status_name_maps_to_code_case_insensitive`, `test_unknown_name_skipped`).
4. **Reused or revoked tokens:**
   - a revoked staff link → 401
   - a reused one-time ack token → 409
   - a staff token reading another contact's delivery → 404

   Tests: Task 10.
5. **Worker restart during escalation or drills.** There must be no duplicate resend, and `next_escalation_at` must continue from the DB. Test: Task 9 (`test_restart_does_not_double_escalate`).

---

## File Structure

```
rantai-siaga/
  pyproject.toml            # uv project; console scripts rantai-api, rantai-worker, rantai-init, rantai-seed
  .env.example  .gitignore  README.md  NOTICE
  backend/app/
    config.py               # Settings (pydantic-settings), reads .env
    db.py                   # engine (WAL, busy_timeout=5000), get_session, init_db
    models.py               # all SQLModel tables (spec §7)
    clock.py                # Clock protocol, SystemClock, FakeClock
    magma/client.py         # MagmaClient, LoginGuard, RateLimiter, MagmaUnavailable
    magma/replay.py         # replay transport from data/fixtures/magma
    magma/parsers.py        # pure parsers -> dataclasses
    magma/wms.py            # tile_bbox_3857(), feature_info() for GetFeatureInfo
    domain/staleness.py     # is_stale()
    domain/attribution.py   # attribution_long(), attribution_sms()
    domain/ingest.py        # snapshots -> hazard_event (idempotent, consistency check)
    domain/geo.py           # DesaIndex (Shapely STRtree), load_profiles()
    domain/targeting.py     # target_villages(event) -> list[Target]
    domain/cards.py         # CardLibrary.load(), select()
    domain/delivery.py      # create_alerts_and_deliveries(), apply_action()
    domain/escalation.py    # escalation_tick()
    domain/gladi.py         # start_drill(), stop_drill(), drill_now()
    channels/sms.py         # format_sms(), parse_reply(), outbox/inbox ops
    channels/ntfy.py        # (P1) publish()
    channels/bmkg.py        # (P1) parse_nowcast(), match_kecamatan()
    worker/runner.py        # loop over poll_job rows + escalation tick + dispatch
    worker/jobs.py          # one function per poller (spec §6.1 table)
    api/main.py             # create_app(); mounts routers; security headers in dev
    api/security.py         # hash_password, verify, JWT cookie, csrf_guard, token hashing
    api/routes_public.py  routes_auth.py  routes_bpbd.py  routes_petugas.py
    api/routes_sms.py  routes_gladi.py  routes_stream.py
  backend/tests/            # mirrors app/; fixtures in tests/fixtures/
  scripts/  prepare_desa.py  profile_desa.py  record_snapshots.py  seed_demo.py  run_local.ps1  sms_gateway_termux.py(P2)
  data/  desa/{merapi,banyumas}.geojson  desa/bersaudara.yaml  profiles/profiles.json
         cards/{gunungapi,gerakan_tanah,hujan}.yaml  drills/*.yaml  fixtures/magma/*.json|xml
  frontend/  package.json vite.config.ts tailwind  src/{main.tsx, app.tsx, lib/api.ts, lib/sse.ts,
             components/{SumberMagma,StatusLevel,StaleBadge,DrillBanner,ActionCard,DesaMap}.tsx,
             routes/{PublicHome,About,BpbdLogin,BpbdDashboard,GladiPanel,SmsSimulator,PetugasInbox,Toa,Report}.tsx}
             public/{icon.svg, mascot.svg, manifest icons}  tests-e2e/*.spec.ts
  deploy/  Caddyfile  setup_vps.sh  systemd/{rantai-api,rantai-worker,ntfy}.service  ntfy/server.yml
  docs/  COMPONENTS.md AI_DISCLOSURE.md SECURITY.md DEMO.md  superpowers/{specs,plans}
```

## Hourly Schedule (WIB)

👤 = a step only the team lead can do: credentials, accounts, recording, teammates.

| Time | Work | Task |
|---|---|---|
| **11 Dec 15:00–16:00** | Scaffold backend + frontend + tooling | T1 |
| 16:00–17:30 | MAGMA client (guard, limiter, replay) | T2 |
| 17:30–18:00 | 👤 Fill `.env`, run `record_snapshots` once (single login), copy token → `MAGMA_TOKEN` | T2 step 8 |
| 18:00–19:00 | Parsers + staleness + attribution | T3, T4 |
| 19:00–20:30 | Village prep + profiling (runs ±25 min in the background) · 👤 sign up for Azure for Students + create the VM in parallel | T6 · T15 step 1 |
| 20:30–22:00 | Models + ingestion + worker runner | T5 |
| 22:00–23:00 | Targeting + monthly forecast job | T7, T7b |
| **23:00 ✅ CHECKPOINT DAY 1** | see below | |
| **12 Dec 08:00–09:30** | Action card templates (±48) + loader | T8a |
| 09:30–11:00 | Deliveries, state machine, SMS format/parser, simulator backend | T8 |
| 11:00–12:00 | Escalation engine | T9 |
| 12:00–14:00 | API: auth, security, staff/BPBD/SMS routes, SSE | T10 |
| 14:00–15:30 | Frontend shell, design system, compliance components | T11 |
| 15:30–17:00 | Staff PWA | T12 |
| 17:00–19:30 | BPBD dashboard (map, live board, village panel, SMS simulator) | T13 |
| 19:30–21:00 | Gladi (backend + panel), `juri` account, seed | T14 |
| 21:00–23:00 | Deploy to Azure over HTTPS | T15 |
| **23:00 ✅ CHECKPOINT DAY 2 (all of P0 live)** | see below | |
| **13 Dec 08:00–09:30** | Playwright e2e + compliance tests | T16 |
| 09:30–11:00 | P1: BMKG nowcast → `GT_HUJAN` | T17 |
| 11:00–12:00 | P1: ntfy + "Diterima" button | T18 |
| 12:00–13:30 | P1: earthquake, sister villages, TOA page, post-event report, level glossary | T19 |
| 13:30–14:30 | P1: icon + mascot, public page polish, a11y/baseline pass | T20 |
| 14:30–15:30 | Security audit: pip-audit, npm audit, gitleaks, headers | T21 |
| 15:30–17:00 | Docs: README, COMPONENTS, AI_DISCLOSURE, SECURITY, DEMO, NOTICE | T22 |
| 17:00–18:30 | 👤 Teammates try the live app (checklist) → fix issues | T23 |
| 18:30–20:00 | 👤 Record the demo video | T24 |
| 20:00–20:45 | 👤 Session walking teammates through the code | T23 step 4 |
| 20:45–22:30 | Buffer: fixes + redeploy | |
| 22:30–23:30 | 👤 Package the ZIP + submit | T25 |
| **23:30 ✅ CHECKPOINT DAY 3 (submitted)** | buffer until 23:59 | |

**Drop order if time runs short** (never drop P0): T20 mascot → T19 TOA/report → T18 ntfy → T17 BMKG.

### Checkpoint Day 1 (11 Dec 23:00): all must be true
- `uv run pytest -q` passes. `ruff check .` is clean.
- `data/profiles/profiles.json` holds all Banyumas (331) and Merapi ≤ 20 km villages, each with `krb`, `gm_max`, `fetched_at`. Banyumas villages also have `gm_forecast.month == "2026-12"`.
- `rantai-worker --once` in replay mode creates exactly one `GM_FORECAST` event for 2026-12.
- `MAGMA_MODE=replay uv run rantai-worker --once` creates `hazard_event` rows from fixtures with no error, and running it a second time creates **0** new rows.
- `MAGMA_MODE=live uv run rantai-worker --once` on the laptop (using `MAGMA_TOKEN`) leaves `/api/v2` usage at ≤ 10 requests, with **no** login (`auth_state.last_login_attempt_at` unchanged).
- The Azure VM is running, SSH works, and the DNS label resolves.

### Checkpoint Day 2 (12 Dec 23:00): all must be true
- `https://<label>.<region>.cloudapp.azure.com` loads over HTTPS. `/healthz` returns `{"db":"ok","last_poll_ok":true,"token":"active"}`.
- Gladi Merapi end to end on the live URL: start → villages turn 🟡 → staff PWA presses "Diterima" → the dashboard turns 🟢 within ≤ 3 s.
- In the SMS simulator, replying "9" adds the village to the help queue. With no reply, T1/T2 escalation shows up on the drill clock.
- Every hazard display shows attribution, time and "bukan kanal resmi".
- Backend tests pass, and `npm run build` + `tsc --noEmit` pass.

### Checkpoint Day 3 (13 Dec 23:30): all must be true
- Playwright e2e passes against the live URL.
- pip-audit, npm audit and gitleaks are clean (or justified), with the output saved in `docs/SECURITY.md`.
- The README covers everything rule 6.3 requires. COMPONENTS.md, AI_DISCLOSURE.md, `.env.example`, the demo video, the ZIP and the repo link are ready.
- The submission form is sent, and the confirmation screenshot is saved.

---

### Task 1: Scaffold and tooling

**Files:**
- Create: `pyproject.toml`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/tests/test_config.py`, `.env.example`, `README.md` (stub), `NOTICE`
- Create: `frontend/` (Vite React TS template), `frontend/tailwind.config.ts`, `frontend/eslint.config.js`

**Interfaces:**
- Produces: `Settings` with fields:
  - `magma_mode: Literal["live","replay"]="replay"`
  - `magma_base_url="https://vsi.esdm.go.id/data"`
  - `magma_app_id: SecretStr|None`, `magma_secret_key: SecretStr|None`, `magma_token: SecretStr|None`
  - `db_path="rantai.db"`
  - `jwt_secret: SecretStr`
  - `sms_gateway_token: SecretStr|None`
  - `delivery_mode: Literal["demo","live"]="demo"`
  - `watched_volcanoes: list[str]=["MER","SLA"]`
  - `ntfy_url: str|None`, `ntfy_publish_token: SecretStr|None`
  - `public_base_url="http://localhost:5173"`

  and the function `get_settings() -> Settings` (cached).

- [ ] **Step 1:** `uv python install 3.12`. `uv init --package` with name `rantai-siaga`, `requires-python = "==3.12.*"`.
  - Deps: fastapi, uvicorn[standard], sqlmodel, httpx, shapely, pyjwt, argon2-cffi, slowapi, pydantic-settings, pyyaml.
  - Dev: pytest, pytest-asyncio, ruff, pip-audit, respx.
  - Package dir `backend/app`.
- [ ] **Step 2: Failing test** `test_settings_defaults_and_secret_masking`. With no `.env` it asserts:
  - `magma_mode=="replay"`
  - `watched_volcanoes==["MER","SLA"]`
  - `"secret" not in repr(Settings(magma_secret_key="secret"))`
- [ ] **Step 3:** Implement `config.py` with `SettingsConfigDict(env_file=".env")` and a CSV parser for `WATCHED_VOLCANOES`. Run `uv run pytest backend/tests/test_config.py -v` → PASS.
- [ ] **Step 4:** Write `.env.example` with every key, empty values, and a comment per key (no real values).
- [ ] **Step 5:** `npm create vite@latest frontend -- --template react-ts`. Add tailwindcss, react-router-dom, leaflet, lucide-react and vite-plugin-pwa. `npm run build` → succeeds.
- [ ] **Step 6:** Write `NOTICE`: economic rights transfer to PVMBG (Peraturan §9); third-party licences are listed in docs/COMPONENTS.md.
- [ ] **Step 7:** Commit `chore: scaffold backend, frontend and tooling`.

### Task 2: MAGMA client (guard, limiter, replay, snapshot recorder)

**Files:**
- Create: `backend/app/clock.py`, `backend/app/db.py`, `backend/app/models.py` (only `AuthState`, `MagmaSnapshot` and `PollJob` in this task; others are added in T5), `backend/app/magma/client.py`, `backend/app/magma/replay.py`, `scripts/record_snapshots.py`
- Test: `backend/tests/magma/test_client.py`

**Interfaces:**
- Produces:
  - `Clock.now() -> datetime` (UTC aware); `FakeClock(start).advance(seconds)`.
  - `init_db(path) -> Engine` (sets `PRAGMA journal_mode=WAL`, `busy_timeout=5000`).
  - `@dataclass MagmaResult(payload: Any, raw: bytes, fetched_at: datetime, sha256: str, status: int)`.
  - `class MagmaUnavailable(Exception)` with `reason: str` and `retry_at: datetime|None`.
  - `class MagmaClient(settings, engine, clock, transport=None)` with:
    - `async get(path: str, params: dict|None=None, *, auth: bool=True) -> MagmaResult`
    - `token_state() -> Literal["active","invalid","missing"]`
  - The client writes a `MagmaSnapshot` row for every 200 response.

- [ ] **Step 1: Failing tests** (respx mocks + FakeClock + tmp SQLite):
  - `test_uses_env_token_without_login`: with `magma_token` set, the request has `Authorization: Bearer <token>` and no POST to `/api/login/stakeholder` happens.
  - `test_login_once_then_reuse`: no env token → 1 login → 3 GETs reuse the token. `auth_state.token` is stored.
  - `test_login_guard_61_minutes_persists_across_instances`: record a login attempt; a new client instance on the same DB at +60 min refuses to log in (raises `MagmaUnavailable(reason="login_guard")`); at +61 min it may.
  - `test_401_marks_token_invalid_no_relogin_within_guard`: 401 → `token_state()=="invalid"` → next `get` raises `MagmaUnavailable("login_guard")` without any HTTP call.
  - `test_429_sets_retry_after`: 429 with `Retry-After: 120` → raises with `retry_at = now+120s`. A call before `retry_at` makes no HTTP request.
  - `test_rate_limiter_50_per_minute_and_daily_cap`: the 51st call within a minute raises `MagmaUnavailable("local_rate_limit")`. The daily counter resets at 00:00 UTC.
  - `test_public_endpoint_skips_auth`: `auth=False` sends no Authorization header.
  - `test_snapshot_row_written_with_sha256`.
  - `test_token_never_in_logs` (caplog contains neither the token nor the secret).
- [ ] **Step 2:** Run `uv run pytest backend/tests/magma/test_client.py -v` → FAIL (module missing).
- [ ] **Step 3:** Implement `clock.py`, `db.py`, the three models, and `client.py`.
  - Login: `POST {base}/api/login/stakeholder?app_id=&secret_key=`.
  - The limiter and guard are persisted in `auth_state` (`requests_today`, `day_utc`, `minute_window_start`, `minute_count`, `last_login_attempt_at`, `token`, `token_invalid`, `retry_at`).
  - httpx timeout 20 s.
  - A logging filter redacts anything matching the token or secret.
- [ ] **Step 4:** Implement `replay.py`: an `httpx.MockTransport` that maps `path` (+ sorted query) to `data/fixtures/magma/<slug>.json|xml` and returns 404 when it's missing. Test `test_replay_serves_fixture_and_404s_unknown`.
- [ ] **Step 5:** Run the tests → PASS. Commit `feat: MAGMA client with persisted login guard, rate limiter and replay`.
- [ ] **Step 6:** Implement `scripts/record_snapshots.py`.
  - In live mode it fetches each endpoint once and writes fixtures:
    - `volcano/list`, `volcano/list/status-date`, `var/MER`, `var/SLA`
    - `ven?page=1`, `ven/filter?code=MER&start_date=2026-01-01&end_date=<today>`
    - `ground-movement/filter?city_id=<Banyumas>`, `area` lookups
    - `earthquake-tsunami/latest`, `geohazard-dashboard/rektek`, `public/cap/feed`
  - It prints the token **only** when it's freshly obtained and stdout is a TTY, with the message: "salin ke MAGMA_TOKEN di .env laptop dan VPS".
  - It refuses to run if `.env` is tracked by git.
- [ ] **Step 7:** Seed `data/fixtures/magma/` with the Postman example bodies too (a script extracts them) so tests don't depend on recording.
- [ ] **Step 8 👤:** The team lead fills `.env` (app id + secret), runs `uv run python scripts/record_snapshots.py` **once**, and puts the printed token in `MAGMA_TOKEN`. Verify: `git status` doesn't show `.env`, and the fixtures exist. Commit the fixtures `chore: record real MAGMA snapshots for replay`. **Check first:** the payloads contain no secrets (they are public data).

### Task 3: Staleness and attribution

**Files:**
- Create: `backend/app/domain/staleness.py`, `backend/app/domain/attribution.py`
- Test: `backend/tests/domain/test_staleness.py`, `test_attribution.py`

**Interfaces:**
- Produces:
  - `is_stale(kind: Literal["status","var","event"], fetched_at: datetime, now: datetime, level: int|None=None) -> bool`
  - `attribution_long(published_at: datetime|None, fetched_at: datetime, tz_label: str="WIB") -> str`
  - `attribution_sms(fetched_at: datetime) -> str` returns `"Sumber: MAGMA Indonesia, PVMBG dd/mm HH:MM. Bukan kanal resmi."`
  - `attribution_bmkg(issued_at: datetime) -> str`

- [ ] **Step 1: Failing tests:**
  - `test_stale_status_after_30_min` (29 min False, 31 min True)
  - `test_var_level3_7h_level1_26h`
  - `test_event_24h`
  - `test_attribution_long_exact_text` (compares against the exact Global Constraints string with WIB formatting `11 Des 2026 14:05 WIB`)
  - `test_attribution_sms_short_and_ascii`
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. Use Indonesian month abbreviations (Jan, Feb, Mar, Apr, Mei, Jun, Jul, Agu, Sep, Okt, Nov, Des). **Step 4:** PASS. **Step 5:** Commit `feat: staleness rules and attribution text`.

### Task 4: Parsers

**Files:**
- Create: `backend/app/magma/parsers.py`
- Test: `backend/tests/magma/test_parsers.py` (uses `data/fixtures/magma/*` from T2)

**Interfaces:**
- Produces dataclasses + functions:
  - `VolcanoRef(code, name, lat, lng, smithsonian_id)`; `parse_volcano_list(payload) -> dict[str, VolcanoRef]` keyed by code.
  - `StatusEntry(code, name, level: int, status_text: str, since: date)`; `parse_status_date(payload, refs) -> dict[str, StatusEntry]` (keyed by code; name match normalised: lowercase, spaces/hyphens collapsed).
  - `VarReport(code, level, noticenumber, published_at, rekomendasi: str, visual: str)`; `parse_var(payload) -> VarReport`.
  - `Ven(id, code, published_at, tingkat_aktivitas: str, rekomendasi: str, deskripsi: str)`; `parse_ven(payload) -> Ven`.
  - `CapEntry(kind: Literal["ven","vona"], ref: str, title: str, updated: datetime, volcano_name: str)`; `parse_cap_feed(xml: bytes) -> list[CapEntry]` (uses `xml.etree.ElementTree` with the Atom namespace; the volcano name is the text before " — ").
  - `GroundMovement(id, published_at, lat, lng, kabupaten, kecamatan, kelurahan, judul, rekomendasi: str|None, url)`; `parse_ground_movement(item) -> GroundMovement`.
  - `Earthquake(id, published_at, lat, lng, magnitude: float, rekomendasi_html: str, judul)`; `parse_earthquake(item)`.

- [ ] **Step 1: Failing tests** against the fixtures:
  - `test_status_name_maps_to_code_case_insensitive` ("Merapi" → `MER`, `status_text` copied byte-for-byte)
  - `test_unknown_name_skipped` (logs a warning and the name is not in the result)
  - `test_parse_var_keeps_rekomendasi_verbatim` (`\r\n` preserved)
  - `test_parse_ven_iso_datetime_to_utc`
  - `test_parse_cap_feed_extracts_ven_uuid_and_volcano` (`urn:magma:ven:<uuid>` → ref = uuid)
  - `test_ground_movement_null_rekomendasi_ok`
  - `test_earthquake_fields`
- [ ] **Step 2:** FAIL. **Step 3:** Implement as pure functions with no I/O. **Step 4:** PASS. **Step 5:** Commit `feat: MAGMA payload parsers`.

### Task 5: Models, ingestion, worker runner

**Files:**
- Modify: `backend/app/models.py` (add every table from spec §7: `Desa`, `DesaProfile`, `Bersaudara`, `Contact`, `AdminUser`, `HazardEvent`, `Alert`, `Delivery`, `DeliveryLog`, `SmsOutbox`, `SmsInbox`, `DrillRun`, `EventsSeq`, `AuditLog`, `BmkgWarning`)
- Create: `backend/app/domain/ingest.py`, `backend/app/worker/jobs.py`, `backend/app/worker/runner.py`
- Test: `backend/tests/domain/test_ingest.py`, `backend/tests/worker/test_runner.py`

**Interfaces:**
- Consumes: `MagmaClient.get`, the parsers (T4), `Clock`.
- Produces:
  - `HazardEvent.kind ∈ {"VOLCANO_LEVEL","VEN","GROUND_MOVEMENT","EARTHQUAKE","BMKG_RAIN"}`, unique `(kind, source_ref, drill_run_id)`.
  - `ingest_status(session, statuses: dict[str,StatusEntry], var_by_code: dict[str,VarReport], now) -> list[HazardEvent]`: creates `VOLCANO_LEVEL` only when the level differs from the stored `current_level` for that code **and** the VAR level agrees, or 30 min have passed since the change was first seen (spec §6.1). Otherwise it records `consistency_hold=True` on the status cache row.
  - `ingest_ven(session, ven, now)`, `ingest_ground_movement(session, gm, now)` and `ingest_earthquake(session, eq, now)` are idempotent on `source_ref`.
  - `emit(session, topic: str, payload: dict)` appends to `EventsSeq`.
  - `run_once(ctx) -> None` and `run_forever(ctx)`: for each due `PollJob` row (`next_run_at <= now`) it calls the job; on `MagmaUnavailable` it records `last_error` and sets `next_run_at=max(now+interval, retry_at)`; any other exception is logged and the job rescheduled. After that come `escalation_tick` (T9) and `dispatch_outbox` (T8). The CLI is `rantai-worker [--once]`.
  - Job names and intervals exactly as in spec §6.1:
    - `cap_feed` 60 s
    - `volcano_status` 300 s
    - `var_MER` and `var_SLA` 900 s
    - `earthquake` 600 s
    - `ground_movement` 600 s
    - `rektek` 1800 s
    - `volcano_list` 86400 s
    - `gm_forecast` 86400 s (refreshes village forecasts only when the WIB calendar month differs from the stored `gm_forecast.month`; implemented in T7b)
    - `bmkg_nowcast` 300 s (added in T17)

- [ ] **Step 1: Failing tests:**
  - `test_level_change_creates_event_once` (two identical runs → 1 event)
  - `test_level_change_held_when_var_disagrees_then_released_after_30_min`
  - `test_first_seen_status_sets_baseline_no_event`
  - `test_ven_idempotent`
  - `test_job_failure_keeps_runner_alive` (a job raising `RuntimeError` doesn't stop the other jobs)
  - `test_retry_at_respected_in_next_run`
  - `test_replay_once_creates_events_then_zero` (end-to-end with the replay transport)
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Verify the Day 1 checkpoint commands for the worker. **Step 6:** Commit `feat: event ingestion and restart-safe worker runner`.

### Task 6: Village data and hazard profiles (scripts)

**Files:**
- Create: `scripts/prepare_desa.py`, `scripts/profile_desa.py`, `backend/app/domain/geo.py`
- Data out: `data/desa/merapi.geojson`, `data/desa/banyumas.geojson`, `data/profiles/profiles.json`
- Test: `backend/tests/domain/test_geo.py`, `backend/tests/scripts/test_prepare.py`

**Interfaces:**
- Produces:
  - GeoJSON features with properties `{kode, nama, kecamatan, kabupaten, area: "merapi"|"banyumas", centroid:[lat,lng]}`. Geometry is a lon/lat Polygon/MultiPolygon (cahyadsn stores `[lat,lng]`, so **swap to `[lng,lat]`**).
  - `profiles.json` maps `kode → {krb: {"MERAPI": 3}, krb_by_sample: [...], gm_max: "Menengah"|null, eq_class: str|null, fetched_at: iso, gm_forecast: {month: "2026-12", zona_perki_max: "Tinggi"|null, fetched_at: iso}|null}`. Banyumas villages only get `gm_forecast`.
  - `magma/wms.py`:
    - `tile_bbox_3857(lat, lng, z=14) -> tuple[bbox: tuple[float,float,float,float], x: int, y: int]` (Web-Mercator tile containing the point; pixel within a 256×256 tile).
    - `async feature_info(client: MagmaClient, layer: str, lat: float, lng: float) -> list[dict]` (GET `/api/public/geohazard/map-layer/wms` with `service=WMS, version=1.1.1, request=GetFeatureInfo, layers=query_layers=layer, srs=EPSG:3857, width=height=256, info_format=application/json`, `auth=False`; returns the `features[].properties` list).
    - `forecast_layer(month: date) -> str` → `"pmbgi:prakiraan_2026_12"`.
  - `class DesaIndex.load(geojson_paths) ` with `.containing(lat,lng) -> str|None`, `.neighbors(kode) -> list[str]` (shared boundary via `touches`/`intersects`) and `.get(kode)`.
  - `load_profiles(path) -> dict[str, Profile]`.
  - `GM_ORDER = ["Sangat Rendah","Rendah","Menengah","Tinggi"]`.

- [ ] **Step 1: Failing tests:**
  - `test_parse_cahyadsn_row_swaps_lat_lng` (fixture row `33.02.01.2001 Cirahab`)
  - `test_merapi_filter_20km` (a village 25 km away is excluded)
  - `test_containing_point_returns_kode`
  - `test_neighbors_symmetric`
  - `test_profile_merge_takes_max_indga_and_max_gm`
  - `test_tile_bbox_contains_point_and_pixel_in_range` (for (-7.394, 109.040) at z14: `minx < x_m < maxx`, `0 <= x,y < 256`)
  - `test_forecast_layer_name_no_leading_zero` (`date(2026,1,5)` → `"pmbgi:prakiraan_2026_1"`)
  - `test_feature_info_parses_zona_perki` (respx returns the property set recorded live on 11 Dec: `{"unsur":"Menengah","zona_perki":"Tinggi",...}` → `zona_perki == "Tinggi"`)
- [ ] **Step 2:** FAIL. **Step 3:** Implement `prepare_desa.py`.
  - It downloads `wilayah_boundaries_kel_{33.02,33.08,33.09,33.10,34.04}.sql` from cahyadsn (raw GitHub) into `data/raw/` (gitignored) and kecamatan names from cahyadsn/wilayah.
  - It parses rows with the regex `\('(\d\d\.\d\d\.\d\d\.\d{4})','([^']+)',(-?[\d.]+),(-?[\d.]+),'(\[.*?\]\]\])'`.
  - It filters Merapi villages by minimum distance from the polygon to MER `(-7.542, 110.442)` ≤ 20 km and writes the GeoJSON.
- [ ] **Step 4:** Implement `profile_desa.py`.
  - Sample points: `representative_point`, the vertex nearest the closest watched volcano moved 50 m inwards, and 3 interior points from a seeded grid (seed = kode).
  - Calls `MagmaClient.get("/api/public/geohazard/my-location", {"lat","lng"}, auth=False)` with sleep ≥ 0.34 s between calls.
  - Also, for Banyumas villages, `feature_info(forecast_layer(current WIB month))` at 3 points (representative + 2 interior). Store `gm_forecast` with `zona_perki_max` using `GM_ORDER`.
  - Resumable: it skips villages already in `profiles.json`.
  - `--limit N` for testing.
- [ ] **Step 5:** PASS the tests. Run `uv run python scripts/prepare_desa.py`, then `uv run python scripts/profile_desa.py` in the background (about 25 min).
  - Verify:
    - Kepuharjo `34.04.17.2004` has `krb.MERAPI == 3`.
    - ≥ 300 Banyumas villages have `gm_max` filled.
    - ≥ 300 Banyumas villages have `gm_forecast.month == "2026-12"`.
    - Print the count per `zona_perki_max`.
- [ ] **Step 6:** Commit the GeoJSON + profiles (provenance + MIT in `data/README.md`) `feat: village geometry and MAGMA hazard profiles`.

### Task 7: Targeting

**Files:**
- Create: `backend/app/domain/targeting.py`
- Test: `backend/tests/domain/test_targeting.py`

**Interfaces:**
- Consumes: `DesaIndex`, profiles, `Bersaudara` rows, `HazardEvent`.
- Produces: `@dataclass Target(kode: str, zone: Literal["KRB3","KRB2_1","PENERIMA","GT_LOKASI","GT_SEKITAR","GEMPA","GT_HUJAN"], reason: str)` and `target_villages(event, index, profiles, pairs, volcano_name_by_code) -> list[Target]`.
- Rules (spec §6.3):
  - `VOLCANO_LEVEL` for code V at level ≥ 2 → `krb[V]==3` gets KRB3; `krb[V] in (1,2)` gets KRB2_1. Level 1 → []. For KRB3 villages, add their sister host villages → PENERIMA.
  - `VEN` → only `krb[V] >= 2`.
  - `GROUND_MOVEMENT` → the containing village gets GT_LOKASI and its neighbours GT_SEKITAR. A point outside the demo area → [].
  - `EARTHQUAKE` → epicentre ≤ 100 km from the demo area **and** M ≥ 5.0 → villages whose `eq_class` contains "Menengah" or "Tinggi" → GEMPA (P1; the function exists now and is tested).
  - Reason strings, e.g. `"Desa Anda memiliki wilayah di KRB III Gunung Merapi (5 titik sampel, MAGMA)"`.

- [ ] **Step 1: Failing tests** (small synthetic GeoJSON + profiles fixture):
  - `test_level3_targets_krb3_and_krb21`
  - `test_level1_targets_nothing`
  - `test_ven_excludes_krb1`
  - `test_sister_village_gets_penerima`
  - `test_ground_movement_point_and_neighbors`
  - `test_ground_movement_outside_area_empty`
  - `test_earthquake_distance_and_magnitude_threshold`
  - `test_slamet_targets_banyumas_village_with_krb_slamet`
  - `test_forecast_targets_tinggi_menengah_only` (`GM_FORECAST` event → Banyumas villages with `zona_perki_max` ∈ {Tinggi, Menengah} → `GT_PRAKIRAAN`; Rendah/None excluded)
- [ ] **Step 2:** FAIL → **Step 3:** implement (add zone `GT_PRAKIRAAN` to the `Target.zone` Literal) → **Step 4:** PASS → **Step 5:** commit `feat: village targeting rules`.

### Task 7b: Monthly landslide forecast job (P0, MAGMA WMS)

**Files:**
- Modify: `backend/app/worker/jobs.py` (job `gm_forecast`), `backend/app/domain/ingest.py` (`ingest_forecast`)
- Test: `backend/tests/worker/test_gm_forecast.py`

**Interfaces:**
- Consumes: `feature_info`, `forecast_layer` (T6), `load_profiles`, `target_villages` (T7).
- Produces:
  - `ingest_forecast(session, month: str, per_desa: dict[str, str|None], fetched_at) -> HazardEvent|None`: one event per month, kind `GM_FORECAST`, `source_ref = "prakiraan_2026_12"`, `status_text = "Prakiraan gerakan tanah <Bulan YYYY>"`; idempotent.
  - The job refreshes only when the month changed, at ≤ 3 requests/s. It updates the `DesaProfile.gm_forecast` rows.
  - On a layer missing (empty features for every point, or HTTP 404) it keeps the previous month's values and marks them stale (never guesses).

- [ ] **Step 1: Failing tests:**
  - `test_forecast_event_once_per_month`
  - `test_forecast_not_refetched_same_month` (0 HTTP calls on the second run)
  - `test_missing_layer_keeps_previous_and_marks_stale`
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** PASS → **Step 5:** commit `feat: monthly landslide forecast from MAGMA WMS`.

**✅ CHECKPOINT DAY 1. Run the list under "Checkpoint Day 1" and report each line with its output.**

### Task 8a: Action card templates

**Files:**
- Create: `data/cards/gunungapi.yaml`, `data/cards/gerakan_tanah.yaml`, `data/cards/hujan.yaml` (P1 content, file created now), `data/cards/SUMBER.md`, `backend/app/domain/cards.py`
- Test: `backend/tests/domain/test_cards.py`

**Interfaces:**
- YAML entries: `{id, hazard: volcano|ground_movement|rain, level: 2|3|4|null, zone, role: KADES|RELAWAN|NAKES|TAKMIR, judul, aksi: [str], sms_ringkas: str, sumber_panduan: str}`.
- Produces: `CardLibrary.load(dir) -> CardLibrary`; `.select(hazard, level, zone, role) -> Card` (raises `KeyError` if missing).

- [ ] **Step 1:** Gather the sources: Renkon Erupsi Merapi Sleman 2020, Renkon DIY 2019, Renkon Jateng 2020–2023 (URLs in `SIAGA_DESA_BRIEF.md`/the research notes), Kepmendesa 71/2021, and the PVMBG ground-movement recommendations in the fixtures. Write a page/section for every line in `SUMBER.md`.
- [ ] **Step 2: Failing tests:**
  - `test_full_matrix_present` (volcano: levels 2,3,4 × {KRB3,KRB2_1,PENERIMA} × 4 roles = 36; ground_movement: {GT_LOKASI,GT_SEKITAR,GT_PRAKIRAAN} × 4 = 12. `GT_PRAKIRAAN` actions follow PVMBG's standard monthly-forecast advice: watch slopes, patrol when rain lasts > 2 hours, prepare evacuation routes)
  - `test_every_card_has_sumber_and_3_to_5_actions_each_le_90_chars`
  - `test_sms_ringkas_le_70`
  - `test_no_card_claims_pvmbg_authorship` (no text contains "PVMBG merekomendasikan")
- [ ] **Step 3:** Write the YAML content (plain Bahasa Indonesia; Siaga KRB3 RELAWAN includes evacuating vulnerable groups and livestock, per the Sleman 2020 SOP) and implement `cards.py`. **Step 4:** PASS. **Step 5:** Commit `feat: sourced role action cards`.

### Task 8: Alerts, deliveries, state machine, SMS format/parser

**Files:**
- Create: `backend/app/domain/delivery.py`, `backend/app/channels/sms.py`
- Test: `backend/tests/domain/test_delivery.py`, `backend/tests/channels/test_sms.py`

**Interfaces:**
- Consumes: `Target`, `CardLibrary`, `Settings.delivery_mode`, attribution (T3).
- Produces:
  - `create_alerts_and_deliveries(session, event, targets, now, drill_run_id=None) -> list[Alert]`: one Delivery per active contact per target village, roles KADES/RELAWAN/NAKES/TAKMIR.
    - `ref_code` is 3 characters `[A-Z0-9]`, unique among the contact's open deliveries.
    - `ack_token` is `secrets.token_urlsafe(24)`; only the SHA-256 is stored and the raw value is returned to the dispatcher once.
    - State: `SIAP_KIRIM_DEMO` when `delivery_mode=="demo"` and `drill_run_id is None`; otherwise `ANTRE`.
  - `States: ANTRE, TERKIRIM, DITERIMA, DIKERJAKAN, SELESAI, SIAP_KIRIM_DEMO; flag help_at`.
  - `apply_action(session, delivery, action: Literal[1,2,3,9], via: Literal["pwa","sms","sim","ntfy"], now) -> bool` (False = no change). It only moves forward (1 < 2 < 3); 9 sets `help_at` and keeps the state. It logs to `DeliveryLog` and calls `emit("delivery", ...)`.
  - `village_status(alert_deliveries, now) -> Literal["HIJAU","KUNING","MERAH","UNGU","ABU"]` (spec §6.6: green = KADES or RELAWAN ≥ DITERIMA).
  - `format_sms(delivery, card, event, desa_nama, fetched_at, is_drill) -> str`: spec §6.5 format; `[LATIHAN] ` prefix when it's a drill.
  - `sms_segments(text) -> int` (GSM-7 153/160).
  - `parse_reply(text) -> tuple[int, str|None] | None` with regex `^\s*([1239])(?:\s+([A-Za-z0-9]{3}))?\s*$`.
  - `handle_inbound_sms(session, phone, text, now) -> Literal["applied","usage_sent","ignored"]`.
  - `dispatch_outbox(session, now)`:
    - Moves every `ANTRE` delivery to `TERKIRIM` with `sent_at=now` (the PWA is always a channel) and sets `next_escalation_at = sent_at + T1`.
    - Writes the SMS row: status `SIM` for the simulator, or `ANTRE` for the gateway (P2) when `SMS_GATEWAY_TOKEN` is set.
    - Calls `emit("delivery", …)`.

- [ ] **Step 1: Failing tests:**
  - `test_demo_mode_real_event_no_outbound` (state `SIAP_KIRIM_DEMO`, no outbox rows)
  - `test_drill_creates_outbox_with_latihan_prefix`
  - `test_sms_contains_attribution_and_ref_and_le_3_segments`
  - `test_parse_reply_variants` (`" 1 "`→(1,None), `"1 k7q"`→(1,"K7Q"), `"5"`→None, `"halo"`→None)
  - `test_reply_without_ref_applies_to_latest_open`
  - `test_reply_after_selesai_is_noop`
  - `test_unknown_ref_falls_back_to_latest_open`
  - `test_garbage_sends_one_usage_sms_per_10_min`
  - `test_help_flag_keeps_state`
  - `test_village_status_colors`
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** PASS → **Step 5:** commit `feat: deliveries, SMS format and reply parser`.

### Task 9: Escalation engine

**Files:**
- Create: `backend/app/domain/escalation.py`
- Test: `backend/tests/domain/test_escalation.py`

**Interfaces:**
- Consumes: `Delivery.next_escalation_at`, `escalation_level`, `drill_now()` (T14 provides the drill clock; until then use `now`).
- Produces: `escalation_tick(session, now) -> int` (number of escalations).
  - Per alert (village): if no KADES/RELAWAN delivery is ≥ DITERIMA:
    - at T1 = 15 min after `sent_at`: resend + create a CADANGAN delivery
    - at T2 = 30 min: CAMAT delivery + `emit("telepon", {kode})`
    - at T3 = 60 min: alert `tidak_terjangkau=True`
  - Times scale with the drill clock factor (1 drill min = 2 s). Skip `SIAP_KIRIM_DEMO`.

- [ ] **Step 1: Failing tests** (FakeClock):
  - `test_t1_resend_and_cadangan_once`
  - `test_t2_camat_and_telepon_event`
  - `test_t3_unreachable`
  - `test_ack_before_t1_stops_escalation`
  - `test_restart_does_not_double_escalate` (call `escalation_tick` twice at the same time, and once from a new session, → 1 escalation)
  - `test_drill_clock_factor_scales_thresholds`
  - `test_demo_mode_never_escalates`
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** PASS → **Step 5:** commit `feat: persisted escalation engine`.

### Task 10: API: security, auth, routes, SSE

**Files:**
- Create: `backend/app/api/main.py`, `security.py`, `routes_*.py`
- Test: `backend/tests/api/test_security.py`, `test_petugas.py`, `test_bpbd.py`, `test_sms_routes.py`, `test_stream.py`, `test_public.py`

**Interfaces:**
- Produces (all JSON, prefix `/api`):
  - `GET /api/public/status`: watched volcanoes `{code,name,status_text,since,fetched_at,stale:bool,consistency_hold:bool,attribution}` + the latest Banyumas info (current month's forecast summary + latest ground movement) + glossary + `credentials_expired: bool` (true when `token_state != "active"` and status is stale). The frontend shows the banner `Kredensial hackathon berakhir; status tidak lagi diperbarui — rujuk magma.esdm.go.id` (spec §6.1).
  - `POST /api/auth/login` `{username,password}` → sets cookie `rs_session` (JWT HS256, 8 h, httpOnly, Secure unless localhost, SameSite=Strict). `POST /api/auth/logout`. `GET /api/auth/me`.
  - BPBD (role bpbd|admin|demo):
    - `GET /api/bpbd/overview`: KPIs, active events, village statuses, phone queue, help queue (filtered by `drill_run_id` of the session when one is given)
    - `GET /api/bpbd/desa/{kode}`
    - `GET /api/bpbd/report/{event_id}`
    - `GET /api/bpbd/health`
  - Staff: `GET /api/petugas/me` (header `X-Petugas-Token`) → contact + open deliveries with cards, rekomendasi_asli and attribution. `POST /api/petugas/deliveries/{id}/action` `{action:1|2|3|9}`.
  - Ack via notification: `POST /api/ack/{ack_token}?a=1` (one-time; 409 when reused).
  - SMS:
    - `GET /api/sms-gateway/outbox`, `POST /api/sms-gateway/inbox` (Bearer `SMS_GATEWAY_TOKEN`)
    - `GET /api/sim/sms?drill_run_id=`, `POST /api/sim/sms/reply` `{phone,text}` (role bpbd/demo, drill only)
  - SSE: `GET /api/stream?drill_run_id=`, `text/event-stream`. It polls `EventsSeq` every 1 s, sends `id:` = seq, honours `Last-Event-ID` and requires a session.
  - `GET /healthz` (no auth): `{"db":"ok","last_poll_ok":bool,"token":"active|invalid|missing"}`.
- Security:
  - argon2id hashing; lockout after 5 failures for 15 min.
  - `csrf_guard` on all POST except `/api/ack/*` and the gateway: requires `X-Requested-With: rantai` + same-origin `Origin`.
  - slowapi limits: login 5/min/IP, ack 30/min, gateway 60/min, public 120/min.
  - Pydantic models with `max_length`. The `demo` role is forbidden from admin routes.
  - Staff tokens are stored as SHA-256; `Contact.active=False` → 401.

- [ ] **Step 1: Failing tests** (FastAPI TestClient):
  - `test_login_sets_httponly_samesite_cookie`
  - `test_lockout_after_5_failures`
  - `test_post_without_csrf_header_403`
  - `test_revoked_petugas_token_401`
  - `test_petugas_cannot_read_other_contact_404`
  - `test_ack_token_one_time_409_on_reuse`
  - `test_gateway_requires_bearer`
  - `test_demo_role_cannot_call_admin_routes_403`
  - `test_public_status_includes_attribution_and_stale_flag`
  - `test_public_status_text_verbatim_from_snapshot`
  - `test_stream_resumes_from_last_event_id`
  - `test_healthz_never_contains_token`
- [ ] **Step 2:** FAIL → **Step 3:** implement (CLI `rantai-api` = `uvicorn app.api.main:create_app --factory --workers 1`) → **Step 4:** PASS → **Step 5:** commit `feat: secured API, staff links, SSE stream`.

### Task 11: Frontend shell and compliance components

Use skills: **frontend-design** (pick the visual direction first; alert screens calm and serious), **context7** (Leaflet, vite-plugin-pwa docs).

**Files:**
- Create: `frontend/src/lib/api.ts`, `lib/sse.ts`, `components/SumberMagma.tsx`, `StatusLevel.tsx`, `StaleBadge.tsx`, `DrillBanner.tsx`, `ActionCard.tsx`, `app.tsx` (routes), `routes/PublicHome.tsx`, `routes/About.tsx`
- Test: `frontend/src/components/*.test.tsx` (vitest + testing-library; add as dev deps)

**Interfaces:**
- `api.ts`: `apiGet<T>(path)`, `apiPost<T>(path, body)` (always sends `X-Requested-With: rantai`, `credentials:"include"`).
- `sse.ts`: `subscribe(drillRunId|null, onEvent) -> () => void` (EventSource, reconnects).
- `<SumberMagma publishedAt fetchedAt tzLabel />` renders the exact attribution string. `<StaleBadge stale fetchedAt />` renders `KEDALUWARSA · diambil <time>`. `<StatusLevel text since />` renders the `status_text` **as given**; level colour from the number only. `<DrillBanner />`.
- `<ActionCard card rekomendasiAsli reason status onAction />`: rekomendasi collapsed by default with the label `Rekomendasi PVMBG (teks asli)`; buttons 1/2/3/9 have ≥ 44 px targets.

- [ ] **Step 1: Failing tests:**
  - `SumberMagma renders exact attribution`
  - `StaleBadge shows KEDALUWARSA when stale`
  - `StatusLevel never rewrites text`
  - `ActionCard shows rekomendasi asli label and local-guidance label`
- [ ] **Step 2:** FAIL → **Step 3:** implement + the PublicHome (watched volcano statuses, Banyumas info, glossary, problem story with sources, "Masuk BPBD") + About (licences, data sources, disclaimer) → **Step 4:** PASS + `npm run build` → **Step 5:** commit `feat: frontend shell and compliance components`.

### Task 12: Staff PWA

Use skills: **frontend-design**, **fixing-accessibility**.

**Files:**
- Create: `frontend/src/routes/PetugasInbox.tsx`, `vite.config.ts` PWA config (manifest name "Rantai Siaga", `start_url` `/d/`, offline cache for `/api/petugas/me` with stale-while-revalidate, showing `Tersimpan offline: <time>`)
- Test: `frontend/tests-e2e/petugas.spec.ts`

**Interfaces:**
- Route `/d/:token`: stores the token in `localStorage` (`rs_petugas`), calls `/api/petugas/me`, subscribes to SSE, renders `ActionCard` list. Actions go to `POST /api/petugas/deliveries/{id}/action`. In a drill, show `DrillBanner`.

- [ ] **Step 1: Failing e2e:** `petugas sees card with attribution and can confirm` (seeded drill → open `/d/<token>` → the card shows `Sumber: MAGMA Indonesia, PVMBG` and `bukan kanal peringatan resmi` → click "Diterima" → the state label is `Diterima`).
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** PASS → **Step 5:** commit `feat: village staff PWA`.

### Task 13: BPBD dashboard

Use skills: **frontend-design**, **baseline-ui**, **context7** (Leaflet).

**Files:**
- Create: `frontend/src/routes/BpbdLogin.tsx`, `BpbdDashboard.tsx`, `SmsSimulator.tsx`, `components/DesaMap.tsx`

**Interfaces:**
- `DesaMap`:
  - Leaflet with OSM tiles (`© OpenStreetMap contributors`) and village GeoJSON (served by `GET /api/public/desa.geojson`, gzip).
  - Fill colour from the `village_status` colours (HIJAU #2e7d32, KUNING #f9a825, MERAH #c62828, UNGU #6a1b9a, ABU #9e9e9e) plus a legend with text, not colour alone.
- Dashboard:
  - KPI tiles: % of villages reached, median and p90 time-to-ack, escalations, help requests.
  - "Telepon sekarang" list with `tel:` links.
  - Help queue and active events.
  - Village panel drawer.
  - Live via `subscribe`.
  - Token health pill from `/api/bpbd/health`.
- `SmsSimulator`: a list of phones with conversation bubbles, segment counts and a reply box (`POST /api/sim/sms/reply`).

- MAGMA WMS overlays (toggle, off by default): `L.tileLayer.wms(WMS_URL, {layers: "pmbgi:KRB_GA_2023_KSP" | "pmbgi:prakiraan_<Y>_<M>" | "pmbgi:zkgt_indonesia" | "pmbgi:ga_rek", format:"image/png", transparent:true, version:"1.1.1", tiled:true})`.
  - Each overlay gets a legend `<img>` from `...&request=GetLegendGraphic&layer=<name>&format=image/png` and the attribution `Peta: MAGMA Indonesia, PVMBG · <bulan tahun>`.
  - No prefetching.
  - CSP `img-src` already allows `https://vsi.esdm.go.id`.

- [ ] **Step 1: Failing e2e:** `dashboard turns village green after petugas confirms` (2 browser contexts: BPBD + staff; ≤ 3 s after the click the village row shows `HIJAU`), and `sms simulator reply 9 lands in help queue`.
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** PASS → **Step 5:** commit `feat: BPBD live dashboard and SMS simulator`.

### Task 14: Gladi mode, `juri` account, seed

**Files:**
- Create: `backend/app/domain/gladi.py`, `backend/app/api/routes_gladi.py`, `data/drills/merapi_siaga.yaml`, `data/drills/gerakan_tanah.yaml`, `scripts/seed_demo.py`, `frontend/src/routes/GladiPanel.tsx`
- Test: `backend/tests/domain/test_gladi.py`, `frontend/tests-e2e/gladi.spec.ts`

**Interfaces:**
- Drill YAML: `{id, judul, steps: [{at_drill_min: 0, fixture: "var_MER.json"|..., kind}]}`. Fixtures are referenced unchanged from `data/fixtures/magma/`.
- `start_drill(session, scenario_id, user_id, now, clock_factor=30.0) -> DrillRun` (30 = 1 drill minute per 2 s). `drill_now(run, now) -> datetime`. `stop_drill`. `expire_drills(now)` (auto-stop after 30 min, purge after 24 h).
- Routes:
  - `POST /api/gladi/start` `{scenario_id}`
  - `POST /api/gladi/{id}/stop`
  - `GET /api/gladi/scenarios`
  - `GET /api/gladi/{id}/contacts` (synthetic staff + `/d/` links; role demo/bpbd)
  - `POST /api/gladi/from-event/{event_id}` ("Jalankan sebagai Gladi")
- `seed_demo.py` (`rantai-seed [--reset]`):
  - synthetic contacts: 4 roles + CADANGAN + CAMAT per targeted village, phones `+62 800-0000-xxxx`, names like `Petugas Simulasi 017`, `is_simulated=True`
  - users `admin` (password from `.env` `ADMIN_PASSWORD`) and `juri` (`JURI_PASSWORD`)
  - prints the staff links

- [ ] **Step 1: Failing tests:**
  - `test_drill_events_flagged_and_isolated` (KPIs for drill A exclude drill B and real events)
  - `test_drill_clock_factor`
  - `test_drill_auto_stop_30min_and_purge_24h`
  - `test_scenario_uses_fixture_unchanged` (`rekomendasi_asli` equals the fixture text)
  - `test_from_event_copies_real_event_as_drill`
  - e2e `gladi merapi full loop` (start → yellow → staff ack → green → no reply elsewhere → T1/T2 visible on the drill clock)
- [ ] **Step 2:** FAIL → **Step 3:** implement. For the ground-movement scenario, pick a real record from the fixtures (Banyumas if one exists; otherwise the nearest kabupaten at its original location, and add that kabupaten's villages via `prepare_desa.py --kab <code>`) → **Step 4:** PASS → **Step 5:** commit `feat: Gladi replay mode with isolated drill runs`.

### Task 15: Deploy to Azure (HTTPS)

**Files:**
- Create: `deploy/setup_vps.sh`, `deploy/Caddyfile`, `deploy/systemd/rantai-api.service`, `rantai-worker.service`, `ntfy.service`, `deploy/ntfy/server.yml`, `scripts/run_local.ps1`

**Interfaces:**
- Caddy: `{$DOMAIN}`; `/api/*` and `/healthz` → `127.0.0.1:8000`; `/ntfy/*` → `127.0.0.1:2586`; everything else → `/srv/rantai/frontend/dist` with an SPA fallback.
- Headers:
  - `Strict-Transport-Security: max-age=31536000`
  - `Content-Security-Policy: default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org https://vsi.esdm.go.id; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: strict-origin-when-cross-origin`
- systemd: user `rantai`, `WorkingDirectory=/srv/rantai`, `EnvironmentFile=/srv/rantai/.env`, `Restart=always`. DB at `/srv/rantai/var/rantai.db` (chmod 600).

- [ ] **Step 1 👤 (11 Dec, during T6):** Sign up for Azure for Students. Create an Ubuntu 24.04 B1s VM, SSH key auth. NSG allows 22/80/443. Give the public IP a DNS label. Verify: `ssh rantai@<label>.<region>.cloudapp.azure.com` works.
- [ ] **Step 2:** `setup_vps.sh` (idempotent) installs: ufw, unattended-upgrades, Caddy (official apt repo), ntfy (deb), uv + Python 3.12, git, sqlite3, espeak-ng (P2), and a cron for the daily `.backup` keeping 3 copies.
- [ ] **Step 3 👤:** Copy `.env` to the server **by hand** (`scp`). It's never committed. Set `MAGMA_MODE=live` and `DELIVERY_MODE=demo`.
- [ ] **Step 4:** Deploy: `git pull`, `uv sync --frozen`, `rantai-init`, `rantai-seed`, `npm ci && npm run build` locally → `scp -r dist`, `systemctl restart rantai-api rantai-worker`.
- [ ] **Step 5: Verify:**
  - `curl -sI https://<domain>` shows HSTS + CSP.
  - `curl -s https://<domain>/healthz` → `{"db":"ok","last_poll_ok":true,"token":"active"}`.
  - The Gladi loop runs by hand on the live URL.
- [ ] **Step 6:** Commit `chore: deployment scripts`.

**✅ CHECKPOINT DAY 2. Run the list under "Checkpoint Day 2" and report each line with its output.**

### Task 16: E2E and compliance sweep

**Files:**
- Create: `frontend/tests-e2e/compliance.spec.ts`, `frontend/playwright.config.ts` (`baseURL` from `E2E_BASE_URL`)

- [ ] **Step 1: Tests:**
  - `every hazard page shows attribution, time and disclaimer` (public, dashboard, staff card, SMS simulator, TOA if present)
  - `drill pages show LATIHAN banner`
  - `no PVMBG or ESDM logo images` (no `img[src*=esdm]`)
  - `status text equals backend snapshot text`
- [ ] **Step 2:** Run locally (replay) and against the live URL → all PASS. Commit `test: e2e compliance sweep`.

### Task 17 (P1): BMKG nowcast → `GT_HUJAN`

**Files:**
- Create: `backend/app/channels/bmkg.py`; add to `data/cards/hujan.yaml` (4 roles); add job `bmkg_nowcast` to `worker/jobs.py`
- Test: `backend/tests/channels/test_bmkg.py`

**Interfaces:**
- `parse_nowcast(xml: bytes) -> list[BmkgAlert(identifier, event, severity, areas: list[str], polygons: list[list[tuple[float,float]]], effective, expires, description)]`
- `match_kecamatan(alert, kecamatan_names: set[str], index) -> set[str]`: matches by normalised area-description names and/or polygon intersection with Banyumas villages.
- Target: villages in the matched kecamatan whose current `gm_forecast.zona_perki_max ∈ {"Tinggi","Menengah"}` (fallback: `gm_max` when the forecast is missing) → zone `GT_HUJAN`.
- The card shows the BMKG text verbatim with `attribution_bmkg`, the MAGMA vulnerability zone with MAGMA attribution, and the note: `Bukan prakiraan gerakan tanah PVMBG`.

- [ ] **Step 1:** Fetch one live feed sample (`bmkg.go.id/alerts/nowcast/id`, ≤ 2 requests) into `data/fixtures/bmkg/`. If a real warning for Banyumas/Central Java exists, also save it for the Gladi scenario `hujan_banyumas.yaml`. **Never fabricate one.**
- [ ] **Step 2: Failing tests:**
  - `test_parse_nowcast_fixture`
  - `test_match_by_area_name`
  - `test_only_tinggi_menengah_targeted`
  - `test_bmkg_card_has_both_attributions_and_disclaimer`
- [ ] **Step 3:** FAIL → implement → PASS → commit `feat: BMKG heavy-rain trigger for landslide-prone villages`.

### Task 18 (P1): ntfy with the "Diterima" button

**Files:**
- Create: `backend/app/channels/ntfy.py`; modify `dispatch_outbox` to also publish; `deploy/ntfy/server.yml` (`auth-default-access: deny-all`, write user for the backend, anonymous read on `rs_*`)
- Test: `backend/tests/channels/test_ntfy.py`

**Interfaces:**
- `publish(contact, delivery, card, event, ack_token_raw, is_drill) -> None`: POST to `{ntfy_url}/{contact.ntfy_topic}` with headers `Title`, `Tags`, `Click: {public_base_url}/d/<petugas token>` and `Actions: http, Diterima, {public_base_url}/api/ack/{ack_token_raw}?a=1, method=POST, clear=true`. The body includes `attribution_sms`.
- Topic = `rs_` + `secrets.token_hex(16)`.

- [ ] **Step 1: Failing tests** (respx):
  - `test_publish_headers_and_action_url`
  - `test_drill_title_has_latihan`
  - `test_ntfy_failure_does_not_block_sms_or_pwa`
- [ ] **Step 2:** FAIL → implement → PASS.
- [ ] **Step 3 👤:** Verify with the ntfy Android app (F-Droid) subscribed to a demo topic: tapping "Diterima" turns the village green. Commit `feat: ntfy push with one-tap acknowledgement`.

### Task 19 (P1): Earthquake trigger, sister villages, TOA, report, glossary

**Files:**
- Modify: `worker/jobs.py` (earthquake → targeting GEMPA → deliveries; GEMPA card ×4 in `gunungapi.yaml` or a new `gempa.yaml`)
- Create: `data/desa/bersaudara.yaml` (only pairs with a source URL), `frontend/src/routes/Toa.tsx`, `routes/Report.tsx`, `data/glossary.yaml` (official level definitions, quoted with the source)
- Test: `backend/tests/domain/test_toa.py`, `test_report.py`

**Interfaces:**
- `toa_script(event, card, desa_nama, fetched_at) -> str`: opens with `Perhatian, perhatian.`, states the official status verbatim, reads `rekomendasi_asli` verbatim, then the local actions, and closes with the attribution sentence.
- `GET /api/toa/{alert_id}` (staff token or BPBD).
- `event_report(session, event_id) -> {timeline: [...], reached_pct, median_ack_s, p90_ack_s, escalations, help}`. The print stylesheet is A4.

- [ ] **Step 1: Failing tests:**
  - `test_toa_contains_verbatim_status_and_rekomendasi_and_attribution`
  - `test_report_metrics_median_p90`
  - `test_bersaudara_pairs_have_source_url`
- [ ] **Step 2:** FAIL → implement → PASS → commit `feat: TOA script, post-event report, sister villages, glossary`.

### Task 20 (P1): App icon, mascot, polish

Use skills: **frontend-design**, **baseline-ui**, **fixing-accessibility**. Optional tool: FigCraft/VectorCraft *if* it's available as an MCP in the session. Otherwise hand-write SVG.

**Files:**
- Create: `frontend/public/icon.svg` (squircle, one bold colour, a geometric "rantai" (chain link) + signal motif; inspired by the SDYMOON style, **not copied**), `frontend/public/mascot.svg` (a friendly kentongan character, used only on PublicHome/About/empty states), PWA PNG sizes 192/512 (generated with a script)

- [ ] **Step 1:** Draw the SVGs. Verify: they render at 32 px and 512 px; contrast ≥ 3:1 against the background; the mascot doesn't appear on `/d/*` or dashboard alert views (e2e `no mascot on alert screens`).
- [ ] **Step 2:** Run the fixing-accessibility audit (keyboard, focus, labels, contrast ≥ 4.5:1 for text). Fix the findings. Commit `feat: brand icon, mascot, accessibility pass`.

### Task 21: Security audit

- [ ] **Step 1:** Run `uv run pip-audit`, `npm audit --omit=dev`, `gitleaks detect --source . --log-opts="--all"` (install the gitleaks binary, MIT), `uv run ruff check .`, `npx eslint .` and `npx tsc --noEmit`. Expected: no high/critical findings and no leaks.
- [ ] **Step 2:** Fix or justify each finding. Save the outputs to `docs/SECURITY.md` (with the date and tool versions). Commit `docs: security scan results`.

### Task 22: Documentation

**Files:**
- Create/complete: `README.md`, `docs/COMPONENTS.md`, `docs/AI_DISCLOSURE.md`, `docs/DEMO.md`; `NOTICE` (T1)

- [ ] **Step 1:** README sections (rule 6.3):
  - name + description
  - the problem (with sources)
  - main features and how it works (architecture diagram from spec §5)
  - **how the MAGMA API is used** (endpoint table + limits + caching)
  - technology
  - install (Windows + Linux, replay mode)
  - usage (`juri` account: credentials in the submission document only)
  - repo link
  - compliance 8.x
  - limitations
- [ ] **Step 2:** `COMPONENTS.md` generated from `uv pip list --format json` + `npm ls --all --json` (name, version, source, licence) plus the data and infrastructure rows from spec §12. Verify: no unknown licences.
- [ ] **Step 3:** `AI_DISCLOSURE.md`: Claude (Anthropic) via Claude Code, what it was used for (design, code, tests, docs), and the statement that the team is responsible for and can explain every line.
- [ ] **Step 4:** Commit `docs: README, components, AI disclosure`.

### Task 23: 👤 Teammate trial + code walkthrough

- [ ] **Step 1:** Send teammates the live URL + the `juri` account + checklist `docs/DEMO.md#uji-teman`:
  - open the public page on a phone
  - run Gladi Merapi
  - confirm as staff
  - reply "9" in the SMS simulator
  - check that attribution is everywhere
  - try going offline in the PWA
- [ ] **Step 2:** Collect findings → fix the P0 bugs only → redeploy → rerun T16.
- [ ] **Step 3:** Checkpoint: every checklist item marked OK by at least one teammate.
- [ ] **Step 4 (20:00–20:45):** A short session explaining the architecture and the main files (client, ingest, targeting, delivery, escalation, API security, PWA) to the team. Required because finalists must be able to explain the code.

### Task 24: 👤 Demo video (2–3 minutes)

- [ ] **Step 1:** Follow the storyboard in spec §15. Record with Playwright `video: "on"` on the live URL; frame the phone with device-frames.
- [ ] **Step 2:** The team lead narrates. Export MP4 ≤ 3 min. Verify: every scene shows attribution, and the drill scenes show LATIHAN.

### Task 25: 👤 Package and submit

- [ ] **Step 1:** `git archive` → ZIP (without `.env`, `*.db` or `data/raw`). Run gitleaks again on the ZIP contents. Verify: unzip into an empty folder → `run_local.ps1` works in replay mode.
- [ ] **Step 2:** Submit the source ZIP/repo link, live URL, video, README/docs, components + licences, security scan, and AI disclosure. Save a screenshot of the confirmation.

**✅ CHECKPOINT DAY 3. Run the list under "Checkpoint Day 3" and report each line with its output.**
