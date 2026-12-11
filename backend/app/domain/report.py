"""Per-village summary for the post-event report: when the card went out, when someone first confirmed."""

from datetime import datetime
from typing import Any

from sqlmodel import Session, select

from app.clock import as_utc
from app.domain.delivery import ACK_ROLES, T2, clock_factor, village_status
from app.models import Alert, Delivery, Desa


def _iso(value: datetime | None) -> str | None:
    return as_utc(value).isoformat() if value else None


def village_summary(session: Session, event_id: int, now: datetime) -> list[dict[str, Any]]:
    rows = []
    for alert in session.exec(select(Alert).where(Alert.event_id == event_id)).all():
        deliveries = [d for d in session.exec(select(Delivery).where(Delivery.alert_id == alert.id)).all()
                      if d.state != "SIAP_KIRIM_DEMO"]
        if not deliveries:
            continue  # demo mode: nothing was sent, counted separately as demo_held
        desa = session.get(Desa, alert.kode_desa)
        sent = [d.sent_at for d in deliveries if d.sent_at]
        acks = [d.ack_at for d in deliveries if d.role in ACK_ROLES and d.ack_at]
        factor = clock_factor(session, alert.drill_run_id)
        rows.append({
            "kode": alert.kode_desa, "nama": desa.nama if desa else alert.kode_desa,
            "kecamatan": desa.kecamatan if desa else "", "zone": alert.zone,
            "first_sent_at": _iso(min(sent, key=as_utc)) if sent else None,
            "first_ack_at": _iso(min(acks, key=as_utc)) if acks else None,
            "status": village_status(deliveries, now, T2 / factor),
            "help": any(d.help_at for d in deliveries),
            "escalation_level": alert.escalation_level, "tidak_terjangkau": alert.tidak_terjangkau,
        })
    order = {"MERAH": 0, "UNGU": 1, "KUNING": 2, "HIJAU": 3, "ABU": 4}
    return sorted(rows, key=lambda r: (order.get(r["status"], 9), r["nama"]))
