"""Post-event report: one row per village (sent, first confirmation, status) so a reader sees the chain at a glance."""

from tests.api.conftest import RAW_TOKENS, login


def test_report_has_one_summary_row_per_village(env):
    c = env["client"]
    login(c)
    event_id = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()["villages"][0]["event_id"]
    rows = c.get(f"/api/bpbd/report/{event_id}").json()["villages"]
    assert len(rows) == 1
    row = rows[0]
    assert row["nama"] == "Kepuharjo" and row["kecamatan"] == "Cangkringan" and row["zone"] == "KRB3"
    assert row["first_sent_at"] is not None and row["first_ack_at"] is None
    assert row["status"] == "KUNING"


def test_report_summary_shows_first_confirmation(env):
    c = env["client"]
    login(c)
    me = c.get("/api/petugas/me", headers={"X-Petugas-Token": RAW_TOKENS["RELAWAN"]}).json()
    delivery = me["deliveries"][0]["id"]
    c.post(f"/api/petugas/deliveries/{delivery}/action", json={"action": 1},
           headers={"X-Petugas-Token": RAW_TOKENS["RELAWAN"], "X-Requested-With": "rantai"})
    event_id = c.get(f"/api/bpbd/overview?drill_run_id={env['drill']}").json()["villages"][0]["event_id"]
    row = c.get(f"/api/bpbd/report/{event_id}").json()["villages"][0]
    assert row["first_ack_at"] is not None and row["status"] == "HIJAU"
