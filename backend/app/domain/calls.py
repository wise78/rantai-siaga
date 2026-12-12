"""Phone calls from BPBD to villages that did not answer the card: the outcome closes (or keeps open) the chain."""

from datetime import datetime

from sqlmodel import Session, select

from app.domain.ingest import emit
from app.models import Alert, CallLog

OUTCOMES = ("TERSAMBUNG", "TIDAK_DIANGKAT", "NOMOR_SALAH")
CONNECTED = "TERSAMBUNG"


def record_call(session: Session, alert: Alert, outcome: str, by_user: str, now: datetime) -> CallLog:
    if outcome not in OUTCOMES:
        raise ValueError(outcome)
    log = CallLog(alert_id=alert.id, kode_desa=alert.kode_desa, outcome=outcome, by_user=by_user, at=now,
                  drill_run_id=alert.drill_run_id)
    session.add(log)
    emit(session, "call", {"alert_id": alert.id, "kode": alert.kode_desa, "outcome": outcome},
         alert.drill_run_id, now)
    session.commit()
    return log


def calls_by_alert(session: Session, alert_ids: list[int]) -> dict[int, list[CallLog]]:
    grouped: dict[int, list[CallLog]] = {}
    if not alert_ids:
        return grouped
    for log in session.exec(select(CallLog).where(CallLog.alert_id.in_(alert_ids)).order_by(CallLog.at, CallLog.id)):
        grouped.setdefault(log.alert_id, []).append(log)
    return grouped


def phone_confirmed(logs: list[CallLog]) -> bool:
    return any(log.outcome == CONNECTED for log in logs)
