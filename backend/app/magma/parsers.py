"""Pure parsers for MAGMA payloads (no I/O). Texts from PVMBG are kept verbatim."""

import logging
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any, Literal

from defusedxml import ElementTree as ET

log = logging.getLogger(__name__)

ATOM = "{http://www.w3.org/2005/Atom}"
TZ_OFFSETS = {"WIB": 7, "WITA": 8, "WIT": 9}


@dataclass(frozen=True)
class VolcanoRef:
    code: str
    name: str
    lat: float
    lng: float
    smithsonian_id: int | None


@dataclass(frozen=True)
class StatusEntry:
    code: str
    name: str
    level: int
    status_text: str
    since: date


@dataclass(frozen=True)
class VarReport:
    code: str
    name: str
    level: int
    noticenumber: str
    published_at: datetime
    rekomendasi: str
    visual: str


@dataclass(frozen=True)
class Ven:
    id: str
    code: str
    name: str
    published_at: datetime
    tingkat_aktivitas: str
    rekomendasi: str
    deskripsi: str


@dataclass(frozen=True)
class CapEntry:
    kind: Literal["ven", "vona"]
    ref: str
    title: str
    updated: datetime
    volcano_name: str


@dataclass(frozen=True)
class GroundMovement:
    id: str
    published_at: datetime
    lat: float
    lng: float
    kabupaten: str
    kecamatan: str
    kelurahan: str
    judul: str
    rekomendasi: str | None
    url: str | None


@dataclass(frozen=True)
class Earthquake:
    id: str
    published_at: datetime
    lat: float
    lng: float
    magnitude: float
    rekomendasi_html: str
    judul: str


def normalise_name(name: str) -> str:
    return re.sub(r"[\s\-_]+", " ", name).strip().lower()


def local_to_utc(value: str, tz_label: str = "WIB") -> datetime:
    """'YYYY-MM-DD HH:MM[:SS]' in a local Indonesian zone -> aware UTC datetime."""
    fmt = "%Y-%m-%d %H:%M:%S" if value.count(":") == 2 else "%Y-%m-%d %H:%M"
    naive = datetime.strptime(value.strip(), fmt)
    offset = timezone(timedelta(hours=TZ_OFFSETS.get(tz_label, 7)))
    return naive.replace(tzinfo=offset).astimezone(UTC)


def parse_volcano_list(payload: list[dict[str, Any]]) -> dict[str, VolcanoRef]:
    return {
        row["ga_code"]: VolcanoRef(
            code=row["ga_code"],
            name=row["ga_nama_gapi"],
            lat=float(row["ga_lat_gapi"]),
            lng=float(row["ga_lon_gapi"]),
            smithsonian_id=row.get("smithsonian_id"),
        )
        for row in payload
    }


def parse_status_date(payload: dict[str, Any], refs: dict[str, VolcanoRef]) -> dict[str, StatusEntry]:
    by_name = {normalise_name(ref.name): ref for ref in refs.values()}
    result: dict[str, StatusEntry] = {}
    for group in payload.get("latest", []):
        for item in group.get("daftar_gunungapi", []):
            name = item["name"] if isinstance(item, dict) else item
            ref = by_name.get(normalise_name(name))
            if ref is None:
                log.warning("status-date: volcano name %r not in volcano list; skipped", name)
                continue
            since = item.get("date") if isinstance(item, dict) else None
            result[ref.code] = StatusEntry(
                code=ref.code,
                name=ref.name,
                level=int(group["level"]),
                status_text=group["status"],
                since=date.fromisoformat(since) if since else date.min,
            )
    return result


def _noticenumber_to_utc(noticenumber: str, tz_label: str) -> datetime:
    day = datetime.strptime(noticenumber[:8], "%Y%m%d")
    hours, minutes = int(noticenumber[8:10]), int(noticenumber[10:12])
    local = day + timedelta(hours=hours, minutes=minutes)  # "2400" means end of that day
    offset = timezone(timedelta(hours=TZ_OFFSETS.get(tz_label, 7)))
    return local.replace(tzinfo=offset).astimezone(UTC)


def parse_var(payload: dict[str, Any], tz_label: str = "WIB") -> VarReport:
    item = payload["data"][0] if "data" in payload else payload
    volcano, report = item["gunung_api"], item["laporan_terakhir"]
    return VarReport(
        code=volcano["code"],
        name=volcano["nama"],
        level=int(volcano["status"]),
        noticenumber=report["noticenumber"],
        published_at=_noticenumber_to_utc(report["noticenumber"], tz_label),
        rekomendasi=report.get("rekomendasi") or "",
        visual=(report.get("visual") or {}).get("deskripsi", ""),
    )


def parse_ven(payload: dict[str, Any]) -> Ven:
    item = payload.get("data", payload)
    description = item.get("deskripsi") or {}
    return Ven(
        id=item["id"],
        code=item["code_ga"],
        name=item["nama_gunung_api"],
        published_at=datetime.fromisoformat(item["iso_datetime"]).astimezone(UTC),
        tingkat_aktivitas=item.get("tingkat_aktivitas") or "",
        rekomendasi=item.get("rekomendasi") or "",
        deskripsi=description.get("visual", "") if isinstance(description, dict) else str(description),
    )


def parse_cap_feed(xml: bytes) -> list[CapEntry]:
    root = ET.fromstring(xml)
    entries: list[CapEntry] = []
    for entry in root.iter(f"{ATOM}entry"):
        urn = (entry.findtext(f"{ATOM}id") or "").strip()
        parts = urn.split(":")
        if len(parts) < 4 or parts[2] not in ("ven", "vona"):
            continue
        title = (entry.findtext(f"{ATOM}title") or "").strip()
        updated = datetime.fromisoformat((entry.findtext(f"{ATOM}updated") or "").strip())
        entries.append(
            CapEntry(
                kind=parts[2],  # type: ignore[arg-type]
                ref=":".join(parts[3:]),
                title=title,
                updated=updated.astimezone(UTC),
                volcano_name=title.split(" — ")[0].strip(),
            )
        )
    return entries


def parse_ground_movement(item: dict[str, Any]) -> GroundMovement:
    return GroundMovement(
        id=item["id"],
        published_at=datetime.fromisoformat(item["iso_datetime"]).astimezone(UTC),
        lat=float(item["latitude"]),
        lng=float(item["longitude"]),
        kabupaten=item.get("kabupaten_kota") or "",
        kecamatan=item.get("kecamatan") or "",
        kelurahan=item.get("kelurahan") or "",
        judul=(item.get("judul") or "").strip(),
        rekomendasi=item.get("rekomendasi"),
        url=(item.get("share") or {}).get("url") or item.get("url"),
    )


def parse_earthquake(item: dict[str, Any]) -> Earthquake:
    return Earthquake(
        id=item["id"],
        published_at=local_to_utc(item["local_datetime"], item.get("time_zone") or "WIB"),
        lat=float(item["latitude"]),
        lng=float(item["longitude"]),
        magnitude=float(item["magnitude"]),
        rekomendasi_html=item.get("rekomendasi") or "",
        judul=(item.get("judul") or "").strip(),
    )
