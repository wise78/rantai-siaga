"""Rule 8.1 attribution text, used by every hazard display, SMS, notification and TOA script."""

from datetime import datetime, timedelta, timezone

from app.clock import as_utc

MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
OFFSETS = {"WIB": 7, "WITA": 8, "WIT": 9}
DISCLAIMER = "Aplikasi ini bukan kanal peringatan resmi PVMBG."


def to_local(value: datetime, tz_label: str = "WIB") -> datetime:
    return as_utc(value).astimezone(timezone(timedelta(hours=OFFSETS.get(tz_label, 7))))


def format_local(value: datetime | None, tz_label: str = "WIB") -> str:
    if value is None:
        return "tidak tersedia"
    local = to_local(value, tz_label)
    return f"{local.day} {MONTHS[local.month - 1]} {local.year} {local:%H:%M} {tz_label}"


def attribution_long(published_at: datetime | None, fetched_at: datetime, tz_label: str = "WIB",
                     replayed: bool = False) -> str:
    if replayed:  # drill: recorded data, the second time is when the drill replayed it (rule 8.4)
        return (
            f"Sumber: MAGMA Indonesia, PVMBG (data rekaman) · Diterbitkan: {format_local(published_at, tz_label)} · "
            f"Latihan, diputar ulang: {format_local(fetched_at, tz_label)} · {DISCLAIMER}"
        )
    return (
        f"Sumber: MAGMA Indonesia, PVMBG · Diterbitkan: {format_local(published_at, tz_label)} · "
        f"Diambil: {format_local(fetched_at, tz_label)} · {DISCLAIMER}"
    )


def attribution_sms(fetched_at: datetime, source: str = "MAGMA") -> str:
    local = to_local(fetched_at)
    label = "BMKG & MAGMA Indonesia, PVMBG" if source == "BMKG" else "MAGMA Indonesia, PVMBG"
    return f"Sumber: {label} {local:%d/%m %H:%M}. Bukan kanal resmi."


def attribution_bmkg(issued_at: datetime) -> str:
    return f"Sumber: BMKG · Diterbitkan: {format_local(issued_at)}"
