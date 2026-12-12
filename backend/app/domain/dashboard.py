"""Read models for the BPBD dashboard, the public page and the staff PWA."""

import json
import math
import statistics
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from app.clock import as_utc
from app.config import Settings
from app.domain.attribution import attribution_bmkg, attribution_long
from app.domain.calls import calls_by_alert, phone_confirmed
from app.domain.cards import CardLibrary
from app.domain.delivery import ACK_ROLES, RANK, T2, clock_factor, village_status
from app.domain.staleness import is_stale
from app.domain.terbaru import terbaru
from app.magma.client import token_state
from app.models import (
    Alert,
    Contact,
    Delivery,
    Desa,
    DesaProfile,
    DrillRun,
    HazardEvent,
    PollJob,
    VolcanoStatus,
)

TZ_BY_CODE = {"MER": "WIB", "SLA": "WIB"}


def iso(value: datetime | None) -> str | None:
    return as_utc(value).isoformat() if value else None


def event_attribution(event: HazardEvent) -> str:
    """Rule 8.1 text for one event; drill events say their time is a replay, BMKG warnings name BMKG."""
    replayed = bool(event.drill_run_id)
    if event.kind == "BMKG_RAIN":
        return (f"{attribution_bmkg(event.published_at or event.fetched_at)} · Zona prakiraan gerakan tanah: "
                f"{attribution_long(None, event.fetched_at, replayed=replayed)}")
    return attribution_long(event.published_at, event.fetched_at, replayed=replayed)


def event_view(event: HazardEvent, now: datetime) -> dict[str, Any]:
    return {
        "id": event.id, "kind": event.kind, "title": event.title, "status_text": event.status_text,
        "level": event.level, "rekomendasi_asli": event.rekomendasi_asli, "published_at": iso(event.published_at),
        "fetched_at": iso(event.fetched_at), "url": event.url, "volcano_code": event.volcano_code,
        "is_drill": bool(event.drill_run_id), "drill_run_id": event.drill_run_id,
        "stale": is_stale("event", event.published_at or event.fetched_at, now) and not event.drill_run_id,
        "extra": json.loads(event.extra or "{}"), "attribution": event_attribution(event),
    }


def nearest_rank(values: list[float], p: float) -> int | None:
    """Nearest-rank percentile: the smallest value that covers p of the sample (so p90 is never below the median)."""
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(p * len(ordered)) - 1)])


def _ack_seconds(deliveries: list[Delivery]) -> float | None:
    sent = [as_utc(d.sent_at) for d in deliveries if d.sent_at]
    acks = [as_utc(d.ack_at) for d in deliveries if d.role in ACK_ROLES and d.ack_at]
    if not sent or not acks:
        return None
    return (min(acks) - min(sent)).total_seconds()


