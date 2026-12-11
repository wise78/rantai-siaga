from tests.api.conftest import login


def test_stream_requires_session(env):
    assert env["client"].get("/api/stream").status_code == 401


def test_stream_resumes_from_last_event_id(env):
    c = env["client"]
    login(c)
    first = c.get(f"/api/stream?drill_run_id={env['drill']}").text
    ids = [int(line[4:]) for line in first.splitlines() if line.startswith("id: ")]
    assert len(ids) >= 2
    resumed = c.get(f"/api/stream?drill_run_id={env['drill']}", headers={"Last-Event-ID": str(ids[-2])}).text
    assert [int(line[4:]) for line in resumed.splitlines() if line.startswith("id: ")] == [ids[-1]]
