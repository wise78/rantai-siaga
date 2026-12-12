"""Alerts per village, deliveries per contact, the confirmation state machine (spec §6.5, §6.6)."""

import secrets
import string
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.channels.sms import format_sms, sms_segments
from app.clock import as_utc
from app.domain.cards import CardLibrary
from app.domain.ingest import emit
from app.domain.targeting import Target
from app.models import Alert, Contact, Delivery, DeliveryLog, Desa, DrillRun, HazardEvent, SmsOutbox

CORE_ROLES = ("KADES", "RELAWAN", "NAKES", "TAKMIR")
ACK_ROLES = ("KADES", "RELAWAN")
RANK = {"ANTRE": 0, "SIAP_KIRIM_DEMO": 1, "TERKIRIM": 1, "DITERIMA": 2, "DIKERJAKAN": 3, "SELESAI": 4}
ACTION_STATE = {1: "DITERIMA", 2: "DIKERJAKAN", 3: "SELESAI"}
T1 = timedelta(minutes=15)
T2 = timedelta(minutes=30)
HAZARD_BY_KIND = {"VOLCANO_LEVEL": "volcano", "VEN": "volcano", "GROUND_MOVEMENT": "ground_movement",
                  "GM_FORECAST": "ground_movement", "BMKG_RAIN": "ground_movement", "EARTHQUAKE": "earthquake"}
REF_ALPHABET = string.ascii_uppercase + string.digits


def card_key(event: HazardEvent, zone: str) -> tuple[str, int | None]:
    hazard = HAZARD_BY_KIND.get(event.kind, event.kind.lower())
    return hazard, (event.level if hazard == "volcano" else None)


def _ref_code(session: Session, contact_id: int) -> str:
    used = set(session.exec(select(Delivery.ref_code).where(Delivery.contact_id == contact_id)).all())
    while True:
        code = "".join(secrets.choice(REF_ALPHABET) for _ in range(3))
        if code not in used:
            return code


def create_alerts_and_deliveries(
    session: Session, event: HazardEvent, targets: list[Target], cards: CardLibrary, now: datetime,
    delivery_mode: str = "demo",
) -> list[Alert]:
    drill = event.drill_run_id or 0
    state = "SIAP_KIRIM_DEMO" if (delivery_mode == "demo" and drill == 0) else "ANTRE"
    hazard, level = card_key(event, "")
    alerts: list[Alert] = []
    for target in targets:
        alert = Alert(event_id=event.id, kode_desa=target.kode, zone=target.zone, reason=target.reason,
                      created_at=now, drill_run_id=drill)
        session.add(alert)
        session.flush()
        contacts = session.exec(select(Contact).where(
            Contact.kode_desa == target.kode, Contact.active == True, Contact.role.in_(CORE_ROLES))).all()
        for contact in contacts:
            try:
                card_id = cards.select(hazard, level, target.zone, contact.role).id
            except KeyError:
                card_id = None
            session.add(Delivery(alert_id=alert.id, contact_id=contact.id, role=contact.role, card_id=card_id,
                                 state=state, ref_code=_ref_code(session, contact.id), created_at=now,
                                 drill_run_id=drill))
            session.flush()
        alerts.append(alert)
        emit(session, "alert", {"alert_id": alert.id, "kode": target.kode, "zone": target.zone}, drill, now)
    session.commit()
    return alerts


def clock_factor(session: Session, drill_run_id: int) -> float:
    if not drill_run_id:
        return 1.0
    run = session.get(DrillRun, drill_run_id)
    return run.clock_factor if run else 1.0