def overview(session: Session, drill_run_id: int, now: datetime) -> dict[str, Any]:
    factor = clock_factor(session, drill_run_id)
    alerts = session.exec(select(Alert).where(Alert.drill_run_id == drill_run_id)
                          .order_by(Alert.created_at.desc())).all()
    latest_by_desa: dict[str, Alert] = {}
    for alert in alerts:
        latest_by_desa.setdefault(alert.kode_desa, alert)
    villages, ack_times, phone_queue, help_queue = [], [], [], []
    reached = escalations = escalated = by_phone = 0
    calls = calls_by_alert(session, [a.id for a in latest_by_desa.values()])
    for kode, alert in latest_by_desa.items():
        deliveries = session.exec(select(Delivery).where(Delivery.alert_id == alert.id)).all()
        live = [d for d in deliveries if d.state != "SIAP_KIRIM_DEMO"]
        logs = calls.get(alert.id, [])
        by_call = phone_confirmed(logs)
        if not deliveries:
            status = "TANPA_KONTAK"  # an alert nobody was registered to receive: not "held by demo", not "unreached"
        else:
            status = village_status(live, now, T2 / factor, by_call) if live else "ABU"
        desa = session.get(Desa, kode)
        app_acked = any(d.role in ACK_ROLES and RANK.get(d.state, 0) >= RANK["DITERIMA"] for d in live)
        reached += status in ("HIJAU", "UNGU") and (app_acked or by_call)
        by_phone += by_call and not app_acked
        seconds = _ack_seconds(live)
        if seconds is not None:
            ack_times.append(seconds)
        escalations += alert.escalation_level
        escalated += alert.escalation_level >= 1
        row = {"kode": kode, "nama": desa.nama if desa else kode, "kecamatan": desa.kecamatan if desa else "",
               "zone": alert.zone, "status": status, "alert_id": alert.id, "event_id": alert.event_id,
               "escalation_level": alert.escalation_level, "tidak_terjangkau": alert.tidak_terjangkau,
               "demo_hold": bool(deliveries) and not live, "no_contact": not deliveries, "phone_confirmed": by_call, "call_count": len(logs),
               "last_call": {"outcome": logs[-1].outcome, "at": iso(logs[-1].at)} if logs else None}
        villages.append(row)
        if alert.escalation_level >= 2 and status not in ("HIJAU", "UNGU"):
            phones = session.exec(select(Contact).where(Contact.kode_desa == kode,
                                                        Contact.role.in_(("KADES", "CADANGAN", "CAMAT")))).all()
            phone_queue.append({**row, "contacts": [{"role": c.role, "nama": c.nama, "phone": c.phone} for c in phones]})
        for d in live:
            if d.help_at:
                help_queue.append({**row, "role": d.role, "at": iso(d.help_at)})
    targeted = len([v for v in villages if not v["demo_hold"] and not v["no_contact"]])
    events = session.exec(select(HazardEvent).where(HazardEvent.drill_run_id == drill_run_id)
                          .order_by(HazardEvent.fetched_at.desc())).all()
    event_ids = {a.event_id for a in alerts}
    return {
        "drill_run_id": drill_run_id, "clock_factor": factor,
        "kpi": {
            "villages_targeted": targeted, "reached_villages": reached,
            "reached_pct": round(100 * reached / targeted) if targeted else 0,
            "median_ack_s": round(statistics.median(ack_times)) if ack_times else None,
            "p90_ack_s": nearest_rank(ack_times, 0.9), "acked_villages": len(ack_times),
            "escalations": escalations, "escalated_villages": escalated, "phone_confirmed": by_phone,
            "help_requests": len(help_queue),
        },
        "villages": villages, "phone_queue": phone_queue, "help_queue": help_queue,
        "events": [event_view(e, now) for e in events if e.id in event_ids][:20],
    }


def desa_detail(session: Session, kode: str, now: datetime, cards: CardLibrary) -> dict[str, Any] | None:
    desa = session.get(Desa, kode)
    if desa is None:
        return None
    profile = session.get(DesaProfile, kode)
    alerts = session.exec(select(Alert).where(Alert.kode_desa == kode).order_by(Alert.created_at.desc())).all()
    alert_ids = [a.id for a in alerts[:5]]
    deliveries = session.exec(select(Delivery).where(Delivery.alert_id.in_(alert_ids))).all() if alert_ids else []
    by_card = {c.id: c for c in cards.cards}
    return {
        "desa": desa.model_dump(),
        "profile": {
            "krb": json.loads(profile.krb) if profile else {}, "gm_max": profile.gm_max if profile else None,
            "eq_class": profile.eq_class if profile else None,
            "gm_forecast": json.loads(profile.gm_forecast) if profile and profile.gm_forecast else None,
            "fetched_at": iso(profile.fetched_at) if profile else None,
        },
        "alerts": [{"id": a.id, "zone": a.zone, "reason": a.reason, "created_at": iso(a.created_at),
                    "escalation_level": a.escalation_level, "drill_run_id": a.drill_run_id} for a in alerts[:5]],
        "deliveries": [{"id": d.id, "alert_id": d.alert_id, "role": d.role, "state": d.state, "ref_code": d.ref_code,
                        "sent_at": iso(d.sent_at), "ack_at": iso(d.ack_at), "help_at": iso(d.help_at),
                        "card": by_card[d.card_id].judul if d.card_id in by_card else None} for d in deliveries],
    }


def health(session: Session, settings: Settings, engine: Engine, now: datetime) -> dict[str, Any]:
    jobs = session.exec(select(PollJob)).all()
    recent_ok = any(j.last_ok_at and now - as_utc(j.last_ok_at) <= timedelta(minutes=15) for j in jobs)
    return {
        "db": "ok", "last_poll_ok": recent_ok, "token": token_state(settings, engine),
        "jobs": [{"name": j.name, "last_ok_at": iso(j.last_ok_at), "last_error": j.last_error,
                  "next_run_at": iso(j.next_run_at)} for j in sorted(jobs, key=lambda j: j.name)],
    }


