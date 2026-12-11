"""One function per MAGMA poller (spec §6.1 table). Each is idempotent."""

import asyncio
import json
import logging
from datetime import timedelta

from sqlmodel import select

from app.config import Settings
from app.db import session as open_session
from app.domain.geo import GM_ORDER, sample_points
from app.domain.ingest import (
    ingest_earthquake,
    ingest_forecast,
    ingest_ground_movement,
    ingest_status,
    ingest_ven,
    record_var,
)
from app.magma.parsers import (
    normalise_name,
    parse_cap_feed,
    parse_earthquake,
    parse_ground_movement,
    parse_status_date,
    parse_var,
    parse_ven,
    parse_volcano_list,
)
from app.magma.wms import feature_info, forecast_layer
from app.models import Desa, DesaProfile, HazardEvent
from app.worker.runner import JobFn, WorkerContext

log = logging.getLogger(__name__)


async def job_volcano_list(ctx: WorkerContext) -> None:
    result = await ctx.client.get("/api/v2/volcano/list")
    ctx.refs = parse_volcano_list(result.payload)


async def _ensure_refs(ctx: WorkerContext) -> None:
    if not ctx.refs:
        await job_volcano_list(ctx)


async def job_volcano_status(ctx: WorkerContext) -> None:
    await _ensure_refs(ctx)
    result = await ctx.client.get("/api/v2/volcano/list/status-date")
    statuses = parse_status_date(result.payload, ctx.refs)
    with open_session(ctx.engine) as s:
        events = ingest_status(s, statuses, ctx.var_cache, result.fetched_at, set(ctx.settings.watched_volcanoes))
        ctx.handle_events(s, list(events))
        s.commit()


def make_var_job(code: str) -> JobFn:
    async def job_var(ctx: WorkerContext) -> None:
        result = await ctx.client.get(f"/api/v2/volcano/var/{code}")
        report = parse_var(result.payload)
        ctx.var_cache[code] = report
        with open_session(ctx.engine) as s:
            record_var(s, report, result.fetched_at)
            s.commit()

    return job_var


async def job_cap_feed(ctx: WorkerContext) -> None:
    await _ensure_refs(ctx)
    result = await ctx.client.get("/api/public/cap/feed", auth=False)
    raw = result.raw if isinstance(result.raw, bytes) else str(result.payload).encode()
    watched = {normalise_name(ctx.refs[c].name): c for c in ctx.settings.watched_volcanoes if c in ctx.refs}
    for entry in parse_cap_feed(raw):
        if entry.kind != "ven" or normalise_name(entry.volcano_name) not in watched:
            continue
        with open_session(ctx.engine) as s:
            known = s.exec(select(HazardEvent.id).where(
                HazardEvent.kind == "VEN", HazardEvent.source_ref == entry.ref,
                HazardEvent.drill_run_id == 0)).first()
        if known:
            continue
        detail = await ctx.client.get(f"/api/v2/volcano/ven/{entry.ref}")
        with open_session(ctx.engine) as s:
            ctx.handle_events(s, [ingest_ven(s, parse_ven(detail.payload), detail.fetched_at)])
            s.commit()


async def job_earthquake(ctx: WorkerContext) -> None:
    result = await ctx.client.get("/api/v2/earthquake-tsunami/latest")
    with open_session(ctx.engine) as s:
        ctx.handle_events(s, [ingest_earthquake(s, parse_earthquake(result.payload["data"]), result.fetched_at)])
        s.commit()


async def job_ground_movement(ctx: WorkerContext) -> None:
    # The list carries coordinates; the /latest detail does not (ledger ruling, Task 4).
    result = await ctx.client.get("/api/v2/ground-movement")
    with open_session(ctx.engine) as s:
        events = [ingest_ground_movement(s, parse_ground_movement(item), result.fetched_at)
                  for item in result.payload.get("data", [])]
        ctx.handle_events(s, events)
        s.commit()


async def job_rektek(ctx: WorkerContext) -> None:
    await ctx.client.get("/api/v2/geohazard-dashboard/rektek")  # stored as a snapshot for the info panel


