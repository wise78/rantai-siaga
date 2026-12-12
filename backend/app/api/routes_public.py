import json

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.api.security import csrf_guard, get_db, rate_limit
from app.domain.dashboard import health, public_status
from app.domain.warga import search_desa, warga_view
from app.models import Desa, DesaProfile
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


@router.get("/api/public/desa-zona", dependencies=[Depends(rate_limit("public", 120))])
def desa_zona(db: Session = Depends(get_db)) -> Response:
    """Per village: highest volcano hazard zone (KRB) and this month's landslide forecast zone, for the public map."""
    out = {}
    for desa, profile in db.exec(select(Desa, DesaProfile).join(DesaProfile, DesaProfile.kode == Desa.kode)).all():
        forecast = json.loads(profile.gm_forecast) if profile.gm_forecast else {}
        out[desa.kode] = {"area": desa.area, "krb": max(json.loads(profile.krb or "{}").values(), default=0),
                          "forecast": forecast.get("zona_perki_max")}
    return Response(json.dumps(out, separators=(",", ":")), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=300"})


@router.get("/healthz")
def healthz(request: Request, db: Session = Depends(get_db)) -> dict:
    ctx = request.app.state.ctx
    data = health(db, ctx.settings, ctx.engine, ctx.clock.now())
    return {"db": data["db"], "last_poll_ok": data["last_poll_ok"], "token": data["token"]}


class LokasiIn(BaseModel):
    lat: float = Field(ge=-11.5, le=6.5)  # Indonesia's bounding box; anything else is not a village of ours
    lng: float = Field(ge=94.5, le=141.5)


@router.get("/api/public/desa/cari", dependencies=[Depends(rate_limit("warga", 60))])
def cari_desa(q: str = Query(min_length=2, max_length=40), db: Session = Depends(get_db)) -> list[dict]:
    return search_desa(db, q)


@router.post("/api/public/desa/lokasi", dependencies=[Depends(csrf_guard), Depends(rate_limit("warga", 60))])
def desa_dari_lokasi(body: LokasiIn, request: Request) -> dict:
    # coordinates come in the body (never the URL, which lands in access logs) and are not stored
    kode = request.app.state.ctx.pipeline.index.containing(body.lat, body.lng)
    if kode is None:
        raise HTTPException(404, "Lokasi Anda di luar wilayah percontohan (kawasan Merapi dan Kabupaten Banyumas)")
    return {"kode": kode}


@router.get("/api/public/desa/{kode}", dependencies=[Depends(rate_limit("warga", 60))])
def desa_warga(request: Request, kode: str = Path(pattern=r"^\d{2}\.\d{2}\.\d{2}\.\d{4}$"),
               db: Session = Depends(get_db)) -> dict:
    ctx = request.app.state.ctx
    data = warga_view(db, ctx.settings, ctx.engine, kode, ctx.clock.now())
    if data is None:
        raise HTTPException(404, "Desa tidak ditemukan di wilayah percontohan")
    return data