def public_status(session: Session, settings: Settings, engine: Engine, now: datetime) -> dict[str, Any]:
    state = token_state(settings, engine)
    replay = settings.magma_mode == "replay"  # recorded data must never look current (rule 8.4)
    volcanoes = []
    for code in settings.watched_volcanoes:
        row = session.get(VolcanoStatus, code)
        if row is None:
            continue
        tz = TZ_BY_CODE.get(code, "WIB")
        volcanoes.append({
            "code": code, "name": row.name, "level": row.level, "status_text": row.status_text,
            "since": row.since, "fetched_at": iso(row.fetched_at),
            "stale": replay or is_stale("status", row.fetched_at, now),
            "consistency_hold": row.consistency_hold, "rekomendasi": row.rekomendasi,
            "rekomendasi_stale": bool(row.rekomendasi) and (
                replay or row.var_published_at is None or is_stale("var", row.var_published_at, now, row.level)),
            "var_published_at": iso(row.var_published_at),
            "attribution": attribution_long(row.var_published_at, row.fetched_at, tz),
        })
    forecast_counts: dict[str, int] = {}
    month = None
    for profile in session.exec(select(DesaProfile).join(Desa, Desa.kode == DesaProfile.kode)
                                .where(Desa.area == "banyumas")).all():
        forecast = json.loads(profile.gm_forecast) if profile.gm_forecast else {}
        month = forecast.get("month", month)
        zona = forecast.get("zona_perki_max") or "Tidak ada data"
        forecast_counts[zona] = forecast_counts.get(zona, 0) + 1
    any_stale = any(v["stale"] for v in volcanoes)
    return {
        "volcanoes": volcanoes,
        "banyumas": {"forecast_month": month, "forecast_counts": forecast_counts},
        "credentials_expired": not replay and state != "active" and any_stale,
        "replay": replay,
        "terbaru": terbaru(session, replay, now),
        "glossary": _glossary(),
        "disclaimer": "Aplikasi ini bukan kanal peringatan resmi PVMBG.",
    }


def petugas_view(session: Session, contact: Contact, now: datetime, cards: CardLibrary) -> dict[str, Any]:
    desa = session.get(Desa, contact.kode_desa)
    deliveries = session.exec(select(Delivery).where(Delivery.contact_id == contact.id)
                              .order_by(Delivery.created_at.desc(), Delivery.id.desc()).limit(200)).all()
    drills = {r.id: r for r in session.exec(select(DrillRun).where(
        DrillRun.id.in_({d.drill_run_id for d in deliveries if d.drill_run_id}))).all()} if deliveries else {}
    running = [r.id for r in drills.values() if r.ended_at is None]
    newest_drill = max(running) if running else None
    ended_drills = {r.id for r in drills.values() if r.ended_at is not None}
    by_card = {c.id: c for c in cards.cards}
    items = []
    for d in deliveries:
        if d.drill_run_id and d.drill_run_id != newest_drill:
            continue  # a finished drill is not a task, and an older running drill is replaced by the newest one
        alert = session.get(Alert, d.alert_id)
        event = session.get(HazardEvent, alert.event_id) if alert else None
        if event is None:
            continue
        if len(items) >= 20:
            break
        card = by_card.get(d.card_id or "")
        drill = drills.get(d.drill_run_id) if d.drill_run_id else None
        items.append({
            "id": d.id, "state": d.state, "ref_code": d.ref_code, "role": d.role, "help": d.help_at is not None,
            "created_at": iso(d.created_at), "sent_at": iso(d.sent_at), "is_drill": bool(d.drill_run_id),
            "drill_run_id": d.drill_run_id, "drill_active": bool(drill and drill.ended_at is None),
            "alert": {"zone": alert.zone, "reason": alert.reason},
            "event": event_view(event, now),
            "card": {"id": card.id, "judul": card.judul, "aksi": list(card.aksi),
                     "sumber_panduan": card.sumber_panduan} if card else None,
            "attribution": event_attribution(event),
        })
    return {
        "contact": {"id": contact.id, "nama": contact.nama, "role": contact.role, "is_simulated": contact.is_simulated},
        "desa": {"kode": desa.kode, "nama": desa.nama, "kecamatan": desa.kecamatan} if desa else None,
        "deliveries": items,
        "ended_drills": len({d.drill_run_id for d in deliveries} & ended_drills),
    }


