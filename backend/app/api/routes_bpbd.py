from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints
from sqlmodel import Session, select

from app.api.security import csrf_guard, get_db, mask_phone, rate_limit, require_drill_access, require_roles
from app.domain.calls import record_call
from app.domain.dashboard import desa_detail, event_report, health, overview
from app.domain.petugas import RegistrationError, register_contact, relink_contact
from app.domain.report import village_summary
from app.models import AdminUser, Alert, AuditLog, Contact, Desa, HazardEvent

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


def _ntfy_server(request: Request) -> str | None:
    """Where staff subscribe, or None when push is switched off (then there is nothing to show)."""
    settings = request.app.state.ctx.settings
    return f"{settings.public_base_url.rstrip('/')}/ntfy" if settings.ntfy_url else None


@router.get("/petugas")
def list_petugas(request: Request, db: Session = Depends(get_db), user: AdminUser = Depends(viewer)) -> list[dict]:
    """The registered (real) people, newest first. Judges see masked numbers; only admins see push topics."""
    people = db.exec(select(Contact).where(Contact.is_simulated == False).order_by(Contact.id.desc()).limit(500)).all()
    ntfy = _ntfy_server(request)
    rows = []
    for c in people:
        desa = db.get(Desa, c.kode_desa)
        row = {"id": c.id, "kode_desa": c.kode_desa, "desa": desa.nama if desa else c.kode_desa,
               "kecamatan": desa.kecamatan if desa else "", "role": c.role, "nama": c.nama,
               "phone": mask_phone(c.phone) if user.role == "demo" else c.phone, "active": c.active}
        if user.role == "admin":
            row["ntfy_topic"] = c.ntfy_topic
            row["ntfy_server"] = ntfy
        rows.append(row)
    return rows


admin_router = APIRouter(prefix="/api/admin", dependencies=[Depends(csrf_guard)])


class RegisterIn(BaseModel):
    kode_desa: str = Field(pattern=r"^\d{2}\.\d{2}\.\d{2}\.\d{4}$")
    role: Literal["KADES", "RELAWAN", "NAKES", "TAKMIR", "CADANGAN", "CAMAT"]
    nama: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    phone: str = Field(max_length=30)


@admin_router.post("/petugas", dependencies=[Depends(rate_limit("petugas", 30))])
def register_petugas(body: RegisterIn, request: Request, db: Session = Depends(get_db),
                     user: AdminUser = Depends(admin_only)) -> dict:
    ctx = request.app.state.ctx
    try:
        contact, raw = register_contact(db, body.kode_desa, body.role, body.nama, body.phone)
    except RegistrationError as err:
        raise HTTPException(err.status, err.message) from err
    db.add(AuditLog(at=ctx.clock.now(), actor=user.username, action="register_contact", target=str(contact.id)))
    db.commit()
    desa = db.get(Desa, contact.kode_desa)
    server = _ntfy_server(request)
    ntfy = {"server": server, "topic": contact.ntfy_topic} if server else None
    return {"petugas": {"id": contact.id, "kode_desa": contact.kode_desa, "desa": desa.nama if desa else "",
                        "role": contact.role, "nama": contact.nama, "phone": contact.phone, "active": True},
            "link": f"/d/{raw}", "ntfy": ntfy}


@admin_router.post("/contacts/{contact_id}/relink")
def relink(contact_id: int, request: Request, db: Session = Depends(get_db),
           user: AdminUser = Depends(admin_only)) -> dict:
    contact = db.get(Contact, contact_id)
    if contact is None or contact.is_simulated or not contact.active:
        raise HTTPException(404, "Petugas tidak ditemukan")
    raw = relink_contact(db, contact)
    db.add(AuditLog(at=request.app.state.ctx.clock.now(), actor=user.username, action="relink_contact",
                    target=str(contact_id)))
    db.commit()
    return {"link": f"/d/{raw}"}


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
