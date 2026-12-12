import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.api.security import csrf_guard, get_db, rate_limit, require_drill_access, require_roles
from app.channels.sms import handle_inbound_sms
from app.domain.dashboard import iso
from app.models import AdminUser, Contact, Desa, SmsInbox, SmsOutbox

router = APIRouter()
viewer = require_roles("admin", "bpbd", "demo")


class InboundIn(BaseModel):
    phone: str = Field(min_length=3, max_length=20)
    text: str = Field(max_length=320)


class SimReplyIn(InboundIn):
    drill_run_id: int = 0


def gateway_auth(request: Request) -> None:
    expected = request.app.state.ctx.settings.sms_gateway_token
    if expected is None:
        raise HTTPException(503, "SMS gateway tidak dikonfigurasi")
    header = request.headers.get("authorization", "")
    supplied = header[7:] if header.lower().startswith("bearer ") else ""
    if not supplied or not secrets.compare_digest(supplied, expected.get_secret_value()):
        raise HTTPException(401, "Token gateway tidak valid")


gateway = [Depends(gateway_auth), Depends(rate_limit("gateway", 60))]


@router.get("/api/sms-gateway/outbox", dependencies=gateway)
def outbox(request: Request, db: Session = Depends(get_db)) -> list[dict]:
    now = request.app.state.ctx.clock.now()
    rows = db.exec(select(SmsOutbox).where(SmsOutbox.status == "ANTRE").order_by(SmsOutbox.id).limit(20)).all()
    for row in rows:
        row.status, row.sent_at = "TERKIRIM", now
        db.add(row)
    db.commit()
    return [{"id": r.id, "phone": r.phone, "body": r.body} for r in rows]


@router.post("/api/sms-gateway/inbox", dependencies=gateway)
def inbox(body: InboundIn, request: Request, db: Session = Depends(get_db)) -> dict:
    now = request.app.state.ctx.clock.now()
    return {"result": handle_inbound_sms(db, body.phone, body.text, now, drill_run_id=0, sms_status="ANTRE")}


@router.get("/api/sim/sms")
def sim_list(drill_run_id: int = 0, db: Session = Depends(get_db),
             user: AdminUser = Depends(viewer)) -> dict:
    if user.role == "demo" and drill_run_id <= 0:
        raise HTTPException(403, "Akun demo hanya untuk Gladi")
    require_drill_access(db, user, drill_run_id)
    out = db.exec(select(SmsOutbox).where(SmsOutbox.drill_run_id == drill_run_id).order_by(SmsOutbox.id)).all()
    inn = db.exec(select(SmsInbox).where(SmsInbox.drill_run_id == drill_run_id).order_by(SmsInbox.id)).all()
    phones = {r.phone for r in out}
    people = {}
    for contact in db.exec(select(Contact).where(Contact.phone.in_(phones))).all() if phones else []:
        desa = db.get(Desa, contact.kode_desa)
        people[contact.phone] = {"desa": desa.nama if desa else contact.kode_desa,
                                 "kecamatan": desa.kecamatan if desa else "", "role": contact.role}
    return {
        "people": people,
        "outbox": [{"id": r.id, "phone": r.phone, "body": r.body, "segments": r.segments, "status": r.status,
                    "at": iso(r.created_at)} for r in out],
        "inbox": [{"id": r.id, "phone": r.phone, "body": r.body, "result": r.result, "at": iso(r.received_at)}
                  for r in inn],
    }


@router.post("/api/sim/sms/reply", dependencies=[Depends(csrf_guard)])
def sim_reply(body: SimReplyIn, request: Request, db: Session = Depends(get_db),
              user: AdminUser = Depends(viewer)) -> dict:
    if user.role == "demo" and body.drill_run_id <= 0:
        raise HTTPException(403, "Akun demo hanya untuk Gladi")
    require_drill_access(db, user, body.drill_run_id)
    now = request.app.state.ctx.clock.now()
    result = handle_inbound_sms(db, body.phone, body.text, now, drill_run_id=body.drill_run_id)
    return {"result": result}