def dispatch_outbox(session: Session, now: datetime, cards: CardLibrary, sms_status: str = "SIM",
                    ntfy=None, drill_run_id: int | None = None, defer_pushes: list | None = None) -> int:
    """Send queued deliveries; with drill_run_id, only that drill's (the real queue stays with the worker).

    defer_pushes: pushes are prepared into this list instead of sent, so an HTTP request can return at once and
    send them afterwards (ntfy.send_all). Without it they are sent here, after the commit.
    """
    stmt = select(Delivery).where(Delivery.state == "ANTRE")
    if drill_run_id is not None:
        stmt = stmt.where(Delivery.drill_run_id == drill_run_id)
    queued = session.exec(stmt).all()
    by_id = {c.id: c for c in cards.cards}
    pushes, jobs = [], []
    for delivery in queued:
        alert = session.get(Alert, delivery.alert_id)
        event = session.get(HazardEvent, alert.event_id)
        contact = session.get(Contact, delivery.contact_id)
        desa = session.get(Desa, alert.kode_desa)
        factor = clock_factor(session, delivery.drill_run_id)
        delivery.state, delivery.sent_at = "TERKIRIM", now
        delivery.next_escalation_at = now + T1 / factor
        body = format_sms(delivery, by_id.get(delivery.card_id or ""), event, desa.nama if desa else alert.kode_desa,
                          event.fetched_at, is_drill=bool(delivery.drill_run_id))
        status = "SIM" if contact.is_simulated else sms_status  # synthetic people never get a real SMS
        session.add(SmsOutbox(phone=contact.phone, body=body, segments=sms_segments(body), status=status,
                              delivery_id=delivery.id, drill_run_id=delivery.drill_run_id, created_at=now))
        if ntfy is not None:
            from app.api.security import hash_token, new_token

            raw = new_token()
            delivery.ack_token_hash = hash_token(raw)
            card = by_id.get(delivery.card_id or "")
            if hasattr(ntfy, "prepare"):
                job = ntfy.prepare(contact, card, event, raw, bool(delivery.drill_run_id))
                if job is not None:
                    jobs.append(job)
            else:
                pushes.append((contact, delivery, card, event, raw))
        session.add(DeliveryLog(delivery_id=delivery.id, from_state="ANTRE", to_state="TERKIRIM", via="dispatch",
                                at=now))
        emit(session, "delivery", {"delivery_id": delivery.id, "kode": alert.kode_desa, "state": "TERKIRIM"},
             delivery.drill_run_id, now)
    session.commit()
    if defer_pushes is not None:
        defer_pushes.extend(jobs)
    elif jobs:  # network only after the write lock is released
        ntfy.send_all(jobs)
    for contact, delivery, card, event, raw in pushes:  # publishers without prepare(): one by one
        ntfy.publish(contact, delivery, card, event, raw, is_drill=bool(delivery.drill_run_id))
    return len(queued)


def apply_action(session: Session, delivery: Delivery, action: int, via: str, now: datetime) -> bool:
    if delivery.state == "SIAP_KIRIM_DEMO":  # held in demo mode: nothing was sent, nothing can be confirmed
        return False
    alert = session.get(Alert, delivery.alert_id)
    if action == 9:
        if delivery.help_at is not None:
            return False
        delivery.help_at = now
        to_state = delivery.state
    else:
        to_state = ACTION_STATE[action]
        if RANK[to_state] <= RANK.get(delivery.state, 0):
            return False
        if to_state in ("DITERIMA", "DIKERJAKAN", "SELESAI") and delivery.ack_at is None:
            delivery.ack_at = now
        if to_state in ("DIKERJAKAN", "SELESAI") and delivery.progress_at is None and to_state == "DIKERJAKAN":
            delivery.progress_at = now
        if to_state == "SELESAI":
            delivery.done_at = now
    from_state = delivery.state
    delivery.state = to_state
    delivery.next_escalation_at = None if to_state != from_state else delivery.next_escalation_at
    session.add(delivery)
    session.add(DeliveryLog(delivery_id=delivery.id, from_state=from_state,
                            to_state="BUTUH_BANTUAN" if action == 9 else to_state, via=via, at=now))
    emit(session, "delivery", {"delivery_id": delivery.id, "kode": alert.kode_desa if alert else None,
                               "state": delivery.state, "help": delivery.help_at is not None},
         delivery.drill_run_id, now)
    session.commit()
    return True


def village_status(deliveries: list[Delivery], now: datetime, t2: timedelta = T2, phone_confirmed: bool = False) -> str:
    if not deliveries:
        return "ABU"
    if any(d.help_at is not None for d in deliveries):
        return "UNGU"
    if phone_confirmed:  # BPBD reached the village by phone and it is acting on the card
        return "HIJAU"
    if any(d.role in ACK_ROLES and RANK.get(d.state, 0) >= RANK["DITERIMA"] for d in deliveries):
        return "HIJAU"
    sent = [as_utc(d.sent_at) for d in deliveries if d.sent_at is not None]
    if sent and now - min(sent) >= t2:
        return "MERAH"
    return "KUNING"
