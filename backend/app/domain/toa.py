"""Mosque/radio announcement script (spec §6.7): official text read verbatim, then local guidance."""

from datetime import datetime

from app.domain.attribution import format_local
from app.domain.cards import Card
from app.models import HazardEvent


def toa_script(event: HazardEvent, card: Card | None, desa_nama: str, fetched_at: datetime) -> str:
    source = "BMKG dan MAGMA Indonesia, PVMBG" if event.kind == "BMKG_RAIN" else "MAGMA Indonesia, PVMBG"
    published = format_local(event.published_at or fetched_at)
    drill = bool(event.drill_run_id)
    lines = [
        *(["LATIHAN. Ini pengumuman latihan, bukan kejadian sebenarnya."] if drill else []),
        "Perhatian, perhatian.",
        f"Ini informasi dari Pemerintah Desa {desa_nama}.",
        f"Menurut {source}, pada {published}: {event.title or ''}.".replace("..", "."),
    ]
    if event.status_text and event.status_text not in (event.title or ""):
        lines.append(f"Status: {event.status_text}.")
    if event.rekomendasi_asli:
        lines.append("Rekomendasi resmi berbunyi sebagai berikut.")
        lines.append(event.rekomendasi_asli.strip())
    if card:
        lines.append("Yang perlu kita lakukan sekarang:")
        lines.extend(f"{i}. {a}." for i, a in enumerate(card.aksi, start=1))
    lines.append(
        f"Sumber: {source}, {'data rekaman diputar ulang untuk latihan' if drill else 'diambil'} "
        f"{format_local(fetched_at)}. "
        "Pengumuman ini dibuat dengan Rantai Siaga dan bukan kanal peringatan resmi PVMBG. "
        "Tetap tenang dan ikuti arahan petugas."
    )
    return "\n".join(lines)
