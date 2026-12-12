from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.api.security import csrf_guard, get_db, mask_phone, petugas_token, require_roles
from app.domain.delivery import dispatch_outbox
from app.domain.gladi import from_event, load_scenarios, start_drill, stop_drill
from app.models import AdminUser, Alert, AuditLog, Contact, Desa, DrillRun

router = APIRouter(prefix="/api/gladi")
player = require_roles("admin", "bpbd", "demo")


class StartIn(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=64)


def _own_run(db: Session, run_id: int, user: AdminUser) -> DrillRun:
    run = db.get(DrillRun, run_id)
    if run is None:
        raise HTTPException(404, "Gladi tidak ditemukan")
    if user.role == "demo" and run.started_by != user.id:
        raise HTTPException(403, "Gladi ini milik sesi lain")
    return run


@router.get("/scenarios")
def scenarios(user: AdminUser = Depends(player)) -> list[dict]:
    return [{"id": s.id, "judul": s.judul, "deskripsi": s.deskripsi} for s in load_scenarios().values()]


def _send_pushes_later(ctx, background: BackgroundTasks, pushes: list) -> None:
    """A Gladi creates hundreds of pushes; the request must not wait on them, so they go out after the response."""
    if pushes and ctx.ntfy is not None:
        background.add_task(ctx.ntfy.send_all, pushes)


@router.post("/start", dependencies=[Depends(csrf_guard)])
def start(body: StartIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
          user: AdminUser = Depends(player)) -> dict:
    ctx = request.app.state.ctx
    scenario = load_scenarios().get(body.scenario_id)
    if scenario is None:
        raise HTTPException(404, "Skenario tidak ditemukan")
    now = ctx.clock.now()
    run = start_drill(db, scenario, ctx.pipeline, user.id, now)
    pushes: list = []
    dispatch_outbox(db, now, ctx.cards, ntfy=ctx.ntfy, drill_run_id=run.id, defer_pushes=pushes)
    db.add(AuditLog(at=now, actor=user.username, action="gladi_start", target=scenario.id))
    db.commit()
    _send_pushes_later(ctx, background, pushes)
    return {"drill_run_id": run.id, "clock_factor": run.clock_factor, "scenario": scenario.judul}


@router.post("/from-event/{event_id}", dependencies=[Depends(csrf_guard)])
def start_from_event(event_id: int, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                     user: AdminUser = Depends(player)) -> dict:
    ctx = request.app.state.ctx
    try:
        run = from_event(db, event_id, ctx.pipeline, user.id, ctx.clock.now())
    except KeyError:
        raise HTTPException(404, "Kejadian tidak ditemukan") from None
    pushes: list = []
    dispatch_outbox(db, ctx.clock.now(), ctx.cards, ntfy=ctx.ntfy, drill_run_id=run.id, defer_pushes=pushes)
    _send_pushes_later(ctx, background, pushes)
    return {"drill_run_id": run.id, "clock_factor": run.clock_factor}


@router.post("/{run_id}/stop", dependencies=[Depends(csrf_guard)])
def stop(run_id: int, request: Request, db: Session = Depends(get_db), user: AdminUser = Depends(player)) -> dict:
    _own_run(db, run_id, user)
    stop_drill(db, run_id, request.app.state.ctx.clock.now())
    return {"ok": True}


@router.get("/{run_id}/contacts")
def contacts(run_id: int, request: Request, db: Session = Depends(get_db), user: AdminUser = Depends(player)) -> list:
    _own_run(db, run_id, user)
    secret = request.app.state.ctx.jwt_secret
    kodes = sorted({a.kode_desa for a in db.exec(select(Alert).where(Alert.drill_run_id == run_id)).all()})
    villages = []
    for kode in kodes[:200]:
        desa = db.get(Desa, kode)
        people = db.exec(select(Contact).where(Contact.kode_desa == kode, Contact.is_simulated == True)).all()
        villages.append({
            "kode": kode, "nama": desa.nama if desa else kode, "kecamatan": desa.kecamatan if desa else "",
            "contacts": [{"id": c.id, "role": c.role, "nama": c.nama,
                          "phone": mask_phone(c.phone) if user.role == "demo" else c.phone,
                          "link": f"/d/{petugas_token(secret, c.id)}"} for c in people],
        })
    return villages


@router.get("/runs")
def runs(db: Session = Depends(get_db), user: AdminUser = Depends(player)) -> list[dict]:
    stmt = select(DrillRun).where(DrillRun.purged == False).order_by(DrillRun.started_at.desc())
    if user.role == "demo":
        stmt = stmt.where(DrillRun.started_by == user.id)
    titles = {s.id: s.judul for s in load_scenarios().values()}
    return [{"id": r.id, "scenario_id": r.scenario_id, "judul": titles.get(r.scenario_id, r.scenario_id),
             "started_at": r.started_at.isoformat(),
             "ended_at": r.ended_at.isoformat() if r.ended_at else None, "clock_factor": r.clock_factor}
            for r in db.exec(stmt.limit(20)).all()]
