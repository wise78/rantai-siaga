"""BMKG nowcast (public CAP 1.2 via RSS) — supporting source for the Banyumas heavy-rain trigger (spec §6.3).

Matching needs BOTH the kecamatan name in BMKG's text AND an intersection between that kecamatan's
villages and one of the warning polygons, because kecamatan names repeat across kabupaten.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from defusedxml import ElementTree as ET
from shapely.geometry import Polygon, shape
from shapely.ops import unary_union

from app.domain.geo import DesaIndex

CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"
FEED_URL = "https://www.bmkg.go.id/alerts/nowcast/id"


@dataclass(frozen=True)
class FeedItem:
    title: str
    link: str
    description: str
    published: datetime | None


@dataclass(frozen=True)
class BmkgAlert:
    identifier: str
    event: str
    severity: str | None
    headline: str
    description: str
    sent: datetime
    effective: datetime | None
    expires: datetime | None
    areas: list[str]
    polygons: list[list[tuple[float, float]]]  # (lat, lng)


def parse_nowcast_feed(xml: bytes) -> list[FeedItem]:
    root = ET.fromstring(xml)
    items = []
    for item in root.iter("item"):
        pub = item.findtext("pubDate")
        items.append(FeedItem(title=(item.findtext("title") or "").strip(), link=(item.findtext("link") or "").strip(),
                              description=(item.findtext("description") or "").strip(),
                              published=parsedate_to_datetime(pub).astimezone(UTC) if pub else None))
    return items


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.strip()).astimezone(UTC) if value else None


def parse_cap_alert(xml: bytes) -> BmkgAlert:
    root = ET.fromstring(xml)
    info = root.find(f"{CAP}info")
    areas, polygons = [], []
    for area in info.iter(f"{CAP}area"):
        areas.append((area.findtext(f"{CAP}areaDesc") or "").strip())
        for poly in area.iter(f"{CAP}polygon"):
            points = []
            for pair in (poly.text or "").split():
                lat, lng = pair.split(",")[:2]
                points.append((float(lat), float(lng)))
            if len(points) >= 3:
                polygons.append(points)
    return BmkgAlert(
        identifier=(root.findtext(f"{CAP}identifier") or "").strip(),
        event=(info.findtext(f"{CAP}event") or "").strip(),
        severity=info.findtext(f"{CAP}severity"),
        headline=(info.findtext(f"{CAP}headline") or "").strip(),
        description=(info.findtext(f"{CAP}description") or "").strip(),
        sent=_dt(root.findtext(f"{CAP}sent")) or datetime.now(UTC),
        effective=_dt(info.findtext(f"{CAP}effective")),
        expires=_dt(info.findtext(f"{CAP}expires")),
        areas=areas, polygons=polygons,
    )


def match_kecamatan(alert: BmkgAlert, index: DesaIndex, area: str = "banyumas") -> set[str]:
    text = alert.description.upper()
    by_kec: dict[str, list[str]] = {}
    for kode, feature in index.features.items():
        props = feature["properties"]
        if props["area"] == area:
            by_kec.setdefault(props["kecamatan"], []).append(kode)
    named = {kec for kec in by_kec if re.search(rf"\b{re.escape(kec.upper())}\b", text)}
    if not alert.polygons:
        return named
    warned = unary_union([Polygon([(lng, lat) for lat, lng in poly]).buffer(0) for poly in alert.polygons])
    return {kec for kec in named
            if any(shape(index.features[k]["geometry"]).intersects(warned) for k in by_kec[kec])}
