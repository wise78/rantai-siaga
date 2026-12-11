from tests.api.conftest import CSRF, login


def test_login_sets_httponly_samesite_cookie(env):
    resp = login(env["client"])
    assert resp.status_code == 200
    cookie = resp.headers["set-cookie"].lower()
    assert "rs_session=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    me = env["client"].get("/api/auth/me")
    assert me.json() == {"username": "admin", "role": "admin"}


def test_wrong_password_401(env):
    assert login(env["client"], password="nope").status_code == 401


def test_lockout_after_5_failures(env):
    for _ in range(5):
        assert login(env["client"], password="wrong").status_code == 401
    assert login(env["client"]).status_code == 423  # locked even with the right password


def test_post_without_csrf_header_403(env):
    resp = env["client"].post("/api/auth/login", json={"username": "admin", "password": "admin-pass-123"})
    assert resp.status_code == 403
    resp = env["client"].post("/api/auth/login", json={"username": "admin", "password": "admin-pass-123"},
                              headers={**CSRF, "Origin": "https://evil.example"})
    assert resp.status_code == 403


def test_demo_role_cannot_call_admin_routes_403(env):
    login(env["client"], "juri", "juri-pass-123")
    kades = env["contacts"]["KADES"]
    assert env["client"].post(f"/api/admin/contacts/{kades.id}/revoke", headers=CSRF).status_code == 403
    assert env["client"].get("/api/bpbd/overview").status_code == 200


def test_bpbd_routes_require_session(env):
    assert env["client"].get("/api/bpbd/overview").status_code == 401


def test_healthz_never_contains_token(env):
    body = env["client"].get("/healthz").text
    assert '"db":"ok"' in body.replace(" ", "")
    assert "x" * 40 not in body and "gw-secret" not in body
    assert '"token"' in body


def test_security_headers_present(env):
    resp = env["client"].get("/healthz")
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"


def test_lockout_is_per_client_so_one_guesser_cannot_lock_out_the_judges(env):
    # Re-graded minor: shared accounts (juri) must stay usable for others while one client is locked out
    from fastapi.testclient import TestClient

    app = env["client"].app
    guesser = TestClient(app, base_url="http://localhost", client=("203.0.113.9", 5000))
    judge = TestClient(app, base_url="http://localhost", client=("198.51.100.7", 5000))
    for _ in range(5):
        assert login(guesser, "juri", "wrong").status_code == 401
    assert login(guesser, "juri", "juri-pass-123").status_code == 423
    assert login(judge, "juri", "juri-pass-123").status_code == 200


def test_distributed_guessing_still_locks_the_account(env):
    # Security review of the per-client lockout: many IPs must not get unlimited guesses at one account
    from app.api.security import ACCOUNT_LOCK_AFTER, LOCKOUT_AFTER
    from fastapi.testclient import TestClient

    app = env["client"].app
    clients_needed = -(-ACCOUNT_LOCK_AFTER // LOCKOUT_AFTER)
    for i in range(clients_needed):
        bot = TestClient(app, base_url="http://localhost", client=(f"203.0.113.{i + 1}", 5000))
        for _ in range(LOCKOUT_AFTER):
            login(bot, "juri", "wrong")
    fresh = TestClient(app, base_url="http://localhost", client=("198.51.100.7", 5000))
    assert login(fresh, "juri", "juri-pass-123").status_code == 423
