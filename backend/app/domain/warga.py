"""'Cek desa saya' for residents: official MAGMA data for one village, shown as published (rules 8.1-8.4).

Nothing here judges a place safe or predicts anything: it repeats the zones MAGMA's Geohazard Location Awareness
returned for the village's sample points, the monthly forecast zone, and the official volcano status.
"""

import json
from datetime import datetime
from typing import Any

from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from app.config import Settings
from app.domain.attribution import DISCLAIMER, format_local
from app.domain.dashboard import public_status
from app.models import Bersaudara, Desa, DesaProfile

KRB_NAME_TO_CODE = {"MERAPI": ("MER", "Merapi"), "SLAMET": ("SLA", "Slamet")}


def search_desa(session: Session, q: str, limit: int = 8) -> list[dict[str, Any]]:
    stmt = select(Desa).where(col(Desa.nama).ilike(f"%{q.strip()}%")).order_by(Desa.nama).limit(limit)
    return [{"kode": d.kode, "nama": d.nama, "kecamatan": d.kecamatan, "kabupaten": d.kabupaten}
            for d in session.exec(stmt).all()]


def _names(session: Session, kodes: list[str]) -> list[dict[str, str]]:
    out = []
    for kode in kodes:
        desa = session.get(Desa, kode)
        if desa:
            out.append({"kode": desa.kode, "nama": desa.nama, "kecamatan": desa.kecamatan})
    return out


def warga_view(session: Session, settings: Settings, engine: Engine, kode: str, now: datetime) -> dict[str, Any] | None:
    desa = session.get(Desa, kode)
    if desa is None:
        return None
    profile = session.get(DesaProfile, kode)
    krb_raw = json.loads(profile.krb) if profile and profile.krb else {}
    krb = [{"code": KRB_NAME_TO_CODE[name][0], "gunung": KRB_NAME_TO_CODE[name][1], "krb": int(level)}
           for name, level in sorted(krb_raw.items()) if name in KRB_NAME_TO_CODE and int(level) > 0]
    relevant = {k["code"] for k in krb} | ({"MER"} if desa.area == "merapi" else set())
    status = public_status(session, settings, engine, now)
    forecast = json.loads(profile.gm_forecast) if profile and profile.gm_forecast else {}
    fetched = profile.fetched_at if profile else None
    asal = [b.kode_penerima for b in session.exec(select(Bersaudara).where(Bersaudara.kode_asal == kode)).all()]
    host = [b.kode_asal for b in session.exec(select(Bersaudara).where(Bersaudara.kode_penerima == kode)).all()]
    return {
        "desa": {"kode": desa.kode, "nama": desa.nama, "kecamatan": desa.kecamatan, "kabupaten": desa.kabupaten,
                 "area": desa.area},
        "krb": krb,
        "kerentanan_gerakan_tanah": profile.gm_max if profile else None,
        "kelas_krb_gempa": profile.eq_class if profile else None,
        "prakiraan": {"month": forecast.get("month"), "zona": forecast.get("zona_perki_max")} if forecast else None,
        "profile_fetched_at": fetched.isoformat() if fetched else None,
        "profile_attribution": (
            "Sumber: MAGMA Indonesia, PVMBG (Geohazard Location Awareness, 5 titik sampel di desa) · "
            f"Diambil: {format_local(fetched)} · {DISCLAIMER}"),
        "volcanoes": [v for v in status["volcanoes"] if v["code"] in relevant],
        "replay": status["replay"],
        "bersaudara": {"penerima": _names(session, asal), "asal": _names(session, host)},
        "disclaimer": status["disclaimer"],
    }
