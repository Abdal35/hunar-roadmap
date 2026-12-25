"""Brevo email tests: Admin Settings fields, blank-keeps-key rule, key
never returned, env fallback, mocked HTTPS send (no real Brevo call),
forgot-password flow through Brevo. Temp DB only.
Run: python backend/tests/test_brevo_email.py
"""
import json
import os
import sys
import tempfile

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")
os.environ["ADMIN_USERNAME"] = "Admin"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_EMAIL"] = "admin@hunar.app"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-brevo-tests-32c"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FERNET_KEY"] = Fernet.generate_key().decode()
os.environ.pop("BREVO_API_KEY", None)
os.environ.pop("BREVO_SENDER_EMAIL", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.db as db  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="hunar-brevo-test-")
db.DB_PATH = os.path.join(_TMP, "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app import mailer  # noqa: E402
from app.db import connect  # noqa: E402
from app.main import app  # noqa: E402

_c = None
_tok = {}
FAKE_KEY = "xkeysib-fake-test-key-123"


def client():
    global _c
    if _c is None:
        _c = TestClient(app, raise_server_exceptions=False)
        _c.__enter__()
        r = _c.post("/api/auth/register", json={
            "name": "Bob", "username": "bob1",
            "email": "bob@example.com", "password": "bobpass123"})
        assert r.status_code == 200, r.text
        r = _c.post("/api/auth/login", json={
            "identifier": "Admin", "password": "AdminPass123!"})
        assert r.status_code == 200, r.text
        _tok["admin"] = r.json()["token"]
    return _c


def ah():
    client()
    return {"Authorization": f"Bearer {_tok['admin']}"}


def test_save_key_never_returned_and_blank_keeps_it():
    c = client()
    r = c.put("/api/admin/integrations", headers=ah(), json={
        "brevo_api_key": FAKE_KEY,
        "brevo_sender_email": "sender@example.com"})
    assert r.status_code == 200, r.text
    assert r.json()["brevo_key_set"] is True
    assert r.json()["brevo_sender_email"] == "sender@example.com"
    assert FAKE_KEY not in r.text
    # Blank save keeps the saved key (keys rule).
    r = c.put("/api/admin/integrations", headers=ah(), json={
        "brevo_api_key": "", "brevo_sender_email": "sender@example.com"})
    assert r.status_code == 200, r.text
    assert r.json()["brevo_key_set"] is True
    r = c.get("/api/admin/integrations", headers=ah())
    assert FAKE_KEY not in r.text
    conn = connect()
    try:
        assert mailer.email_configured(conn) is True
    finally:
        conn.close()


def test_invalid_sender_rejected():
    c = client()
    r = c.put("/api/admin/integrations", headers=ah(), json={
        "brevo_sender_email": "not-an-email"})
    assert r.status_code == 400, r.text


def test_mocked_brevo_send_and_forgot_flow():
    c = client()
    calls = []

    class FakeResp:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=None):
        calls.append({
            "url": req.full_url,
            "api_key": req.headers.get("Api-key"),
            "payload": json.loads(req.data.decode()),
        })
        return FakeResp()

    orig = mailer.urllib.request.urlopen
    mailer.urllib.request.urlopen = fake_urlopen
    try:
        r = c.post("/api/auth/forgot-password",
                   json={"email": "bob@example.com"})
        assert r.status_code == 200, r.text
    finally:
        mailer.urllib.request.urlopen = orig
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["url"] == "https://api.brevo.com/v3/smtp/email"
    assert call["api_key"] == FAKE_KEY
    assert call["payload"]["sender"] == {
        "name": "Hunar", "email": "sender@example.com"}
    assert call["payload"]["to"] == [{"email": "bob@example.com"}]
    assert "password reset code is:" in call["payload"]["textContent"]


def test_env_fallback():
    # Fresh settings would need a new DB; instead verify the env fallback
    # is honoured by integrations() when no DB key is saved under a
    # different setting name path: clear DB key, set env, check flags.
    from app.providers import set_setting
    conn = connect()
    try:
        set_setting(conn, "brevo_api_key_enc", "")
        conn.commit()
        os.environ["BREVO_API_KEY"] = "xkeysib-env-key"
        os.environ["BREVO_SENDER_EMAIL"] = "envsender@example.com"
        try:
            cfg = mailer.integrations(conn)
            assert cfg["brevo_key_set"] is True
            # DB sender wins over env; clear it to see env sender.
            set_setting(conn, "brevo_sender_email", "")
            conn.commit()
            cfg = mailer.integrations(conn)
            assert cfg["brevo_sender_email"] == "envsender@example.com"
            assert mailer.email_configured(conn) is True
        finally:
            os.environ.pop("BREVO_API_KEY", None)
            os.environ.pop("BREVO_SENDER_EMAIL", None)
    finally:
        conn.close()


if __name__ == "__main__":
    test_save_key_never_returned_and_blank_keeps_it()
    test_invalid_sender_rejected()
    test_mocked_brevo_send_and_forgot_flow()
    test_env_fallback()
    print("test_brevo_email: all pass")
