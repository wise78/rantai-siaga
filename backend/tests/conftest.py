from datetime import UTC, datetime

import pytest
from app.db import init_db
from app.domain.cards import Card, CardLibrary
from app.models import Contact, Desa, HazardEvent
from sqlmodel import Session

T0 = datetime(2026, 12, 11, 7, 0, tzinfo=UTC)
ROLES = ["KADES", "RELAWAN", "NAKES", "TAKMIR"]


@pytest.fixture
def db(tmp_path):
    engine = init_db(str(tmp_path / "t.db"))
    with Session(engine, expire_on_commit=False) as s:
        yield s


@pytest.fixture
def cards():
    lib = []
    for zone in ("KRB3", "KRB2_1", "PENERIMA"):
        for role in ROLES:
            lib.append(Card(f"volcano-3-{zone}-{role}", "volcano", 3, zone, role, "Judul",
                            ("Aksi satu", "Aksi dua", "Aksi tiga"), "Data & siapkan evakuasi kel. rentan",
                            "Renkon Erupsi Merapi Sleman 2020"))
    return CardLibrary(lib)


@pytest.fixture
def village(db):
    db.add(Desa(kode="34.04.17.2004", nama="Kepuharjo", kecamatan="Cangkringan", kabupaten="Kabupaten Sleman",
                area="merapi", lat=-7.6, lng=110.45))
    contacts = []
    for i, role in enumerate([*ROLES, "CADANGAN", "CAMAT"]):
        c = Contact(kode_desa="34.04.17.2004", role=role, nama=f"Petugas Simulasi {i:03d}",
                    phone=f"+628000000{i:04d}", access_token_hash=f"h{i}")
        db.add(c)
        contacts.append(c)
    db.commit()
    return contacts


@pytest.fixture
def merapi_event(db):
    event = HazardEvent(kind="VOLCANO_LEVEL", source_ref="MER:3:2020-11-05", volcano_code="MER", level=3,
                        status_text="Level III (Siaga)", title="Gunung Merapi: Level III (Siaga)",
                        rekomendasi_asli="1. Rekomendasi asli", fetched_at=T0)
    db.add(event)
    db.commit()
    return event
