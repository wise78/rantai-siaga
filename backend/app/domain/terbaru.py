"""The latest national MAGMA items (earthquake analysis, landslide investigation, eruption notice), read from the
snapshots the worker already stores. Texts are passed through untouched apart from HTML tags being removed."""

import html
import json
import re
from datetime import datetime
from typing import Any

from sqlmodel import Session, select

from app.domain.attribution import attribution_long
from app.domain.staleness import is_stale
from app.magma.parsers import parse_earthquake, parse_ground_movement, parse_ven
from app.models import MagmaSnapshot


def plain_text(markup: str | None) -> str:
    """HTML from MAGMA to plain text: block ends become line breaks, tags go, entities are decoded."""
    text = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>", "\n", markup or "")
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _latest(session: Session, endpoint: str, like: bool = False, limit: int = 1) -> list[MagmaSnapshot]:
    column = MagmaSnapshot.endpoint
    stmt = select(MagmaSnapshot).where(column.like(endpoint) if like else column == endpoint)
    return list(session.exec(stmt.order_by(MagmaSnapshot.id.desc()).limit(limit)).all())


def _common(published: datetime, fetched: datetime, replay: bool, now: datetime) -> dict[str, Any]:
    return {"published_at": published.isoformat(), "fetched_at": fetched.isoformat(),
            "stale": replay or is_stale("event", published, now),
            "attribution": attribution_long(published, fetched)}


def terbaru(session: Session, replay: bool, now: datetime) -> dict[str, Any]:
    gempa = None
    for snap in _latest(session, "/api/v2/earthquake-tsunami/latest"):
        try:
            item = json.loads(snap.payload)["data"]
            eq = parse_earthquake(item)
        except (KeyError, ValueError, TypeError):
            continue
        gempa = {**_common(eq.published_at, snap.fetched_at, replay, now), "id": eq.id, "judul": eq.judul,
                 "magnitude": eq.magnitude, "kedalaman": item.get("kedalaman"), "lokasi": item.get("lokasi"),
                 "berpotensi_tsunami": str(item.get("berpotensi_tsunami")).lower() == "true",
                 "rekomendasi": plain_text(eq.rekomendasi_html), "url": (item.get("share") or {}).get("url")}

    gerakan: list[dict[str, Any]] = []
    for snap in _latest(session, "/api/v2/ground-movement"):
        rows = []
        for raw in json.loads(snap.payload).get("data", []):
            try:
                rows.append((parse_ground_movement(raw), raw))
            except (KeyError, ValueError, TypeError):
                continue
        for gm, raw in sorted(rows, key=lambda r: r[0].published_at, reverse=True)[:3]:
            gerakan.append({**_common(gm.published_at, snap.fetched_at, replay, now), "id": gm.id, "judul": gm.judul,
                            "kabupaten": gm.kabupaten, "kecamatan": gm.kecamatan, "provinsi": raw.get("provinsi"),
                            "rekomendasi": plain_text(gm.rekomendasi), "url": (raw.get("share") or {}).get("url")})

    ven: list[dict[str, Any]] = []
    seen: set[str] = set()
    for snap in _latest(session, "/api/v2/volcano/ven/%", like=True, limit=6):
        try:
            payload = json.loads(snap.payload)
            v = parse_ven(payload)
        except (KeyError, ValueError, TypeError):
            continue
        if v.id in seen or len(ven) >= 2:
            continue
        seen.add(v.id)
        ven.append({**_common(v.published_at, snap.fetched_at, replay, now), "id": v.id, "gunung": v.name,
                    "status_text": v.tingkat_aktivitas, "deskripsi": plain_text(v.deskripsi),
                    "rekomendasi": v.rekomendasi.strip(),
                    "url": (payload.get("data", payload).get("share") or {}).get("url")})
    return {"gempa": gempa, "gerakan_tanah": gerakan, "ven": ven}
