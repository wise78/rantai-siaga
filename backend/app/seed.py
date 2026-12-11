"""Load reference data (villages + hazard profiles) from data/ into the database."""

import json
from datetime import datetime
from pathlib import Path

from sqlmodel import Session

from app.models import Desa, DesaProfile


def load_reference_data(session: Session, desa_paths: list[Path | str], profiles_path: Path | str) -> int:
    count = 0
    for path in desa_paths:
        for feature in json.loads(Path(path).read_text(encoding="utf-8"))["features"]:
            p = feature["properties"]
            session.merge(Desa(kode=p["kode"], nama=p["nama"], kecamatan=p["kecamatan"], kabupaten=p["kabupaten"],
                               area=p["area"], lat=p["centroid"][0], lng=p["centroid"][1]))
            count += 1
    profiles_path = Path(profiles_path)
    if profiles_path.exists():
        for kode, prof in json.loads(profiles_path.read_text(encoding="utf-8")).items():
            fetched = prof.get("fetched_at")
            session.merge(DesaProfile(
                kode=kode, krb=json.dumps(prof.get("krb") or {}),
                krb_by_sample=json.dumps(prof.get("krb_by_sample") or []),
                gm_max=prof.get("gm_max"), eq_class=prof.get("eq_class"),
                fetched_at=datetime.fromisoformat(fetched) if fetched else None,
                gm_forecast=json.dumps(prof["gm_forecast"]) if prof.get("gm_forecast") else None,
            ))
    return count
