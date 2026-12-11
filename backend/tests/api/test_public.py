from datetime import timedelta


def test_public_status_includes_attribution_and_stale_flag(env):
    c = env["client"]
    data = c.get("/api/public/status").json()
    mer = next(v for v in data["volcanoes"] if v["code"] == "MER")
    assert mer["stale"] is False
    assert mer["attribution"].startswith("Sumber: MAGMA Indonesia, PVMBG")
    assert "bukan kanal peringatan resmi PVMBG" in mer["attribution"]
    env["clock"].advance(timedelta(minutes=31).total_seconds())
    mer = next(v for v in c.get("/api/public/status").json()["volcanoes"] if v["code"] == "MER")
    assert mer["stale"] is True


def test_public_status_text_verbatim_from_snapshot(env):
    mer = next(v for v in env["client"].get("/api/public/status").json()["volcanoes"] if v["code"] == "MER")
    assert mer["status_text"] == "Level III (Siaga)"
    assert mer["rekomendasi"] == "1. Asli\r\n2. Dua"
