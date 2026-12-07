from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _clear_limits():
    from app.routers.auth import forgot_limiter
    forgot_limiter.hits.clear()


def register(c: TestClient, email="owner@example.com", password="password123"):
    r = c.post("/api/auth/register", json={"email": email, "password": password, "name": "Owner", "org_name": "Grace"})
    assert r.status_code == 200, r.text
    return r.json()


def add_member(c: TestClient, email, role="member"):
    r = c.post("/api/org/members", json={"email": email, "name": email.split("@")[0], "password": "temp-pass-1", "role": role})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def login(c: TestClient, email, password):
    return c.post("/api/auth/login", json={"email": email, "password": password})


def enable_email(monkeypatch):
    """Pretend SMTP is configured and capture outgoing reset emails instead of sending them."""
    from app import password_reset as pr
    from app.config import get_settings
    s = get_settings()
    for k, v in {"smtp_host": "smtp.example.com", "smtp_from": "noreply@example.com",
                 "public_url": "http://church.local:3100"}.items():
        monkeypatch.setattr(s, k, v)
    sent = []
    monkeypatch.setattr(pr, "send_reset_email", lambda to, name, url, minutes: sent.append((to, url)))
    return sent


def token_from(url: str) -> str:
    return parse_qs(urlparse(url).query)["token"][0]


def test_forgot_password_does_not_reveal_accounts_and_notifies_admins(client):
    register(client)
    member = add_member(client, "media@example.com")
    client.post("/api/auth/logout")
    known = client.post("/api/auth/forgot-password", json={"email": "media@example.com"})
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json() == {"ok": True, "email_configured": False}
    # the owner gets a notification pointing to the Team page
    login(client, "owner@example.com", "password123")
    notes = client.get("/api/notifications").json()["items"]
    assert any(n["title"] == "Password reset requested" and n["link"] == "/team" for n in notes)
    assert member


def test_email_reset_link_is_single_use_and_signs_out_everywhere(client, monkeypatch):
    sent = enable_email(monkeypatch)
    register(client)
    other = TestClient(client.app)  # a second signed-in browser
    assert login(other, "owner@example.com", "password123").status_code == 200
    client.post("/api/auth/logout")

    assert client.post("/api/auth/forgot-password", json={"email": "Owner@Example.com"}).json()["email_configured"]
    assert len(sent) == 1 and sent[0][0] == "owner@example.com"
    assert sent[0][1].startswith("http://church.local:3100/reset-password?token=")
    token = token_from(sent[0][1])

    info = client.get(f"/api/auth/reset-password/{token}")
    assert info.status_code == 200 and info.json()["email"].startswith("o") and "example.com" in info.json()["email"]
    assert "owner@" not in info.json()["email"]  # masked

    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "short"}).status_code == 422
    r = client.post("/api/auth/reset-password", json={"token": token, "new_password": "brand-new-pass"})
    assert r.status_code == 200, r.text
    # single use
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "another-pass-1"}).status_code == 400
    assert client.get(f"/api/auth/reset-password/{token}").status_code == 404
    # the other session was signed out; old password no longer works, new one does
    assert other.get("/api/auth/me").status_code == 401
    assert login(client, "owner@example.com", "password123").status_code == 401
    assert login(client, "owner@example.com", "brand-new-pass").status_code == 200


def test_new_request_cancels_older_link(client, monkeypatch):
    sent = enable_email(monkeypatch)
    register(client)
    client.post("/api/auth/forgot-password", json={"email": "owner@example.com"})
    client.post("/api/auth/forgot-password", json={"email": "owner@example.com"})
    first, second = token_from(sent[0][1]), token_from(sent[1][1])
    assert client.get(f"/api/auth/reset-password/{first}").status_code == 404
    assert client.get(f"/api/auth/reset-password/{second}").status_code == 200


def test_expired_link_is_rejected(client, monkeypatch):
    sent = enable_email(monkeypatch)
    register(client)
    client.post("/api/auth/forgot-password", json={"email": "owner@example.com"})
    token = token_from(sent[0][1])
    from app.db import SessionLocal
    from app.models import PasswordReset, utcnow
    with SessionLocal() as db:
        for row in db.query(PasswordReset).all():
            row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "brand-new-pass"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": "x" * 40, "new_password": "brand-new-pass"}).status_code == 400


def test_admin_reset_link_rules(client):
    owner = register(client)["user"]["id"]
    member = add_member(client, "media@example.com")
    admin = add_member(client, "admin@example.com", role="admin")

    # owner can make links for members and admins, not for themself
    r = client.post(f"/api/org/members/{member}/reset-link")
    assert r.status_code == 200 and r.json()["path"].startswith("/reset-password?token=")
    member_token = r.json()["token"]
    assert client.post(f"/api/org/members/{admin}/reset-link").status_code == 200
    assert client.post(f"/api/org/members/{owner}/reset-link").status_code == 400

    # an admin can reset members, but not the owner or another admin
    client.post("/api/auth/logout")
    login(client, "admin@example.com", "temp-pass-1")
    assert client.post(f"/api/org/members/{member}/reset-link").status_code == 200
    assert client.post(f"/api/org/members/{owner}/reset-link").status_code == 403

    # a plain member can't make links at all
    client.post("/api/auth/logout")
    login(client, "media@example.com", "temp-pass-1")
    assert client.post(f"/api/org/members/{admin}/reset-link").status_code == 403

    # the admin's newer link replaced the owner's earlier one for this member
    assert client.get(f"/api/auth/reset-password/{member_token}").status_code == 404

    # another organisation can't reach these members
    client.post("/api/auth/logout")
    register(client, "other@example.com")
    assert client.post(f"/api/org/members/{member}/reset-link").status_code == 404


def test_removed_member_cannot_reset(client):
    register(client)
    member = add_member(client, "media@example.com")
    token = client.post(f"/api/org/members/{member}/reset-link").json()["token"]
    client.delete(f"/api/org/members/{member}")
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "brand-new-pass"}).status_code == 400


def test_cli_makes_a_working_link(client, monkeypatch, capsys):
    register(client)
    client.post("/api/auth/logout")
    import sys

    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "scripts"))
    import reset_password as cli
    monkeypatch.setattr(sys, "argv", ["reset_password.py", "--email", "OWNER@example.com", "--base-url", "http://localhost:3100"])
    assert cli.main() == 0
    out = capsys.readouterr().out
    url = next(line.strip() for line in out.splitlines() if "reset-password?token=" in line)
    assert url.startswith("http://localhost:3100/reset-password?token=")
    assert client.post("/api/auth/reset-password", json={"token": token_from(url), "new_password": "from-the-cli-1"}).status_code == 200
    assert login(client, "owner@example.com", "from-the-cli-1").status_code == 200

    monkeypatch.setattr(sys, "argv", ["reset_password.py", "--email", "nobody@example.com"])
    assert cli.main() == 1
