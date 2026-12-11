from datetime import UTC, datetime

from app.domain.attribution import attribution_bmkg, attribution_long, attribution_sms

PUB = datetime(2026, 12, 11, 7, 5, tzinfo=UTC)  # 14:05 WIB
GOT = datetime(2026, 12, 11, 7, 10, tzinfo=UTC)  # 14:10 WIB


def test_attribution_long_exact_text():
    assert attribution_long(PUB, GOT) == (
        "Sumber: MAGMA Indonesia, PVMBG · Diterbitkan: 11 Des 2026 14:05 WIB · "
        "Diambil: 11 Des 2026 14:10 WIB · Aplikasi ini bukan kanal peringatan resmi PVMBG."
    )


def test_attribution_long_wita_and_missing_published():
    text = attribution_long(None, GOT, tz_label="WITA")
    assert "Diterbitkan: tidak tersedia" in text
    assert "Diambil: 11 Des 2026 15:10 WITA" in text


def test_attribution_sms_short_and_ascii():
    text = attribution_sms(GOT)
    assert text == "Sumber: MAGMA Indonesia, PVMBG 11/12 14:10. Bukan kanal resmi."
    assert text.isascii()


def test_attribution_bmkg():
    assert attribution_bmkg(PUB) == "Sumber: BMKG · Diterbitkan: 11 Des 2026 14:05 WIB"
