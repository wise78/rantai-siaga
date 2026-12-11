"""Parsing helpers for cahyadsn/wilayah (MIT) village boundaries and Kemendagri names.

Used by scripts/prepare_desa.py. cahyadsn stores coordinates as [lat, lng]; GeoJSON needs [lng, lat].
"""

import json
import math
import re

from shapely.geometry import Point, shape
from shapely.ops import nearest_points

ROW_RE = re.compile(r"\('(\d\d\.\d\d\.\d\d\.\d{4})','([^']+)',(-?[\d.]+),(-?[\d.]+),'(\[.*?\]\]\])'")
NAME_RE = re.compile(r"\('(\d\d(?:\.\d\d){1,2})','([^']+)'\)")

Row = tuple[str, str, float, float, str]


def parse_boundary_rows(sql: str) -> list[Row]:
    return [(k, n, float(lat), float(lng), path) for k, n, lat, lng, path in ROW_RE.findall(sql)]


def parse_names(sql: str) -> dict[str, str]:
    return dict(NAME_RE.findall(sql))


def row_to_feature(row: Row, *, kecamatan: str, kabupaten: str, area: str) -> dict:
    kode, nama, lat, lng, path = row
    data = json.loads(path)
    if isinstance(data[0][0][0], list):  # depth 4: list of polygons, each a list of rings
        polygons = [[[[pt[1], pt[0]] for pt in ring] for ring in poly] for poly in data]
    else:  # depth 3: list of rings, each treated as one polygon part
        polygons = [[[[pt[1], pt[0]] for pt in ring]] for ring in data]
    geometry = (
        {"type": "Polygon", "coordinates": polygons[0]}
        if len(polygons) == 1
        else {"type": "MultiPolygon", "coordinates": polygons}
    )
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "kode": kode, "nama": nama, "kecamatan": kecamatan, "kabupaten": kabupaten,
            "area": area, "centroid": [lat, lng],
        },
    }


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def min_distance_km(geometry: dict, lat: float, lng: float) -> float:
    geom, point = shape(geometry), Point(lng, lat)
    if geom.contains(point):
        return 0.0
    nearest = nearest_points(geom, point)[0]
    return haversine_km(lat, lng, nearest.y, nearest.x)


def resolve_pairs(spec: dict, lookup: dict[tuple[str, str, str], str]) -> tuple[list[dict], list[list[str]]]:
    """Resolve sister-village names (kab, kecamatan, desa) to Kemendagri codes; never guess on a mismatch."""
    pairs, unresolved = [], []

    def code(item: list) -> str | None:
        key = (str(item[0]), str(item[1]).lower(), str(item[2]).lower())
        found = lookup.get(key)
        if found is None:
            unresolved.append([str(x) for x in item])
        return found

    for pair in spec.get("pasangan", []):
        origin = code(pair["asal"])
        hosts = [code(h) for h in pair["penerima"]]
        if origin is None:
            continue
        pairs += [{"kode_asal": origin, "kode_penerima": h, "sumber_url": spec["sumber_url"]} for h in hosts if h]
    return pairs, unresolved
