from app.config import Settings


def test_settings_defaults_and_secret_masking(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no .env here
    for key in ("MAGMA_MODE", "WATCHED_VOLCANOES", "MAGMA_SECRET_KEY"):
        monkeypatch.delenv(key, raising=False)

    s = Settings()

    assert s.magma_mode == "replay"
    assert s.watched_volcanoes == ["MER", "SLA"]
    assert s.magma_base_url == "https://vsi.esdm.go.id/data"
    assert s.delivery_mode == "demo"
    assert "s3cr3t-VALUE" not in repr(Settings(magma_secret_key="s3cr3t-VALUE"))


def test_watched_volcanoes_parsed_from_csv_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WATCHED_VOLCANOES", "MER, SLA ,KRA")

    assert Settings().watched_volcanoes == ["MER", "SLA", "KRA"]
