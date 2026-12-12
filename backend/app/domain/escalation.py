"""Escalation when a village does not confirm (spec §6.6). State lives in Alert.escalation_level,
so a restarted worker continues where it stopped and never repeats a step."""

from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.channels.sms import sms_segments
from app.clock import as_utc
from app.domain.delivery import ACK_ROLES, RANK, _ref_code, clock_factor
from app.domain.ingest import emit
from app.models import Alert, CallLog, Contact, Delivery, SmsOutbox

STEPS = [timedelta(minutes=15), timedelta(minutes=30), timedelta(minutes=60)]  # T1, T2, T3


def _add_contact_delivery(session: Session, alert: Alert, role: str, card_id: str | None, now: datetime) -> None:
    for contact in session.exec(select(Contact).where(Contact.kode_desa == alert.kode_desa, Contact.role == role,
                                                      Contact.active == True)).all():
        session.add(Delivery(alert_id=alert.id, contact_id=contact.id, role=role, card_id=card_id, state="ANTRE",
                             ref_code=_ref_code(session, contact.id), created_at=now,
                             drill_run_id=alert.drill_run_id))
        session.flush()


def _resend(session: Session, deliveries: list[Delivery], now: datetime) -> None:
    for delivery in deliveries:
        if delivery.state != "TERKIRIM":
            continue
        last = session.exec(select(SmsOutbox).where(SmsOutbox.delivery_id == delivery.id)
                            .order_by(SmsOutbox.id.desc())).first()
        if last is not None:
            status = "SIM" if last.status == "SIM" else "ANTRE"  # resend through the same channel
            body = f"[ULANG] {last.body}"
            session.add(SmsOutbox(phone=last.phone, body=body, segments=sms_segments(body),
                                  status=status, delivery_id=delivery.id, drill_run_id=delivery.drill_run_id,
                                  created_at=now))


def escalation_tick(session: Session, now: datetime) -> int:
    performed = 0
    alerts = session.exec(select(Alert).where(Alert.escalation_level < len(STEPS))).all()
    reached_by_phone = set(session.exec(select(CallLog.alert_id).where(CallLog.outcome == "TERSAMBUNG")).all())
    for alert in alerts:
        if alert.id in reached_by_phone:
            continue
        deliveries = session.exec(select(Delivery).where(Delivery.alert_id == alert.id)).all()
        core = [d for d in deliveries if d.role in ("KADES", "RELAWAN", "NAKES", "TAKMIR")]
        sent = [as_utc(d.sent_at) for d in core if d.sent_at is not None]
        if not sent:  # demo-mode deliveries are never sent, so never escalated
            continue
        if any(d.role in ACK_ROLES and RANK.get(d.state, 0) >= RANK["DITERIMA"] for d in deliveries):
            continue
        elapsed = (now - min(sent)) * clock_factor(session, alert.drill_run_id)
        kades_card = next((d.card_id for d in core if d.role == "KADES"), None)
        before = performed
        while alert.escalation_level < len(STEPS) and elapsed >= STEPS[alert.escalation_level]:
            level = alert.escalation_level
            if level == 0:
                _resend(session, core, now)
                _add_contact_delivery(session, alert, "CADANGAN", kades_card, now)
            elif level == 1:
                _add_contact_delivery(session, alert, "CAMAT", kades_card, now)
                emit(session, "telepon", {"alert_id": alert.id, "kode": alert.kode_desa}, alert.drill_run_id, now)
            else:
                alert.tidak_terjangkau = True
            alert.escalation_level = level + 1
            emit(session, "escalation", {"alert_id": alert.id, "kode": alert.kode_desa, "level": level + 1},
                 alert.drill_run_id, now)
            performed += 1
        session.add(alert)
        if performed > before:
            # One short transaction per alert: a single commit at the end held SQLite's write lock for the whole
            # round (thousands of alerts across many Gladi), so logins and confirmations failed with "database is
            # locked". The level lives on the alert, so a restart between two alerts repeats nothing.
            session.commit()
    session.commit()
    return performed
