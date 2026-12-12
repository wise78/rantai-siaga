from tests.api.conftest import CSRF, login


def test_gateway_requires_bearer(env):
    c = env["client"]
    assert c.get("/api/sms-gateway/outbox").status_code == 401
    assert c.get("/api/sms-gateway/outbox", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert c.get("/api/sms-gateway/outbox", headers={"Authorization": "Bearer gw-secret-123456"}).status_code == 200


def test_gateway_inbox_never_touches_drill_deliveries(env):
    c = env["client"]
    phone = env["contacts"]["KADES"].phone  # this contact only has drill deliveries
    resp = c.post("/api/sms-gateway/inbox", json={"phone": phone, "text": "1"},
                  headers={"Authorization": "Bearer gw-secret-123456"})
    assert resp.json()["result"] == "ignored"


def test_sim_sms_lists_and_replies_for_drill(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    listing = c.get(f"/api/sim/sms?drill_run_id={env['drill']}").json()
    assert len(listing["outbox"]) == 4 and listing["outbox"][0]["body"].startswith("[LATIHAN]")
    phone = env["contacts"]["RELAWAN"].phone
    resp = c.post("/api/sim/sms/reply", json={"phone": phone, "text": "9", "drill_run_id": env["drill"]}, headers=CSRF)
    assert resp.json()["result"] == "applied"
    overview = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()
    assert overview["help_queue"][0]["kode"] == "34.04.17.2004"


def test_demo_role_cannot_list_real_sms(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    assert c.get("/api/sim/sms?drill_run_id=0").status_code == 403


def test_sim_sms_names_who_each_phone_belongs_to(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    people = c.get(f"/api/sim/sms?drill_run_id={env['drill']}").json()["people"]
    assert people[env["contacts"]["RELAWAN"].phone] == {"desa": "Kepuharjo", "kecamatan": "Cangkringan", "role": "RELAWAN"}
