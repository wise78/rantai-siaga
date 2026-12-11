import pytest
from app.domain.cards import CardLibrary
from app.paths import CARDS

ROLES = ["KADES", "RELAWAN", "NAKES", "TAKMIR"]


@pytest.fixture(scope="module")
def lib():
    return CardLibrary.load(CARDS)


def test_select_and_missing_key(tmp_path):
    (tmp_path / "x.yaml").write_text(
        "- id: v-3-KRB3-KADES\n  hazard: volcano\n  level: 3\n  zone: KRB3\n  role: KADES\n"
        "  judul: J\n  aksi: [a, b, c]\n  sms_ringkas: s\n  sumber_panduan: Renkon X\n", encoding="utf-8")
    small = CardLibrary.load(tmp_path)
    assert small.select("volcano", 3, "KRB3", "KADES").id == "v-3-KRB3-KADES"
    with pytest.raises(KeyError):
        small.select("volcano", 4, "KRB3", "KADES")


def test_full_matrix_present(lib):
    for level in (2, 3, 4):
        for zone in ("KRB3", "KRB2_1", "PENERIMA"):
            for role in ROLES:
                lib.select("volcano", level, zone, role)
    for zone in ("GT_LOKASI", "GT_SEKITAR", "GT_PRAKIRAAN"):
        for role in ROLES:
            lib.select("ground_movement", None, zone, role)


def test_every_card_has_sumber_and_3_to_5_actions_each_le_90_chars(lib):
    for card in lib.cards:
        assert card.sumber_panduan.strip(), card.id
        assert 3 <= len(card.aksi) <= 5, card.id
        assert all(len(a) <= 90 for a in card.aksi), card.id


def test_sms_ringkas_le_70(lib):
    for card in lib.cards:
        assert len(card.sms_ringkas) <= 70 and card.sms_ringkas.isascii(), card.id


def test_no_card_claims_pvmbg_authorship(lib):
    for card in lib.cards:
        text = " ".join([card.judul, card.sms_ringkas, *card.aksi]).lower()
        assert "pvmbg merekomendasikan" not in text, card.id


def test_siaga_krb3_relawan_mentions_vulnerable_and_livestock(lib):
    text = " ".join(lib.select("volcano", 3, "KRB3", "RELAWAN").aksi).lower()
    assert "rentan" in text and "ternak" in text
