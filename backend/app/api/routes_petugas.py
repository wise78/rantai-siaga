from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlmodel import Session, select

from app.api.security import csrf_guard, current_petugas, get_db, hash_token, rate_limit
from app.domain.dashboard import petugas_view
from app.domain.delivery import apply_action
from app.domain.toa import toa_parts
from app.models import Alert, Contact, Delivery, Desa, HazardEvent

router = APIRouter()


class ActionIn(BaseModel):
    action: Literal[1, 2, 3, 9]


@router.get("/api/petugas/me")
def me(request: Request, contact: Contact = Depends(current_petugas), db: Session = Depends(get_db)) -> dict:
    ctx = request.app.state.ctx
    return petugas_view(db, contact, ctx.clock.now(), ctx.cards)


@router.post("/api/petugas/deliveries/{delivery_id}/action", dependencies=[Depends(csrf_guard)])
def act(delivery_id: int, body: ActionIn, request: Request, contact: Contact = Depends(current_petugas),
        db: Session = Depends(get_db)) -> dict:
    delivery = db.get(Delivery, delivery_id)
    if delivery is None or delivery.contact_id != contact.id:
        raise HTTPException(404, "Kartu tidak ditemukan")
    changed = apply_action(db, delivery, body.action, "pwa", request.app.state.ctx.clock.now())
    return {"id": delivery.id, "state": delivery.state, "help": delivery.help_at is not None, "changed": changed}


@router.post("/api/ack/{token}", dependencies=[Depends(rate_limit("ack", 30))])
def ack(token: str, request: Request, a: int = Query(1, ge=1, le=1), db: Session = Depends(get_db)) -> dict:
    if len(token) > 200:
        raise HTTPException(404, "Tidak ditemukan")
    delivery = db.exec(select(Delivery).where(Delivery.ack_token_hash == hash_token(token))).first()
    if delivery is None:
        raise HTTPException(404, "Tidak ditemukan")
    if delivery.ack_token_used:
        raise HTTPException(409, "Konfirmasi ini sudah dipakai")
    delivery.ack_token_used = True
    db.add(delivery)
    db.commit()
    apply_action(db, delivery, a, "ntfy", request.app.state.ctx.clock.now())
    return {"state": delivery.state}


@router.get("/api/petugas/deliveries/{delivery_id}/toa")
def toa(delivery_id: int, request: Request, contact: Contact = Depends(current_petugas),
        db: Session = Depends(get_db)) -> dict:
    delivery = db.get(Delivery, delivery_id)
    if delivery is None or delivery.contact_id != contact.id:
        raise HTTPException(404, "Kartu tidak ditemukan")
    alert = db.get(Alert, delivery.alert_id)
    event = db.get(HazardEvent, alert.event_id)
    desa = db.get(Desa, alert.kode_desa)
    card = next((c for c in request.app.state.ctx.cards.cards if c.id == delivery.card_id), None)
    parts = toa_parts(event, card, desa.nama if desa else alert.kode_desa, event.fetched_at,
                      desa.kecamatan if desa else None)
    text = "\n".join(line for part in parts for line in part["lines"])
    return {"text": text, "parts": parts, "is_drill": bool(delivery.drill_run_id)}
