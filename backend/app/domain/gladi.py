"""Gladi (drill) mode: replay REAL MAGMA records, unchanged, labelled as exercise (spec §10).

Each drill run is isolated by drill_run_id, runs on a sped-up clock, stops after 30 minutes and is
purged after 24 hours.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from sqlmodel import Session, delete, select

from app.clock import as_utc
from app.domain.ingest import MONTHS_FULL, emit
from app.domain.pipeline import Pipeline
from app.magma.parsers import (
    parse_ground_movement,
    parse_status_date,
    parse_var,
    parse_ven,
    parse_volcano_list,
)
from app.models import (
    Alert,
    Delivery,
    DeliveryLog,
    Desa,
    DesaProfile,
    DrillRun,
    EventsSeq,
    HazardEvent,
    SmsInbox,
    SmsOutbox,
)
from app.paths import DRILLS, FIXTURES

CLOCK_FACTOR = 30.0  # 1 drill minute = 2 real seconds
AUTO_STOP = timedelta(minutes=30)
PURGE_AFTER = timedelta(hours=24)


@dataclass
class Scenario:
    id: str
    judul: str
    steps: list[dict[str, Any]]
    deskripsi: str = ""
    tags: list[str] = field(default_factory=list)


def load_scenarios(directory: Path = DRILLS) -> dict[str, Scenario]:
    scenarios = {}
    for path in sorted(Path(directory).glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        scenarios[raw["id"]] = Scenario(id=raw["id"], judul=raw["judul"], steps=raw["steps"],
                                        deskripsi=raw.get("deskripsi", ""))
    return scenarios


def _load(fixtures: Path, name: str) -> Any:
    return json.loads((fixtures / name).read_text(encoding="utf-8"))


def _build_events(session: Session, step: dict[str, Any], run_id: int, now: datetime,
                  fixtures: Path, pipeline: Pipeline | None = None) -> list[HazardEvent]:
    kind = step["kind"]
    replay = {"replay": True, "replayed_at": now.isoformat()}
    if kind == "VOLCANO_LEVEL":
        refs = parse_volcano_list(_load(fixtures, step["list_fixture"]))
        entry = parse_status_date(_load(fixtures, step["status_fixture"]), refs)[step["volcano_code"]]
        var = None
        if step.get("var_fixture") and (fixtures / step["var_fixture"]).exists():
            var = parse_var(_load(fixtures, step["var_fixture"]))
        return [HazardEvent(
            kind=kind, source_ref=f"{entry.code}:{entry.level}:{entry.since.isoformat()}", volcano_code=entry.code,
            level=entry.level, status_text=entry.status_text, title=f"Gunung {entry.name}: {entry.status_text}",
            rekomendasi_asli=var.rekomendasi if var else None, published_at=var.published_at if var else None,
            fetched_at=now, drill_run_id=run_id,
            extra=json.dumps({**replay, "status_since": entry.since.isoformat(), "fixture": step["status_fixture"]}),
        )]
    if kind == "VEN":
        ven = parse_ven(_load(fixtures, step["fixture"]))
        return [HazardEvent(kind=kind, source_ref=ven.id, volcano_code=ven.code, level=step.get("level"),
                            status_text=ven.tingkat_aktivitas, title=f"Erupsi Gunung {ven.name}",
                            rekomendasi_asli=ven.rekomendasi, published_at=ven.published_at, fetched_at=now,
                            drill_run_id=run_id, extra=json.dumps({**replay, "fixture": step["fixture"]}))]
    if kind == "GROUND_MOVEMENT":
        items = _load(fixtures, step["fixture"]).get("data", [])
        item = next(i for i in items if i["id"] == step["id"]) if step.get("id") else items[0]
        gm = parse_ground_movement(item)
        return [HazardEvent(kind=kind, source_ref=gm.id, title=gm.judul, rekomendasi_asli=gm.rekomendasi,
                            published_at=gm.published_at, fetched_at=now, lat=gm.lat, lng=gm.lng, url=gm.url,
                            drill_run_id=run_id, extra=json.dumps({**replay, "fixture": step["fixture"]}))]
    if kind == "GM_FORECAST":
        rows = session.exec(select(DesaProfile).join(Desa, Desa.kode == DesaProfile.kode)
                            .where(Desa.area == "banyumas")).all()
        forecasts = [json.loads(r.gm_forecast) for r in rows if r.gm_forecast]
        if not forecasts:
            return []
        month = forecasts[0]["month"]
        year, mon = (int(x) for x in month.split("-"))
        label = f"Prakiraan gerakan tanah {MONTHS_FULL[mon - 1]} {year}"
        return [HazardEvent(kind=kind, source_ref=f"prakiraan_{year}_{mon}", title=label, status_text=label,
                            fetched_at=now, drill_run_id=run_id,
                            extra=json.dumps({**replay, "layer": forecasts[0].get("layer"), "month": month}))]
    if kind == "BMKG_RAIN":
        from app.channels.bmkg import match_kecamatan, parse_cap_alert

        alert = parse_cap_alert((fixtures.parent / "bmkg" / step["bmkg_fixture"]).read_bytes())
        kecamatan = match_kecamatan(alert, pipeline.index) if pipeline else set()
        return [HazardEvent(kind=kind, source_ref=alert.identifier, title=alert.headline, status_text=alert.event,
                            rekomendasi_asli=alert.description, published_at=alert.sent, fetched_at=now,
                            drill_run_id=run_id,
                            extra=json.dumps({**replay, "kecamatan": sorted(kecamatan), "source": "BMKG",
                                              "fixture": step["bmkg_fixture"]}))]
    raise ValueError(f"unknown step kind {kind}")


def _run_events(session: Session, run: DrillRun, events: list[HazardEvent], pipeline: Pipeline, now: datetime) -> None:
    for event in events:
        session.add(event)
        session.flush()
        emit(session, "event", {"id": event.id, "kind": event.kind, "title": event.title}, run.id, now)
        pipeline.process(session, event, now)
    session.commit()


def start_drill(session: Session, scenario: Scenario, pipeline: Pipeline, user_id: int | None, now: datetime,
                fixtures: Path = FIXTURES, clock_factor: float = CLOCK_FACTOR) -> DrillRun:
    run = DrillRun(scenario_id=scenario.id, started_by=user_id, started_at=now, clock_factor=clock_factor)
    session.add(run)
    session.flush()
    events: list[HazardEvent] = []
    for step in scenario.steps:
        events.extend(_build_events(session, step, run.id, now, fixtures, pipeline))
    _run_events(session, run, events, pipeline, now)
    return run


def from_event(session: Session, event_id: int, pipeline: Pipeline, user_id: int | None, now: datetime) -> DrillRun:
    real = session.get(HazardEvent, event_id)
    if real is None or real.drill_run_id:
        raise KeyError(event_id)
    run = DrillRun(scenario_id=f"event:{event_id}", started_by=user_id, started_at=now, clock_factor=CLOCK_FACTOR)
    session.add(run)
    session.flush()
    copy = HazardEvent(**{**real.model_dump(exclude={"id", "drill_run_id", "extra"}), "drill_run_id": run.id,
                          "fetched_at": real.fetched_at,
                          "extra": json.dumps({**json.loads(real.extra or "{}"), "replay": True,
                                               "replayed_at": now.isoformat(), "copied_from": event_id})})
    _run_events(session, run, [copy], pipeline, now)
    return run


def stop_drill(session: Session, run_id: int, now: datetime) -> None:
    run = session.get(DrillRun, run_id)
    if run is not None and run.ended_at is None:
        run.ended_at = now
        session.add(run)
        session.commit()


def drill_now(run: DrillRun, now: datetime) -> datetime:
    """Time on the drill clock (for display)."""
    started = as_utc(run.started_at)
    return started + (now - started) * run.clock_factor


def expire_drills(session: Session, now: datetime) -> None:
    for run in session.exec(select(DrillRun).where(DrillRun.purged == False)).all():
        started = as_utc(run.started_at)
        if run.ended_at is None and now - started >= AUTO_STOP:
            run.ended_at = now
            session.add(run)
        if now - started >= PURGE_AFTER:
            delivery_ids = list(session.exec(select(Delivery.id).where(Delivery.drill_run_id == run.id)).all())
            if delivery_ids:
                session.exec(delete(DeliveryLog).where(DeliveryLog.delivery_id.in_(delivery_ids)))
            for model in (Delivery, Alert, HazardEvent, EventsSeq, SmsOutbox, SmsInbox):
                session.exec(delete(model).where(model.drill_run_id == run.id))
            run.purged = True
            run.ended_at = run.ended_at or now
            session.add(run)
        session.commit()  # per run: purging one Gladi must not hold the write lock while the others are processed
    session.commit()
