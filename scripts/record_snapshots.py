"""Record real MAGMA responses once, into data/fixtures/magma (used by replay mode and Gladi).

Run ONCE on the team lead's laptop, live mode, credentials in .env:
    uv run python scripts/record_snapshots.py

- Logs in at most once (the client's persisted guard enforces 1 login / 61 min).
- If a fresh token was obtained, prints it (only to an interactive terminal) so it can be copied
  into MAGMA_TOKEN in the laptop and VPS .env files: one login serves both.
- Refuses to run if .env is tracked by git.
- About 20 /api/v2 requests in total.
"""

import asyncio
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.clock import SystemClock
from app.config import Settings
from app.db import init_db, session
from app.magma.client import MagmaClient, MagmaUnavailable
from app.magma.replay import fixture_slug
from app.models import AuthState

OUT = ROOT / "data" / "fixtures" / "magma"


def env_is_tracked() -> bool:
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", ".env"], check=False, cwd=ROOT, capture_output=True, text=True
    )
    return result.returncode == 0


async def fetch(client: MagmaClient, path: str, params: dict | None = None, auth: bool = True):
    params = {k: str(v) for k, v in (params or {}).items()}
    try:
        result = await client.get(path, params or None, auth=auth)
    except MagmaUnavailable as exc:
        print(f"  SKIP {path} {params}: {exc}")
        return None
    ext = ".json" if isinstance(result.payload, (dict, list)) else ".xml"
    target = OUT / f"{fixture_slug(path, params)}{ext}"
    target.write_bytes(result.raw)
    print(f"  ok   {target.name} ({len(result.raw)} bytes)")
    return result.payload


def find_id(rows, needle: str) -> str | None:
    for row in rows or []:
        if row.get("name", "").upper() == needle:
            return row["id"]
    return None


async def main() -> None:
    if env_is_tracked():
        sys.exit("STOP: .env is tracked by git. Untrack it first (git rm --cached .env).")
    settings = Settings()
    if settings.magma_mode != "live":
        sys.exit("Set MAGMA_MODE=live in .env to record real snapshots.")
    OUT.mkdir(parents=True, exist_ok=True)
    engine = init_db(str(ROOT / settings.db_path))
    client = MagmaClient(settings, engine, SystemClock())
    had_token_before = client.token_state() == "active"
    today = date.today().isoformat()

    print("Recording MAGMA snapshots ...")
    await fetch(client, "/api/v2/volcano/list")
    await fetch(client, "/api/v2/volcano/list/status-date")
    for code in settings.watched_volcanoes:
        await fetch(client, f"/api/v2/volcano/var/{code}")
        await fetch(client, "/api/v2/volcano/ven/filter",
                    {"code": code, "start_date": "2025-01-01", "end_date": today})
    await fetch(client, "/api/v2/volcano/ven/latest")
    await fetch(client, "/api/v2/volcano/ven", {"page": 1})
    await fetch(client, "/api/v2/ground-movement/latest")
    await fetch(client, "/api/v2/ground-movement", {"page": 1})
    provinces = await fetch(client, "/api/v2/area/provinces")
    jateng = find_id((provinces or {}).get("data"), "JAWA TENGAH")
    if jateng:
        cities = await fetch(client, f"/api/v2/area/provinces/{jateng}/cities")
        banyumas = find_id((cities or {}).get("data"), "KABUPATEN BANYUMAS")
        print(f"  Jawa Tengah id={jateng}, Banyumas city_id={banyumas}")
        if banyumas:
            await fetch(client, "/api/v2/ground-movement/filter",
                        {"start_date": "2020-01-01", "end_date": today, "search": "",
                         "province_id": jateng, "city_id": banyumas, "page": 1})
        await fetch(client, "/api/v2/ground-movement/filter",
                    {"start_date": "2024-01-01", "end_date": today, "search": "",
                     "province_id": jateng, "city_id": "", "page": 1})
    await fetch(client, "/api/v2/earthquake-tsunami/latest")
    await fetch(client, "/api/v2/earthquake-tsunami", {"page": 1})
    await fetch(client, "/api/v2/geohazard-dashboard/rektek")
    await fetch(client, "/api/v2/home/esdm")
    await fetch(client, "/api/public/cap/feed", auth=False)
    await client.aclose()

    with session(engine) as s:
        state = s.get(AuthState, 1)
    fresh = state is not None and state.token and not had_token_before
    if fresh and sys.stdout.isatty():
        print("\nToken baru diperoleh. Salin ke MAGMA_TOKEN di .env laptop dan VPS:")
        print(state.token)
    elif fresh:
        print("\nToken baru tersimpan di database lokal (tidak dicetak karena output bukan terminal).")
    print(f"\nRequests today (local counter): {state.requests_today if state else 0}")


if __name__ == "__main__":
    asyncio.run(main())
