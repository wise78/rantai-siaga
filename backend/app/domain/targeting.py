"""Which villages get a card for an event (spec §6.3, "Aturan penargetan Rantai Siaga").

These rules choose recipients only. They never change, interpret or predict an official status.
"""

import json
from dataclasses import dataclass
from typing import Any, Literal

from app.domain.geo import DesaIndex, Profile
from app.geodata import haversine_km
from app.models import HazardEvent

Zone = Literal["KRB3", "KRB2_1", "PENERIMA", "GT_LOKASI", "GT_SEKITAR", "GEMPA", "GT_HUJAN", "GT_PRAKIRAAN"]
KRB_LABEL = {1: "KRB I", 2: "KRB II", 3: "KRB III"}
EQ_RADIUS_KM = 100.0
EQ_MIN_MAGNITUDE = 5.0
FORECAST_ZONES = ("Tinggi", "Menengah")


@dataclass(frozen=True)
class Target:
    kode: str
    zone: Zone
    reason: str


def _krb(profile: Profile, volcano_name: str) -> int:
    return int((profile.get("krb") or {}).get(volcano_name, 0))


def _volcano_targets(
    event: HazardEvent,
    index: DesaIndex,
    profiles: dict[str, Profile],
    pairs: dict[str, list[str]],
    names: dict[str, str],
    min_krb: int,
) -> list[Target]:
    name = names.get(event.volcano_code or "", (event.volcano_code or "").upper())
    title = name.title()
    targets: list[Target] = []
    for kode, profile in profiles.items():
        if kode not in index.features:
            continue
        level = _krb(profile, name)
        if level < min_krb or level == 0:
            continue
        reason = f"Desa Anda memiliki wilayah di {KRB_LABEL[level]} Gunung {title} (5 titik sampel, MAGMA)"
        targets.append(Target(kode, "KRB3" if level == 3 else "KRB2_1", reason))
    targeted = {t.kode for t in targets}
    for target in [t for t in targets if t.zone == "KRB3"]:
        for host in pairs.get(target.kode, []):
            if host not in targeted and host in index.features:
                origin = index.get(target.kode)["nama"]
                targets.append(Target(host, "PENERIMA",
                                      f"Desa Anda adalah desa penyangga (desa bersaudara) bagi {origin}"))
                targeted.add(host)
    return targets


def _magnitude(event: HazardEvent) -> float:
    try:
        return float(json.loads(event.extra or "{}").get("magnitude", 0))
    except (ValueError, TypeError):
        return 0.0


def target_villages(
    event: HazardEvent,
    index: DesaIndex,
    profiles: dict[str, Profile],
    pairs: dict[str, list[str]],
    volcano_name_by_code: dict[str, str],
) -> list[Target]:
    kind = event.kind
    if kind == "VOLCANO_LEVEL":
        if (event.level or 0) < 2:
            return []
        return _volcano_targets(event, index, profiles, pairs, volcano_name_by_code, min_krb=1)
    if kind == "VEN":
        return _volcano_targets(event, index, profiles, pairs, volcano_name_by_code, min_krb=2)
    if kind == "GROUND_MOVEMENT":
        if event.lat is None or event.lng is None:
            return []
        kode = index.containing(event.lat, event.lng)
        if kode is None:
            return []
        place = index.get(kode)["nama"]
        targets = [Target(kode, "GT_LOKASI", "Lokasi kejadian gerakan tanah berada di desa Anda (MAGMA)")]
        targets += [Target(k, "GT_SEKITAR", f"Desa Anda berbatasan dengan {place}, lokasi kejadian gerakan tanah")
                    for k in index.neighbors(kode)]
        return targets
    if kind == "EARTHQUAKE":
        if event.lat is None or event.lng is None or _magnitude(event) < EQ_MIN_MAGNITUDE:
            return []
        nearest = min(
            (haversine_km(event.lat, event.lng, *index.get(k)["centroid"]) for k in index.features), default=1e9
        )
        if nearest > EQ_RADIUS_KM:
            return []
        return [
            Target(k, "GEMPA", f"Desa Anda berada di {p.get('eq_class')} (MAGMA); gempa M{_magnitude(event):.1f}")
            for k, p in profiles.items()
            if k in index.features and any(w in (p.get("eq_class") or "") for w in ("Menengah", "Tinggi"))
        ]
    if kind == "BMKG_RAIN":
        kecamatan = set(json.loads(event.extra or "{}").get("kecamatan", []))
        targets = []
        for kode, profile in profiles.items():
            if kode not in index.features or index.get(kode)["kecamatan"] not in kecamatan:
                continue
            zona = (profile.get("gm_forecast") or {}).get("zona_perki_max") or profile.get("gm_max")
            if zona in FORECAST_ZONES:
                targets.append(Target(kode, "GT_HUJAN",
                                      f"Peringatan hujan lebat BMKG di Kec. {index.get(kode)['kecamatan']}; "
                                      f"prakiraan gerakan tanah desa Anda: {zona} (MAGMA)"))
        return targets
    if kind == "GM_FORECAST":
        targets = []
        for kode, profile in profiles.items():
            forecast: dict[str, Any] = profile.get("gm_forecast") or {}
            zona = forecast.get("zona_perki_max")
            if kode in index.features and index.get(kode)["area"] == "banyumas" and zona in FORECAST_ZONES:
                targets.append(Target(kode, "GT_PRAKIRAAN",
                                      f"Prakiraan gerakan tanah {forecast.get('month')} di desa Anda: {zona} (MAGMA)"))
        return targets
    return []
