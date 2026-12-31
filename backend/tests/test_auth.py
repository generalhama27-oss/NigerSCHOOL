import pyotp
from sqlalchemy import text

from tests.conftest import PWD, REMOTE, bearer, login, uid


def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_login_local_and_me(client):
    r = login(client, "teacher")
    assert r.status_code == 200 and r.json()["access_mode"] == "local" and r.json()["roles"] == ["teacher"]
    me = client.get("/api/v1/me", headers=bearer(r))
    assert me.status_code == 200 and me.json()["username"] == "teacher" and me.json()["mfa_enabled"] is False


def test_wrong_password_and_unknown_user_look_the_same(client):
    a, b = login(client, "teacher", "mauvais"), login(client, "inconnu", "mauvais")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_lockout_after_five_failures(client):
    for _ in range(5):
        assert login(client, "lock1", "mauvais").status_code == 401
    assert login(client, "lock1").status_code == 429


def test_api_account_cannot_bypass_isolation(client):
    from app.db.session import get_engine

    with get_engine().connect() as c:
        assert c.execute(text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user")).scalar() is False
        assert c.execute(text("SELECT count(*) FROM users")).scalar() == 0  # sans établissement, rien n'est visible


def test_remote_staff_needs_enrolled_mfa(client):
    r = login(client, "teacher2", remote=True)
    assert r.status_code == 403 and r.json()["detail"] == "mfa_enrollment_required"


def test_mfa_enrollment_and_remote_login(client):
    local = login(client, "direction_otp")
    h = bearer(local)
    assert client.post("/api/v1/auth/mfa/setup", headers={**h, **REMOTE}).status_code in (401, 403)  # pas à distance
    secret = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
    assert client.post("/api/v1/auth/mfa/enable", headers=h, json={"code": "invalid"}).status_code == 422
    activation = pyotp.TOTP(secret).now()
    codes = client.post("/api/v1/auth/mfa/enable", headers=h, json={"code": activation}).json()["recovery_codes"]
    assert len(codes) == 10
    assert login(client, "direction_otp", remote=True).json()["detail"] == "otp_required"
    assert login(client, "direction_otp", remote=True, otp="invalid").json()["detail"] == "invalid_otp"
    assert login(client, "direction_otp", remote=True, otp=activation).status_code == 401
    import time
    fresh = pyotp.TOTP(secret).at(int(time.time()) + 30)
    ok = login(client, "direction_otp", remote=True, otp=fresh)
    assert login(client, "direction_otp", remote=True, otp=fresh).status_code == 401
    assert ok.status_code == 200 and ok.json()["access_mode"] == "remote"
    assert client.get("/api/v1/me", headers=bearer(ok, remote=True)).status_code == 200
    first = login(client, "direction_otp", remote=True, otp=codes[0])
    assert first.status_code == 200
    assert login(client, "direction_otp", remote=True, otp=codes[0]).status_code == 401  # code de secours à usage unique
    assert client.get("/api/v1/me", headers=bearer(ok)).json()["mfa_enabled"] is True  # un jeton distant sert aussi sur place


def test_remote_parent_needs_no_otp(client):
    r = login(client, "parent", remote=True)
    assert r.status_code == 200
    assert client.get("/api/v1/me", headers=bearer(r, remote=True)).status_code == 200


def test_local_staff_token_refused_remotely(client):
    r = login(client, "secretariat")
    assert client.get("/api/v1/me", headers=bearer(r, remote=True)).json()["detail"] == "remote_login_required"
    assert client.post("/api/v1/auth/refresh", headers=REMOTE, json={"refresh_token": r.json()["refresh_token"]}).json()["detail"] == "remote_login_required"


def test_refresh_rotation_and_reuse_detection(client):
    r = login(client, "tmp").json()
    new = client.post("/api/v1/auth/refresh", json={"refresh_token": r["refresh_token"]})
    assert new.status_code == 200
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": r["refresh_token"]})
    assert replay.json()["detail"] == "refresh_reuse_detected"
    # la session volée est fermée : le jeton neuf ne marche plus non plus
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": new.json()["refresh_token"]}).status_code == 401


def test_logout_revokes_refresh_token(client):
    r = login(client, "parent").json()
    assert client.post("/api/v1/auth/logout", json={"refresh_token": r["refresh_token"]}).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": r["refresh_token"]}).status_code == 401


def test_inactive_user_loses_access_immediately(client, owner):
    r = login(client, "tmp")
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_active=false WHERE username='tmp'"))
    assert client.get("/api/v1/me", headers=bearer(r)).status_code == 401
    assert login(client, "tmp").status_code == 401
    with owner.begin() as c:
        c.execute(text("UPDATE users SET is_active=true WHERE username='tmp'"))


def test_password_reset_by_secretariat_for_student(client, owner, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "student_access_v2", True)
    sec = bearer(login(client, "secretariat"))
    student_id = owner.connect().execute(text("SELECT id FROM users WHERE username='student1'")).scalar_one()
    r = client.post(f"/api/v1/users/{student_id}/reset-password", headers=sec)
    assert r.status_code == 200
    temp = r.json()["temporary_password"]
    first = login(client, "student1", temp)
    assert first.status_code == 200 and first.json()["must_change_password"] is True
    assert client.get("/api/v1/me", headers=bearer(first)).json()["detail"] == "password_change_required"
    assert client.post("/api/v1/auth/change-password", headers=bearer(first), json={"current_password": temp, "new_password": "court"}).status_code == 422
    done = client.post("/api/v1/auth/change-password", headers=bearer(first), json={"current_password": temp, "new_password": "NouveauSecret#77"})
    assert done.status_code == 200 and done.json()["must_change_password"] is False
    assert client.get("/api/v1/me", headers=bearer(done)).status_code == 200
    assert login(client, "student1", temp).status_code == 401
    with owner.connect() as c:
        assert c.execute(text("SELECT count(*) FROM audit_logs WHERE action='password_reset' AND entity_id=:u"), {"u": student_id}).scalar() == 1


def test_secretariat_cannot_reset_a_teacher_but_direction_can(client, owner):
    target = owner.connect().execute(text("SELECT id FROM users WHERE username='teacher2'")).scalar_one()
    url = f"/api/v1/users/{target}/reset-password"
    assert client.post(url, headers=bearer(login(client, "secretariat"))).status_code == 403
    assert client.post(url, headers=bearer(login(client, "teacher"))).status_code == 403
    assert client.post(url, headers=bearer(login(client, "direction"))).status_code == 200


def test_other_establishment_is_invisible(client, owner):
    target = owner.connect().execute(text("SELECT id FROM users WHERE username='parent'")).scalar_one()
    r = client.post(f"/api/v1/users/{target}/reset-password", headers=bearer(login(client, "directionB")))
    assert r.status_code == 404


def test_untrusted_access_defaults_to_remote():
    from starlette.requests import Request
    from app.core.context import access_mode
    for values in [[], [b"unknown"], [b"local", b"remote"], [b"local", b"local"]]:
        request = Request({"type": "http", "headers": [(b"x-access", v) for v in values]})
        assert access_mode(request) == "remote"


def test_student_disabled_in_v1(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "student_access_v2", False)
    assert login(client, "student_v1").status_code == 403
