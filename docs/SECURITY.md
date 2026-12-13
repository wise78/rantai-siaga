# Security

Security counts for 7 of the 20 points in "Fungsionalitas dan kualitas implementasi teknis". This page lists the
controls in the code and the results of the dependency and secret scans (Ketentuan Teknis §7.2).

## Controls

| Area | Control | Where |
|---|---|---|
| MAGMA credentials | Secret Key and token only in `.env` (server side), never in code, repo, logs or the browser; `.env.example` committed | `backend/app/config.py` (SecretStr), `magma/client.py` (log redaction filter) |
| MAGMA usage limits | Login at most once per 61 min (persisted guard), local cap 50 req/min and 4,000/day, `Retry-After` honoured on 429, no polling below 60 s, cache of every response | `backend/app/magma/client.py`, `worker/runner.py` |
| BPBD accounts | argon2id passwords; lockout after 5 failures for 15 min; session JWT (HS256, 8 h) in an httpOnly, Secure, SameSite=Strict cookie | `backend/app/api/security.py`, `routes_auth.py` |
| CSRF | Every state-changing request needs `X-Requested-With: rantai` and a same-origin `Origin` | `security.csrf_guard` |
| Village staff | Access by personal link (token stored only as SHA-256, revocable); a token only sees its own deliveries; one-time ack tokens for push buttons | `security.current_petugas`, `routes_petugas.py` |
| Roles | `admin`, `bpbd`, `demo` (judges): demo cannot change contacts or templates, cannot see real SMS, sees masked phone numbers, can only stop its own drills | `routes_bpbd.py`, `routes_sms.py`, `routes_gladi.py` |
| Rate limiting | Login 10/min/IP (+ per-account lockout), ack 30/min, SMS gateway 60/min, public 120/min | `security.RateLimiter` |
| Input validation | Pydantic models with lengths, strict SMS reply regex, no file uploads at all | routes, `channels/sms.py` |
| XML | External XML (MAGMA CAP, BMKG CAP) parsed with `defusedxml` (no XXE / entity expansion) | `magma/parsers.py`, `channels/bmkg.py` |
| Synthetic data | Demo contacts are flagged `is_simulated` and never receive a real SMS, even with the gateway on | `domain/delivery.py` |
| HTTP | HTTPS (Caddy + Let's Encrypt), HSTS, CSP (`default-src 'self'`), nosniff, frame-ancestors none, Referrer-Policy, Permissions-Policy; API responses `no-store` | `deploy/Caddyfile`, `api/main.py` |
| Server | SSH keys only, ufw 22/80/443, app user without login shell, systemd hardening (`NoNewPrivileges`, `ProtectSystem=strict`), DB file mode 600, daily backup | `deploy/setup_vps.sh`, `deploy/systemd/` |

## Scan results (re-run 2026-12-13 on the published copy; same results as 2026-12-11)

| Tool | Scope | Result |
|---|---|---|
| `pip-audit` (pip-audit 2.10.1) | Python runtime + dev dependencies (`uv.lock`) | **No known vulnerabilities found** |
| `npm audit --omit=dev` | Frontend runtime dependencies | **found 0 vulnerabilities** |
| `npm audit` (incl. dev) | Build tooling | 4 moderate: `glob` / `minimatch` ReDoS via `workbox-build` ← `vite-plugin-pwa`. Build-time only, patterns are our own constants, nothing reaches the shipped bundle. The suggested "fix" is a downgrade of vite-plugin-pwa, so it is not applied. |
| Secret scan, 2026-12-13 | Published git history and tracked files, searched for every real credential value of the deployment (MAGMA app id, secret key and token, JWT secret, admin and judge passwords, gateway token) | **0 occurrences** |
| `gitleaks git` 8.30.1 (2026-12-11) | Whole git history (all commits) | **no leaks found** (one false positive suppressed in `.gitleaksignore`: a dummy gateway token in `backend/tests/api/conftest.py`) |
| `gitleaks dir` 8.30.1 | Working tree | Only hits inside `.venv` (third-party package test data) and the same test fixture |
| `ruff check` | Python | All checks passed |
| `tsc --noEmit`, `oxlint` | TypeScript | Type check clean; 2 oxlint style warnings (React ref/effect patterns), no errors |

## Reporting

Vulnerabilities in MAGMA or PVMBG systems found by accident are reported privately to the committee within
24 hours (Ketentuan Teknis §6). Nothing was probed beyond the documented endpoints.