async def job_gm_forecast(ctx: WorkerContext) -> None:
    """Monthly landslide forecast per Banyumas village (MAGMA WMS). Fetches only when the month changes."""
    now = ctx.clock.now()
    wib = now + timedelta(hours=7)
    month = f"{wib.year}-{wib.month:02d}"
    with open_session(ctx.engine) as s:
        rows = s.exec(select(DesaProfile).join(Desa, Desa.kode == DesaProfile.kode)
                      .where(Desa.area == "banyumas")).all()
        current = [r for r in rows if r.gm_forecast and json.loads(r.gm_forecast).get("month") == month]
        if rows and len(current) == len(rows):
            ctx.handle_events(s, [ingest_forecast(s, month, {}, now)])
            s.commit()
            return
    if not rows or ctx.index is None:
        return
    layer = forecast_layer(wib.date())
    per_desa: dict[str, str | None] = {}
    for row in rows:
        feature = ctx.index.features.get(row.kode)
        if feature is None:
            continue
        best: str | None = None
        for lat, lng in sample_points(feature["geometry"], row.kode, None, interior=2):
            for props in await feature_info(ctx.client, layer, lat, lng):
                zona = props.get("zona_perki")
                if zona in GM_ORDER and (best is None or GM_ORDER.index(zona) > GM_ORDER.index(best)):
                    best = zona
            await asyncio.sleep(ctx.wms_delay_s)
        per_desa[row.kode] = best
    with open_session(ctx.engine) as s:
        if all(v is None for v in per_desa.values()):  # layer not published yet: keep last month, mark stale
            for row in rows:
                if row.gm_forecast:
                    forecast = json.loads(row.gm_forecast)
                    forecast["stale"] = True
                    row.gm_forecast = json.dumps(forecast)
                    s.add(row)
            s.commit()
            return
        ctx.handle_events(s, [ingest_forecast(s, month, per_desa, now, layer)])
        s.commit()


async def job_bmkg_nowcast(ctx: WorkerContext) -> None:
    """BMKG heavy-rain warnings for Central Java; only active warnings covering Banyumas kecamatan count."""
    from pathlib import Path

    import httpx

    from app.channels.bmkg import FEED_URL, match_kecamatan, parse_cap_alert, parse_nowcast_feed
    from app.domain.ingest import ingest_bmkg
    from app.models import BmkgWarning
    from app.paths import DATA

    if ctx.index is None:
        return
    now = ctx.clock.now()
    replay = ctx.settings.magma_mode == "replay"
    fixtures = DATA / "fixtures" / "bmkg"
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "RantaiSiaga/0.1"}) as http:
        if replay:
            feed = (fixtures / "nowcast_feed.xml").read_bytes()
        else:
            resp = await http.get(FEED_URL)
            resp.raise_for_status()  # an error page must fail the job visibly, not parse as "no warnings"
            feed = resp.content
        for item in parse_nowcast_feed(feed):
            if "Jawa Tengah" not in item.title:
                continue
            key = Path(item.link).stem
            with open_session(ctx.engine) as s:
                if s.get(BmkgWarning, key) is not None:
                    continue
            local = fixtures / Path(item.link).name
            if replay and not local.exists():
                continue
            try:  # one expired or broken alert link must not stop the other warnings
                if replay:
                    raw = local.read_bytes()
                else:
                    resp = await http.get(item.link)
                    resp.raise_for_status()
                    raw = resp.content
                alert = parse_cap_alert(raw)
            except (httpx.HTTPError, AttributeError, ValueError, SyntaxError) as exc:
                log.warning("BMKG alert %s skipped: %s", key, type(exc).__name__)
                continue
            active = alert.expires is None or alert.expires > now
            kecamatan = match_kecamatan(alert, ctx.index) if active else set()
            with open_session(ctx.engine) as s:
                ctx.handle_events(s, [ingest_bmkg(s, alert, kecamatan, now, key=key)])
                s.commit()


def default_jobs(settings: Settings) -> dict[str, tuple[int, JobFn]]:
    jobs: dict[str, tuple[int, JobFn]] = {
        "cap_feed": (60, job_cap_feed),
        "volcano_status": (300, job_volcano_status),
        "earthquake": (600, job_earthquake),
        "ground_movement": (600, job_ground_movement),
        "rektek": (1800, job_rektek),
        "volcano_list": (86400, job_volcano_list),
        "gm_forecast": (86400, job_gm_forecast),
        "bmkg_nowcast": (300, job_bmkg_nowcast),
    }
    for code in settings.watched_volcanoes:
        jobs[f"var_{code}"] = (900, make_var_job(code))
    return jobs
