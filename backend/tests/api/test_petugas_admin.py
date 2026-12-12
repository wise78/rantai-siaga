"""BPBD registers the real people who receive the cards: a form, a personal link shown once, a push topic."""

from app.domain.delivery import create_alerts_and_deliveries
from app.domain.targeting import Target
from app.models import Contact, HazardEvent
from sqlmodel import Session, select

from tests.api.conftest import CSRF, login
from tests.conftest import T0

KODE = "34.04.17.2004"
BODY = {"kode_desa": KODE, "role": "KADES", "nama": "Pak Budi", "phone": "0812-3456-7890"}


def register(env, **over):
    return env["client"].post("/api/admin/petugas", json={**BODY, **over}, headers=CSRF)


def register_link(env, person) -> str:
    return env["client"].post(f"/api/admin/contacts/{person['id']}/relink", headers=CSRF).json()["link"]


def token_of(link: str) -> dict:
    return {"X-Petugas-Token": link.removeprefix("/d/")}


def test_admin_registers_a_petugas_who_can_open_the_personal_link(env):
    login(env["client"])
    resp = register(env)
    assert resp.status_code == 200
    data = resp.json()
    assert data["petugas"]["phone"] == "+6281234567890" and data["petugas"]["nama"] == "Pak Budi"
    assert data["link"].startswith("/d/") and len(data["link"]) > 20
    me = env["client"].get("/api/petugas/me", headers=token_of(data["link"]))
    assert me.status_code == 200 and me.json()["contact"] == {"id": data["petugas"]["id"], "nama": "Pak Budi",
                                                              "role": "KADES", "is_simulated": False}


def test_registration_is_for_admins_only(env):
    assert register(env).status_code == 401
    login(env["client"], "juri", "juri-pass-123")
    assert register(env).status_code == 403
    login(env["client"])
    assert env["client"].post("/api/admin/petugas", json=BODY).status_code == 403  # no CSRF header


def test_registration_rejects_what_cannot_be_reached_or_placed(env):
    login(env["client"])
    for bad in ({"phone": "12345"}, {"phone": "021-5551234"}, {"role": "WARGA"}, {"nama": "  "},
                {"kode_desa": "99.99.99.9999"}):
        assert register(env, **bad).status_code == 422, bad


def test_one_active_number_belongs_to_one_person(env):
    login(env["client"])
    assert register(env).status_code == 200
    assert register(env, nama="Orang lain", phone="+62 812 3456 7890").status_code == 409
    first = env["client"].get("/api/bpbd/petugas").json()[0]["id"]
    assert env["client"].post(f"/api/admin/contacts/{first}/revoke", headers=CSRF).status_code == 200
    assert register(env, nama="Pengganti").status_code == 200  # a revoked number can be given again


def test_list_shows_only_registered_people_and_hides_secrets_from_judges(env):
    login(env["client"])
    register(env)
    rows = env["client"].get("/api/bpbd/petugas").json()
    assert [r["nama"] for r in rows] == ["Pak Budi"]  # the six simulated contacts are not listed
    assert rows[0]["phone"] == "+6281234567890" and rows[0]["desa"] == "Kepuharjo" and rows[0]["active"] is True
    login(env["client"], "juri", "juri-pass-123")
    seen = env["client"].get("/api/bpbd/petugas").json()[0]
    assert "****" in seen["phone"] and seen["phone"] != rows[0]["phone"]
    assert "ntfy_topic" not in seen and "link" not in seen


def test_each_petugas_gets_their_own_secret_push_topic_when_ntfy_is_on(env):
    login(env["client"])
    assert register(env).json()["ntfy"] is None  # ntfy not configured: say nothing rather than show a dead server
    env["settings"].ntfy_url = "http://127.0.0.1:2586"
    a = register(env, phone="0812-0000-0001").json()
    b = register(env, nama="Bu Sari", role="RELAWAN", phone="0812-0000-0002").json()
    assert a["ntfy"]["server"] == f"{env['settings'].public_base_url}/ntfy"
    assert a["ntfy"]["topic"].startswith("rs_") and len(a["ntfy"]["topic"]) == 35
    assert a["ntfy"]["topic"] != b["ntfy"]["topic"]
    with Session(env["engine"]) as s:
        assert s.get(Contact, a["petugas"]["id"]).ntfy_topic == a["ntfy"]["topic"]
    listed = {r["id"]: r for r in env["client"].get("/api/bpbd/petugas").json()}[a["petugas"]["id"]]
    assert listed["ntfy_topic"] == a["ntfy"]["topic"] and listed["ntfy_server"] == a["ntfy"]["server"]


def test_a_registered_person_is_in_the_next_alert_of_their_village(env, cards):
    login(env["client"])
    person = register(env, role="RELAWAN").json()["petugas"]
    with Session(env["engine"]) as s:
        event = s.exec(select(HazardEvent)).first()
        create_alerts_and_deliveries(s, event, [Target(KODE, "KRB3", "x")], cards, T0, "live")
    inbox = env["client"].get("/api/petugas/me", headers=token_of(register_link(env, person))).json()
    assert inbox["deliveries"], "the new petugas should have a card"


def test_relink_replaces_the_old_link_and_only_for_registered_people(env):
    login(env["client"])
    first = register(env).json()
    new = env["client"].post(f"/api/admin/contacts/{first['petugas']['id']}/relink", headers=CSRF).json()["link"]
    assert new != first["link"]
    assert env["client"].get("/api/petugas/me", headers=token_of(first["link"])).status_code == 401
    assert env["client"].get("/api/petugas/me", headers=token_of(new)).status_code == 200
    simulated = env["contacts"]["KADES"].id
    assert env["client"].post(f"/api/admin/contacts/{simulated}/relink", headers=CSRF).status_code == 404
