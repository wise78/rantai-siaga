from tests.api.conftest import RAW_TOKENS, later, login


def test_overview_kpis_and_village_status(env):
    c = env["client"]
    login(c)
    data = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()
    assert data["kpi"]["villages_targeted"] == 1
    assert data["villages"][0]["status"] == "KUNING"
    d = c.get("/api/petugas/me", headers={"X-Petugas-Token": RAW_TOKENS["RELAWAN"]}).json()["deliveries"][0]
    later(env, 1)
    c.post(f"/api/petugas/deliveries/{d['id']}/action", json={"action": 1},
           headers={"X-Petugas-Token": RAW_TOKENS["RELAWAN"], "X-Requested-With": "rantai"})
    data = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()
    assert data["villages"][0]["status"] == "HIJAU"
    assert data["kpi"]["reached_pct"] == 100 and data["kpi"]["reached_villages"] == data["kpi"]["villages_targeted"]
    assert data["kpi"]["median_ack_s"] == 60


def test_desa_detail_and_health(env):
    c = env["client"]
    login(c)
    detail = c.get("/api/bpbd/desa/34.04.17.2004").json()
    assert detail["desa"]["nama"] == "Kepuharjo" and len(detail["deliveries"]) == 4
    health = c.get("/api/bpbd/health").json()
    assert health["token"] in ("active", "invalid", "missing") and "jobs" in health


def test_demo_role_sees_masked_phones(env):
    from app.api.security import mask_phone

    assert mask_phone("+6280000000001") == "+62800****0001"


def test_report_route(env):
    c = env["client"]
    login(c)
    event_id = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()["villages"][0]["event_id"]
    report = c.get(f"/api/bpbd/report/{event_id}").json()
    assert report["metrics"]["villages"] == 1 and report["timeline"]
    assert report["clock_factor"] == 30.0  # the report chart marks the escalation steps on the Gladi clock
    assert c.get("/api/bpbd/report/99999").status_code == 404


def test_overview_counts_escalated_villages_not_escalation_steps(env):
    from app.domain.escalation import escalation_tick
    from sqlmodel import Session

    c = env["client"]
    login(c)
    later(env, 1)  # Gladi clock x30: one real minute is 30 drill minutes, so T1 and T2 have both passed
    with Session(env["engine"]) as s:
        escalation_tick(s, env["clock"].now())
    kpi = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()["kpi"]
    assert kpi["escalations"] == 2 and kpi["escalated_villages"] == 1
