"""Mosque/radio announcement script (spec §6.7): official text read verbatim, then local guidance."""

import json
from datetime import datetime

from app.domain.attribution import format_local
from app.domain.cards import Card
from app.models import HazardEvent


def _covered(event: HazardEvent, kecamatan: str | None) -> bool:
    """True when the event's own area list (BMKG warnings carry one) names this village's kecamatan."""
    if not kecamatan:
        return False
    names = json.loads(event.extra or "{}").get("kecamatan") or []
    return kecamatan.strip().lower() in {str(n).strip().lower() for n in names}


def toa_parts(event: HazardEvent, card: Card | None, desa_nama: str, fetched_at: datetime,
              kecamatan: str | None = None) -> list[dict]:
    """The script as labelled blocks, so a reader sees which lines are official text and which are ours."""
    source = "BMKG dan MAGMA Indonesia, PVMBG" if event.kind == "BMKG_RAIN" else "MAGMA Indonesia, PVMBG"
    published = format_local(event.published_at or fetched_at)
    drill = bool(event.drill_run_id)
    intro = [
        *(["LATIHAN. Ini pengumuman latihan, bukan kejadian sebenarnya."] if drill else []),
        "Perhatian, perhatian.",
        f"Ini informasi dari Pemerintah Desa {desa_nama}.",
        f"Menurut {source}, pada {published}: {event.title or ''}.".replace("..", "."),
    ]
    if _covered(event, kecamatan):
        intro.append(f"Kecamatan {kecamatan} termasuk dalam wilayah peringatan ini.")
    if event.status_text and event.status_text not in (event.title or ""):
        intro.append(f"Status: {event.status_text}.")
    parts = [{"kind": "pembuka", "lines": intro}]
    if event.rekomendasi_asli:
        parts.append({"kind": "resmi", "lines": ["Rekomendasi resmi berbunyi sebagai berikut.",
                                                 event.rekomendasi_asli.strip()]})
    if card:
        parts.append({"kind": "tindakan", "lines": ["Yang perlu kita lakukan sekarang:",
                                                     *(f"{i}. {a}." for i, a in enumerate(card.aksi, start=1))]})
    closing = (
        f"Sumber: {source}, {'data rekaman diputar ulang untuk latihan' if drill else 'diambil'} "
        f"{format_local(fetched_at)}. "
        "Pengumuman ini dibuat dengan Rantai Siaga dan bukan kanal peringatan resmi PVMBG. "
        "Tetap tenang dan ikuti arahan petugas."
    )
    parts.append({"kind": "penutup", "lines": [closing]})
    return parts


def toa_script(event: HazardEvent, card: Card | None, desa_nama: str, fetched_at: datetime,
               kecamatan: str | None = None) -> str:
    parts = toa_parts(event, card, desa_nama, fetched_at, kecamatan)
    return "\n".join(line for part in parts for line in part["lines"])
