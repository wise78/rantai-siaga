"""Village geometry index and hazard profiles (built by scripts, loaded at runtime)."""

import json
from pathlib import Path
from typing import Any

from shapely.geometry import Point, shape
from shapely.strtree import STRtree

GM_ORDER = ["Sangat Rendah", "Rendah", "Menengah", "Tinggi"]
EQ_ORDER = ["Rendah", "Menengah", "Tinggi"]
NEIGHBOR_TOLERANCE_DEG = 0.0005  # ~55 m: published boundaries are simplified and may not touch exactly

Profile = dict[str, Any]


def gm_rank(value: str | None) -> int:
    return GM_ORDER.index(value) if value in GM_ORDER else -1


def eq_rank(kelas: str | None) -> int:
    if not kelas:
        return -1
    return max((i for i, word in enumerate(EQ_ORDER) if kelas.strip().endswith(word)), default=-1)


def merge_samples(samples: list[dict[str, Any]]) -> Profile:
    krb: dict[str, int] = {}
    by_sample: list[dict[str, int]] = []
    gm_max: str | None = None
    eq_class: str | None = None
    for data in samples:
        sample: dict[str, int] = {}
        volcano = data.get("volcano")
        if volcano and volcano.get("namobj") and volcano.get("indga") is not None:
            name, level = volcano["namobj"].upper(), int(volcano["indga"])
            sample[name] = level
            krb[name] = max(krb.get(name, 0), level)
        by_sample.append(sample)
        unsur = (data.get("ground_movement") or {}).get("unsur")
        if gm_rank(unsur) > gm_rank(gm_max):
            gm_max = unsur
        kelas = (data.get("earthquake") or {}).get("kelas")
        if eq_rank(kelas) > eq_rank(eq_class):
            eq_class = kelas
    return {"krb": krb, "krb_by_sample": by_sample, "gm_max": gm_max, "eq_class": eq_class}


class DesaIndex:
    def __init__(self, features: list[dict[str, Any]]) -> None:
        self.features = {f["properties"]["kode"]: f for f in features}
        self._codes = list(self.features)
        self._geoms = [shape(self.features[k]["geometry"]) for k in self._codes]
        self._tree = STRtree(self._geoms)

    @classmethod
    def load(cls, paths: list[Path | str]) -> "DesaIndex":
        features: list[dict[str, Any]] = []
        for path in paths:
            features.extend(json.loads(Path(path).read_text(encoding="utf-8"))["features"])
        return cls(features)

    def get(self, kode: str) -> dict[str, Any]:
        return self.features[kode]["properties"]

    def containing(self, lat: float, lng: float) -> str | None:
        point = Point(lng, lat)
        for i in self._tree.query(point):
            if self._geoms[i].covers(point):
                return self._codes[i]
        return None

    def neighbors(self, kode: str) -> list[str]:
        me = self._geoms[self._codes.index(kode)].buffer(NEIGHBOR_TOLERANCE_DEG)
        return sorted(
            self._codes[i] for i in self._tree.query(me)
            if self._codes[i] != kode and self._geoms[i].intersects(me)
        )


def load_profiles(path: Path | str) -> dict[str, Profile]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


INWARD_DEG = 0.00045  # ~50 m


def sample_points(
    geometry: dict[str, Any], kode: str, volcano: tuple[float, float] | None, interior: int = 3
) -> list[tuple[float, float]]:
    """Deterministic sample points (lat, lng) inside a village polygon.

    representative point, then (if a volcano is given) the vertex nearest to it moved ~50 m towards
    the representative point, then `interior` seeded random interior points.
    """
    import random

    geom = shape(geometry)
    rep = geom.representative_point()
    points = [(rep.y, rep.x)]
    if volcano is not None:
        vlat, vlng = volcano
        coords = [c for poly in getattr(geom, "geoms", [geom]) for c in poly.exterior.coords]
        vx, vy = min(coords, key=lambda c: (c[0] - vlng) ** 2 + (c[1] - vlat) ** 2)
        dx, dy = rep.x - vx, rep.y - vy
        norm = (dx * dx + dy * dy) ** 0.5 or 1.0
        candidate = Point(vx + dx / norm * INWARD_DEG, vy + dy / norm * INWARD_DEG)
        if not geom.covers(candidate):
            candidate = rep
        points.append((candidate.y, candidate.x))
    rng = random.Random(kode)
    minx, miny, maxx, maxy = geom.bounds
    tries = 0
    while len(points) < interior + (2 if volcano is not None else 1) and tries < 500:
        tries += 1
        candidate = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
        if geom.covers(candidate):
            points.append((candidate.y, candidate.x))
    return points
