"""Passwordless admin login switch: opt-in, token issue and default-off safety."""

from app.core.config import settings


def test_login_options_report_passwordless_switch(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_passwordless_login", False)
    response = client.get("/api/auth/login-options")
    assert response.status_code == 200
    assert response.json()["data"]["passwordless"] is False

    monkeypatch.setattr(settings, "enable_passwordless_login", True)
    response = client.get("/api/auth/login-options")
    assert response.status_code == 200
    assert response.json()["data"]["passwordless"] is True


def test_passwordless_login_disabled_returns_403(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_passwordless_login", False)
    response = client.post("/api/auth/passwordless-login")
    assert response.status_code == 403
    assert response.json()["detail"] == "免密登录未开启"


def test_passwordless_login_issues_admin_token_when_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_passwordless_login", True)
    response = client.post("/api/auth/passwordless-login")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["user"]["username"] == "admin"
    assert data["user"]["role"] == "admin"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["data"]["username"] == "admin"
