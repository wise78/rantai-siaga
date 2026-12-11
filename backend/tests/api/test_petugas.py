from app.models import Contact, Delivery
from sqlmodel import Session, select

from tests.api.conftest import CSRF, RAW_TOKENS, login, sha


def hdr(role="KADES"):
    return {"X-Petugas-Token": RAW_TOKENS[role], **CSRF}


def test_petugas_me_lists_cards_with_attribution(env):
    resp = env["client"].get("/api/petugas/me", headers=hdr())
    assert resp.status_code == 200
    data = resp.json()
    assert data["contact"]["role"] == "KADES" and data["desa"]["nama"] == "Kepuharjo"
    item = data["deliveries"][0]
    assert item["event"]["status_text"] == "Level III (Siaga)"
    assert item["event"]["rekomendasi_asli"] == "1. Asli"
    assert "Sumber: MAGMA Indonesia, PVMBG" in item["attribution"]
    assert item["is_drill"] is True and item["card"]["aksi"]


def test_petugas_action_moves_state(env):
    delivery = env["client"].get("/api/petugas/me", headers=hdr()).json()["deliveries"][0]
    resp = env["client"].post(f"/api/petugas/deliveries/{delivery['id']}/action", json={"action": 1}, headers=hdr())
    assert resp.status_code == 200 and resp.json()["state"] == "DITERIMA"


def test_revoked_petugas_token_401(env):
    with Session(env["engine"]) as s:
        c = s.exec(select(Contact).where(Contact.access_token_hash == sha(RAW_TOKENS["KADES"]))).one()
        c.active = False
        s.add(c)
        s.commit()
    assert env["client"].get("/api/petugas/me", headers=hdr()).status_code == 401
    assert env["client"].get("/api/petugas/me", headers={"X-Petugas-Token": "bogus"}).status_code == 401


def test_petugas_cannot_read_other_contact_404(env):
    other = env["client"].get("/api/petugas/me", headers=hdr("RELAWAN")).json()["deliveries"][0]["id"]
    resp = env["client"].post(f"/api/petugas/deliveries/{other}/action", json={"action": 1}, headers=hdr("KADES"))
    assert resp.status_code == 404


def test_action_value_validated(env):
    delivery = env["client"].get("/api/petugas/me", headers=hdr()).json()["deliveries"][0]
    resp = env["client"].post(f"/api/petugas/deliveries/{delivery['id']}/action", json={"action": 5}, headers=hdr())
    assert resp.status_code == 422


def test_ack_token_one_time_409_on_reuse(env):
    with Session(env["engine"]) as s:
        d = s.exec(select(Delivery).where(Delivery.role == "TAKMIR")).one()
        d.ack_token_hash = sha("ack-raw-token-xyz")
        s.add(d)
        s.commit()
    assert env["client"].post("/api/ack/ack-raw-token-xyz?a=1").status_code == 200
    assert env["client"].post("/api/ack/ack-raw-token-xyz?a=1").status_code == 409
    assert env["client"].post("/api/ack/unknown-token?a=1").status_code == 404


def test_admin_can_revoke_contact(env):
    login(env["client"])
    kades = env["contacts"]["KADES"]
    assert env["client"].post(f"/api/admin/contacts/{kades.id}/revoke", headers=CSRF).status_code == 200
    assert env["client"].get("/api/petugas/me", headers=hdr()).status_code == 401


def test_petugas_toa_script_for_own_delivery(env):
    delivery = env["client"].get("/api/petugas/me", headers=hdr()).json()["deliveries"][0]
    resp = env["client"].get(f"/api/petugas/deliveries/{delivery['id']}/toa", headers=hdr())
    text = resp.json()["text"]  # env event is a drill: the script opens with the LATIHAN line
    assert resp.status_code == 200 and text.startswith("LATIHAN") and "Perhatian, perhatian." in text
    other = env["client"].get("/api/petugas/me", headers=hdr("RELAWAN")).json()["deliveries"][0]["id"]
    assert env["client"].get(f"/api/petugas/deliveries/{other}/toa", headers=hdr()).status_code == 404
