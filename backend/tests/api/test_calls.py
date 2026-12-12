"""BPBD phone calls to a village that has not answered: the outcome is recorded, so the chain does not stop at the phone."""

from app.domain.escalation import escalation_tick
from app.models import Alert
from sqlmodel import Session, select

from tests.api.conftest import CSRF, later, login


def _escalate(env):
    later(env, 1)  # Gladi clock x30: T1 and T2 passed, so the village is on the phone list
    with Session(env["engine"]) as s:
        escalation_tick(s, env["clock"].now())
    return env["client"].get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()


def _alert_id(env) -> int:
    with Session(env["engine"]) as s:
        return s.exec(select(Alert)).first().id


def test_an_unanswered_call_is_recorded_and_the_village_stays_on_the_list(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    assert _escalate(env)["phone_queue"][0]["last_call"] is None
    r = c.post(f"/api/bpbd/alerts/{_alert_id(env)}/call", json={"outcome": "TIDAK_DIANGKAT"}, headers=CSRF)
    assert r.status_code == 200
    data = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()
    assert data["phone_queue"][0]["last_call"]["outcome"] == "TIDAK_DIANGKAT"
    assert data["phone_queue"][0]["call_count"] == 1
    assert data["villages"][0]["status"] == "MERAH"


def test_a_connected_call_closes_the_chain_for_that_village(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    _escalate(env)
    c.post(f"/api/bpbd/alerts/{_alert_id(env)}/call", json={"outcome": "TERSAMBUNG"}, headers=CSRF)
    data = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()
    assert data["villages"][0]["status"] == "HIJAU" and data["villages"][0]["phone_confirmed"] is True
    assert data["phone_queue"] == []
    assert data["kpi"]["reached_pct"] == 100 and data["kpi"]["phone_confirmed"] == 1
    assert data["kpi"]["median_ack_s"] is None  # a phone call is not a petugas confirmation time
    event_id = data["villages"][0]["event_id"]
    report = c.get(f"/api/bpbd/report/{event_id}").json()
    assert report["villages"][0]["phone_confirmed_at"] is not None
    assert any("Telepon BPBD" in t["what"] and "tersambung" in t["what"] for t in report["timeline"])


def test_a_connected_call_stops_further_escalation(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    later(env, 0.6)  # past T1 only (18 drill minutes)
    with Session(env["engine"]) as s:
        escalation_tick(s, env["clock"].now())
    c.post(f"/api/bpbd/alerts/{_alert_id(env)}/call", json={"outcome": "TERSAMBUNG"}, headers=CSRF)
    later(env, 2)
    with Session(env["engine"]) as s:
        escalation_tick(s, env["clock"].now())
        assert s.exec(select(Alert)).first().escalation_level == 1


def test_call_endpoint_validates_and_guards(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    alert = _alert_id(env)
    assert c.post(f"/api/bpbd/alerts/{alert}/call", json={"outcome": "TERSAMBUNG"}).status_code == 403  # no CSRF header
    assert c.post(f"/api/bpbd/alerts/{alert}/call", json={"outcome": "SIAP"}, headers=CSRF).status_code == 422
    assert c.post("/api/bpbd/alerts/99999/call", json={"outcome": "TERSAMBUNG"}, headers=CSRF).status_code == 404
    login(c, "admin", "admin-pass-123")  # the drill belongs to juri; admin may act on any
    assert c.post(f"/api/bpbd/alerts/{alert}/call", json={"outcome": "NOMOR_SALAH"}, headers=CSRF).status_code == 200


def test_runs_list_names_the_scenario_so_a_second_device_can_pick_it_up(env):
    c = env["client"]
    login(c, "juri", "juri-pass-123")
    runs = c.get("/api/gladi/runs").json()
    assert runs[0]["id"] == env["drill"] and runs[0]["ended_at"] is None
    assert runs[0]["judul"] == "Gladi: Gunung Merapi Level III (Siaga)"