def event_report(session: Session, event_id: int) -> dict[str, Any] | None:
    """Post-event report: the warning chain with times, per village, plus metrics."""
    from app.models import DeliveryLog

    event = session.get(HazardEvent, event_id)
    if event is None:
        return None
    timeline: list[dict[str, Any]] = []
    if event.published_at:
        timeline.append({"at": iso(event.published_at), "what": f"MAGMA/BMKG menerbitkan: {event.title}"})
    fetched = "Data rekaman diputar ulang untuk latihan" if event.drill_run_id else "MAGMA diambil oleh Rantai Siaga"
    timeline.append({"at": iso(event.fetched_at), "what": f"{fetched}: {event.title}"})
    alerts = session.exec(select(Alert).where(Alert.event_id == event_id)).all()
    ack_times, reached, demo_held, no_contact, by_phone = [], 0, 0, 0, 0
    for alert in alerts:
        desa = session.get(Desa, alert.kode_desa)
        name = desa.nama if desa else alert.kode_desa
        timeline.append({"at": iso(alert.created_at), "what": f"Desa {name} ditetapkan ({alert.zone})"})
        deliveries = session.exec(select(Delivery).where(Delivery.alert_id == alert.id)).all()
        if not deliveries:
            no_contact += 1  # nobody registered to receive the card: not reached, but not a failed delivery either
        elif all(d.state == "SIAP_KIRIM_DEMO" for d in deliveries):
            demo_held += 1  # demo mode: nothing was sent, so it cannot count as unreached
        for d in deliveries:
            for log in session.exec(select(DeliveryLog).where(DeliveryLog.delivery_id == d.id)).all():
                label = {"TERKIRIM": "kartu terkirim", "DITERIMA": "Diterima", "DIKERJAKAN": "Sedang dikerjakan",
                         "SELESAI": "Selesai", "BUTUH_BANTUAN": "Butuh bantuan"}.get(log.to_state, log.to_state)
                timeline.append({"at": iso(log.at), "what": f"{name} · {d.role.lower()}: {label} ({log.via})"})
        seconds = _ack_seconds(deliveries)
        logs = calls_by_alert(session, [alert.id]).get(alert.id, [])
        for log in logs:
            result = {"TERSAMBUNG": "tersambung, desa sudah bertindak", "TIDAK_DIANGKAT": "tidak diangkat",
                      "NOMOR_SALAH": "nomor tidak aktif atau salah"}[log.outcome]
            timeline.append({"at": iso(log.at), "what": f"Telepon BPBD ke desa {name}: {result}"})
        if seconds is not None:
            ack_times.append(seconds)
        if seconds is not None or phone_confirmed(logs):
            reached += 1
        by_phone += phone_confirmed(logs) and seconds is None
    timeline.sort(key=lambda t: t["at"] or "")
    villages = len(alerts) - demo_held - no_contact
    return {
        "clock_factor": clock_factor(session, event.drill_run_id or 0),
        "event": {"id": event.id, "title": event.title, "status_text": event.status_text, "kind": event.kind,
                  "is_drill": bool(event.drill_run_id), "attribution": event_attribution(event)},
        "metrics": {
            "villages": villages, "reached_pct": round(100 * reached / villages) if villages else 0,
            "median_ack_s": round(statistics.median(ack_times)) if ack_times else None,
            "p90_ack_s": nearest_rank(ack_times, 0.9), "acked_villages": len(ack_times),
            "phone_confirmed": by_phone, "escalations": sum(a.escalation_level for a in alerts),
            "escalated_villages": sum(1 for a in alerts if a.escalation_level >= 1),
            "unreachable": sum(1 for a in alerts if a.tidak_terjangkau), "demo_held": demo_held,
            "no_contact": no_contact,
        },
        "timeline": timeline,
    }


def _glossary() -> dict[str, Any]:
    import yaml

    from app.paths import DATA

    path = DATA / "glossary.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
