import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlmodel import Session

from app.api.security import get_db, rate_limit
from app.domain.dashboard import health, public_status
from app.paths import DESA_FILES

router = APIRouter()


@router.get("/api/public/status", dependencies=[Depends(rate_limit("public", 120))])
def status(request: Request, db: Session = Depends(get_db)) -> dict:
    ctx = request.app.state.ctx
    return public_status(db, ctx.settings, ctx.engine, ctx.clock.now())


@router.get("/api/public/desa.geojson", dependencies=[Depends(rate_limit("public", 120))])
def desa_geojson() -> Response:
    features = []
    for path in DESA_FILES:
        features.extend(json.loads(path.read_text(encoding="utf-8"))["features"])
    body = json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":"))
    return Response(body, media_type="application/geo+json", headers={"Cache-Control": "public, max-age=3600"})


@router.get("/healthz")
def healthz(request: Request, db: Session = Depends(get_db)) -> dict:
    ctx = request.app.state.ctx
    data = health(db, ctx.settings, ctx.engine, ctx.clock.now())
    return {"db": data["db"], "last_poll_ok": data["last_poll_ok"], "token": data["token"]}
