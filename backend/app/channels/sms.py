"""SMS text format, reply parser and inbound handling (spec §6.5). Simulator and real gateway share it."""

import math
import re
import unicodedata
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.domain.attribution import attribution_sms
from app.domain.cards import Card
from app.models import Contact, Delivery, HazardEvent, SmsInbox, SmsOutbox

REPLY_RE = re.compile(r"^\s*([1239])(?:\s+([A-Za-z0-9]{3}))?\s*$")
USAGE_TEXT = ("[RANTAI SIAGA] Format balasan: 1=terima 2=proses 3=selesai 9=bantuan, "
              "boleh ditambah kode ref, contoh: 1 K7Q")
USAGE_COOLDOWN = timedelta(minutes=10)
OPEN_STATES = ("ANTRE", "TERKIRIM", "DITERIMA", "DIKERJAKAN")


def to_ascii(text: str) -> str:
    text = text.replace("—", "-").replace("–", "-").replace("·", "-")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def sms_segments(text: str) -> int:
    return 1 if len(text) <= 160 else math.ceil(len(text) / 153)


def event_summary(event: HazardEvent) -> str:
    if event.kind in ("VOLCANO_LEVEL", "VEN") and event.title:
        name = event.title.split(":")[0].replace("Gunung ", "G.").replace("Erupsi ", "Erupsi ")
        return f"{name} {event.status_text or ''}".strip()
    return (event.status_text or event.title or event.kind)[:60]


def format_sms(delivery: Delivery, card: Card | None, event: HazardEvent, desa_nama: str,
               fetched_at: datetime, is_drill: bool) -> str:
    action = card.sms_ringkas if card else "Buka kartu aksi di aplikasi"
    parts = [
        ("[LATIHAN] " if is_drill else "") + f"[RANTAI SIAGA] {event_summary(event)}.",
        f"Desa {desa_nama}-{delivery.role}: {action}.",
        f"Balas 1=terima 2=proses 3=selesai 9=bantuan (ref {delivery.ref_code}).",
        attribution_sms(fetched_at, source="BMKG" if event.kind == "BMKG_RAIN" else "MAGMA"),
    ]
    return to_ascii(" ".join(parts))


def parse_reply(text: str) -> tuple[int, str | None] | None:
    match = REPLY_RE.match(text or "")
    if not match:
        return None
    return int(match.group(1)), (match.group(2).upper() if match.group(2) else None)


def _send_usage(session: Session, phone: str, now: datetime, drill_run_id: int = 0, status: str = "SIM") -> bool:
    recent = session.exec(select(SmsOutbox).where(SmsOutbox.phone == phone, SmsOutbox.body == USAGE_TEXT)
                          .order_by(SmsOutbox.created_at.desc())).first()
    if recent is not None:
        created = recent.created_at if recent.created_at.tzinfo else recent.created_at.replace(tzinfo=now.tzinfo)
        if now - created < USAGE_COOLDOWN:
            return False
    session.add(SmsOutbox(phone=phone, body=USAGE_TEXT, segments=sms_segments(USAGE_TEXT), created_at=now,
                          drill_run_id=drill_run_id, status=status))
    return True


def handle_inbound_sms(session: Session, phone: str, text: str, now: datetime,
                       drill_run_id: int | None = None, sms_status: str = "SIM") -> str:
    from app.domain.delivery import apply_action

    inbox = SmsInbox(phone=phone, body=text[:320], received_at=now, drill_run_id=drill_run_id or 0)
    session.add(inbox)
    contact = session.exec(select(Contact).where(Contact.phone == phone, Contact.active == True)).first()
    if contact is None:
        inbox.result = "ignored"
        session.commit()
        return "ignored"
    parsed = parse_reply(text)
    if parsed is None:
        status = "SIM" if contact.is_simulated else sms_status
        inbox.result = "usage_sent" if _send_usage(session, phone, now, drill_run_id or 0, status) else "ignored"
        session.commit()
        return inbox.result
    action, ref = parsed
    stmt = select(Delivery).where(Delivery.contact_id == contact.id, Delivery.state.in_(OPEN_STATES))
    if drill_run_id is not None:
        stmt = stmt.where(Delivery.drill_run_id == drill_run_id)
    open_deliveries = session.exec(stmt.order_by(Delivery.created_at.desc(), Delivery.id.desc())).all()
    target = None
    if ref:  # a known ref always means that delivery, even if it is already closed (duplicate replies)
        known = select(Delivery).where(Delivery.contact_id == contact.id, Delivery.ref_code == ref)
        if drill_run_id is not None:
            known = known.where(Delivery.drill_run_id == drill_run_id)
        target = session.exec(known.order_by(Delivery.id.desc())).first()
    target = target or (open_deliveries[0] if open_deliveries else None)
    if target is None:
        inbox.result = "ignored"
        session.commit()
        return "ignored"
    inbox.drill_run_id = target.drill_run_id
    changed = apply_action(session, target, action, "sms", now)
    inbox.result = "applied" if changed else "ignored"
    session.commit()
    return inbox.result
