from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session

from app.api.security import csrf_guard, get_db, mask_phone, require_drill_access, require_roles
from app.domain.calls import record_call
from app.domain.dashboard import desa_detail, event_report, health, overview
from app.domain.report import village_summary
from app.models import AdminUser, Alert, AuditLog, Contact, HazardEvent

router = APIRouter(prefix="/api/bpbd")
viewer = require_roles("admin", "bpbd", "demo")
admin_only = require_roles("admin")


@router.get("/overview")
def get_overview(request: Request, drill_run_id: int = 0, db: Session = Depends(get_db),
                 user: AdminUser = Depends(viewer)) -> dict:
    require_drill_access(db, user, drill_run_id)
    data = overview(db, drill_run_id, request.app.state.ctx.clock.now())
    if user.role == "demo":
        for row in data["phone_queue"]:
            for contact in row["contacts"]:
                contact["phone"] = mask_phone(contact["phone"])
    return data


@router.get("/desa/{kode}")
def get_desa(kode: str, request: Request, db: Session = Depends(get_db), user: AdminUser = Depends(viewer)) -> dict:
    ctx = request.app.state.ctx
    data = desa_detail(db, kode[:20], ctx.clock.now(), ctx.cards)
    if data is None:
        raise HTTPException(404, "Desa tidak ditemukan")
    return data


@router.get("/report/{event_id}")
def get_report(event_id: int, request: Request, db: Session = Depends(get_db),
               user: AdminUser = Depends(viewer)) -> dict:
    event = db.get(HazardEvent, event_id)
    if event is not None:
        require_drill_access(db, user, event.drill_run_id or 0)
    report = event_report(db, event_id)
    if report is None:
        raise HTTPException(404, "Kejadian tidak ditemukan")
    report["villages"] = village_summary(db, event_id, request.app.state.ctx.clock.now())
    return report


class CallIn(BaseModel):
    outcome: Literal["TERSAMBUNG", "TIDAK_DIANGKAT", "NOMOR_SALAH"]


@router.post("/alerts/{alert_id}/call", dependencies=[Depends(csrf_guard)])
def post_call(alert_id: int, body: CallIn, request: Request, db: Session = Depends(get_db),
              user: AdminUser = Depends(viewer)) -> dict:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(404, "Peringatan tidak ditemukan")
    require_drill_access(db, user, alert.drill_run_id)
    log = record_call(db, alert, body.outcome, user.username, request.app.state.ctx.clock.now())
    return {"id": log.id, "outcome": log.outcome}


@router.get("/health")
def get_health(request: Request, db: Session = Depends(get_db), user: AdminUser = Depends(viewer)) -> dict:
    ctx = request.app.state.ctx
    return health(db, ctx.settings, ctx.engine, ctx.clock.now())


admin_router = APIRouter(prefix="/api/admin", dependencies=[Depends(csrf_guard)])


@admin_router.post("/contacts/{contact_id}/revoke")
def revoke_contact(contact_id: int, request: Request, db: Session = Depends(get_db),
                   user: AdminUser = Depends(admin_only)) -> dict:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(404, "Kontak tidak ditemukan")
    contact.active = False
    db.add(contact)
    db.add(AuditLog(at=request.app.state.ctx.clock.now(), actor=user.username, action="revoke_contact",
                    target=str(contact_id)))
    db.commit()
    return {"ok": True}
