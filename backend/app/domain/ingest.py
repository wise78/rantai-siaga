"""Turn parsed MAGMA data into idempotent HazardEvent rows (spec §6.1, §6.3)."""

import json
import re
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.clock import as_utc
from app.magma.parsers import Earthquake, GroundMovement, StatusEntry, VarReport, Ven
from app.models import EventsSeq, HazardEvent, VolcanoStatus

CONSISTENCY_WAIT = timedelta(minutes=30)
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4}


def level_from_text(text: str | None) -> int | None:
    match = re.search(r"Level\s+(IV|III|II|I)\b", text or "")
    return ROMAN[match.group(1)] if match else None


def emit(session: Session, topic: str, payload: dict, drill_run_id: int = 0, at: datetime | None = None) -> None:
    session.add(EventsSeq(topic=topic, payload=json.dumps(payload, default=str), drill_run_id=drill_run_id,
                          at=at or datetime.now().astimezone()))


def _exists(session: Session, kind: str, source_ref: str, drill_run_id: int = 0) -> bool:
    stmt = select(HazardEvent.id).where(
        HazardEvent.kind == kind, HazardEvent.source_ref == source_ref, HazardEvent.drill_run_id == drill_run_id
    )
    return session.exec(stmt).first() is not None


def _add_event(session: Session, event: HazardEvent) -> HazardEvent | None:
    if _exists(session, event.kind, event.source_ref, event.drill_run_id):
        return None
    session.add(event)
    session.flush()
    emit(session, "event", {"id": event.id, "kind": event.kind, "title": event.title},
         event.drill_run_id, event.fetched_at)
    return event


def ingest_status(
    session: Session,
    statuses: dict[str, StatusEntry],
    var_by_code: dict[str, VarReport],
    now: datetime,
    watched: set[str] | None = None,
) -> list[HazardEvent]:
    created: list[HazardEvent] = []
    for code, entry in statuses.items():
        row = session.get(VolcanoStatus, code)
        if row is None:  # first time seen: baseline, no event
            session.add(VolcanoStatus(code=code, name=entry.name, level=entry.level,
                                      status_text=entry.status_text, since=entry.since.isoformat(),
                                      fetched_at=now, event_level=entry.level))
            continue
        row.level, row.status_text, row.since, row.fetched_at = (
            entry.level, entry.status_text, entry.since.isoformat(), now)
        if entry.level == row.event_level:
            row.pending_since, row.consistency_hold = None, False
            session.add(row)
            continue
        if watched is not None and code not in watched:
            row.event_level = entry.level
            session.add(row)
            continue
        var = var_by_code.get(code)
        agrees = var is not None and var.level == entry.level
        if row.pending_since is None:
            row.pending_since = now
        waited = now - as_utc(row.pending_since) >= CONSISTENCY_WAIT
        if not (agrees or waited):
            row.consistency_hold = True
            session.add(row)
            continue
        event = _add_event(session, HazardEvent(
            kind="VOLCANO_LEVEL",
            source_ref=f"{code}:{entry.level}:{entry.since.isoformat()}",
            volcano_code=code, level=entry.level, status_text=entry.status_text,
            title=f"Gunung {entry.name}: {entry.status_text}",
            rekomendasi_asli=var.rekomendasi if var else row.rekomendasi,
            published_at=var.published_at if (var and agrees) else None,
            fetched_at=now,
        ))
        row.event_level, row.pending_since, row.consistency_hold = entry.level, None, False
        session.add(row)
        if event:
            created.append(event)
    session.flush()
    return created


def record_var(session: Session, report: VarReport, now: datetime) -> None:
    row = session.get(VolcanoStatus, report.code)
    if row is None:
        return
    row.var_level, row.var_noticenumber = report.level, report.noticenumber
    row.var_published_at, row.var_fetched_at, row.rekomendasi = report.published_at, now, report.rekomendasi
    session.add(row)


EVENT_MAX_AGE = timedelta(hours=24)


def _too_old(published_at: datetime | None, now: datetime) -> bool:
    """Items already older than 24 h at first sight are history, not new events (first boot, resets)."""
    return published_at is not None and now - as_utc(published_at) > EVENT_MAX_AGE


def ingest_ven(session: Session, ven: Ven, now: datetime, drill_run_id: int = 0) -> HazardEvent | None:
    if not drill_run_id and _too_old(ven.published_at, now):
        return None
    return _add_event(session, HazardEvent(
        kind="VEN", source_ref=ven.id, volcano_code=ven.code, level=level_from_text(ven.tingkat_aktivitas),
        status_text=ven.tingkat_aktivitas, title=f"Erupsi Gunung {ven.name}",
        rekomendasi_asli=ven.rekomendasi, published_at=ven.published_at, fetched_at=now,
        extra=json.dumps({"deskripsi": ven.deskripsi}), drill_run_id=drill_run_id,
    ))


def ingest_ground_movement(
    session: Session, gm: GroundMovement, now: datetime, drill_run_id: int = 0
) -> HazardEvent | None:
    if not drill_run_id and _too_old(gm.published_at, now):
        return None
    return _add_event(session, HazardEvent(
        kind="GROUND_MOVEMENT", source_ref=gm.id, title=gm.judul, rekomendasi_asli=gm.rekomendasi,
        published_at=gm.published_at, fetched_at=now, lat=gm.lat, lng=gm.lng, url=gm.url,
        extra=json.dumps({"kabupaten": gm.kabupaten, "kecamatan": gm.kecamatan, "kelurahan": gm.kelurahan}),
        drill_run_id=drill_run_id,
    ))


def ingest_earthquake(session: Session, eq: Earthquake, now: datetime, drill_run_id: int = 0) -> HazardEvent | None:
    if not drill_run_id and _too_old(eq.published_at, now):
        return None
    return _add_event(session, HazardEvent(
        kind="EARTHQUAKE", source_ref=eq.id, title=eq.judul, rekomendasi_asli=eq.rekomendasi_html,
        published_at=eq.published_at, fetched_at=now, lat=eq.lat, lng=eq.lng,
        extra=json.dumps({"magnitude": eq.magnitude}), drill_run_id=drill_run_id,
    ))


MONTHS_FULL = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
               "Oktober", "November", "Desember"]


def ingest_forecast(
    session: Session, month: str, per_desa: dict[str, str | None], fetched_at: datetime, layer: str | None = None
) -> HazardEvent | None:
    """Store the monthly landslide forecast per village and create one GM_FORECAST event per month."""
    from app.models import DesaProfile

    year, mon = (int(x) for x in month.split("-"))
    layer = layer or f"pmbgi:prakiraan_{year}_{mon}"
    for kode, zona in per_desa.items():
        row = session.get(DesaProfile, kode)
        if row is None:
            continue
        row.gm_forecast = json.dumps({"month": month, "layer": layer, "zona_perki_max": zona,
                                      "fetched_at": fetched_at.isoformat(timespec="seconds")})
        session.add(row)
    label = f"Prakiraan gerakan tanah {MONTHS_FULL[mon - 1]} {year}"
    return _add_event(session, HazardEvent(
        kind="GM_FORECAST", source_ref=f"prakiraan_{year}_{mon}", title=label, status_text=label,
        fetched_at=fetched_at, extra=json.dumps({"layer": layer, "month": month}),
    ))


def ingest_bmkg(session: Session, alert, kecamatan: set[str], now: datetime, drill_run_id: int = 0,
                key: str | None = None) -> HazardEvent | None:
    """A BMKG warning that covers demo-area kecamatan. BMKG text is stored verbatim with BMKG attribution."""
    from app.models import BmkgWarning

    if key and session.get(BmkgWarning, key) is None:
        session.add(BmkgWarning(identifier=key, event=alert.event, severity=alert.severity,
                                areas=json.dumps(alert.areas), kecamatan=json.dumps(sorted(kecamatan)),
                                effective=alert.effective, expires=alert.expires, raw=alert.description,
                                fetched_at=now))
    if not kecamatan:
        return None
    return _add_event(session, HazardEvent(
        kind="BMKG_RAIN", source_ref=alert.identifier, title=alert.headline, status_text=alert.event,
        rekomendasi_asli=alert.description, published_at=alert.sent, fetched_at=now, drill_run_id=drill_run_id,
        extra=json.dumps({"kecamatan": sorted(kecamatan), "expires": alert.expires.isoformat() if alert.expires else None,
                          "source": "BMKG"}),
    ))
