"""HF Hunar auto-connect: the trained model on Hugging Face registers
itself at startup and becomes active only when nothing usable is active.
A provider the admin activated themselves is never changed, an existing
HF row is never duplicated, and a stored key is never overwritten.
No network call is made (HF quota is never spent by tests).
"""
import os
import sys
import tempfile

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")
os.environ.pop("DATABASE_URL", None)
os.environ.pop("HF_TOKEN", None)
os.environ.pop("GROQ_API_KEY", None)
os.environ["ADMIN_USERNAME"] = "Admin"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["ADMIN_EMAIL"] = "admin@hunar.app"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-hf-auto-connect"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FERNET_KEY"] = Fernet.generate_key().decode()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.db as db  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="hunar-hf-test-")
db.DB_PATH = os.path.join(_TMP, "test.db")

from app import providers as prov  # noqa: E402
from app.crypto import decrypt_key, encrypt_key  # noqa: E402

db.init_db()


def conn():
    return db.connect()


def hf_rows(c):
    return c.execute(
        "SELECT * FROM custom_models WHERE lower(base_url) LIKE ?",
        ("%abdal35-hunar-model.hf.space%",)).fetchall()


def test_fresh_install_creates_and_activates_hf_hunar():
    c = conn()
    prov.ensure_hf_hunar_model(c)
    rows = hf_rows(c)
    assert len(rows) == 1, rows
    row = rows[0]
    assert row["display_name"] == "Hunar"
    assert row["base_url"] == "https://abdal35-hunar-model.hf.space"
    assert row["model"] == "hunar"
    assert row["is_active"] == 1
    # Seeded default (Groq, no key) is not usable, so Hunar takes over.
    assert prov.get_active_provider_id(c) == "custom:hunar-hf"
    resolved = prov.resolve_active_provider(c)
    assert resolved["label"] == "Hunar"
    assert resolved["base_url"] == "https://abdal35-hunar-model.hf.space"
    # Idempotent: a second startup creates no duplicate.
    prov.ensure_hf_hunar_model(c)
    assert len(hf_rows(c)) == 1
    c.close()


def test_admin_active_provider_is_never_changed():
    c = conn()
    prov.set_provider_key(c, "groq", "test-groq-key")
    prov.set_active_provider_id(c, "groq")
    prov.ensure_hf_hunar_model(c)
    assert prov.get_active_provider_id(c) == "groq"
    assert len(hf_rows(c)) == 1  # still connected, just not active
    c.close()


def test_existing_manual_hf_row_not_duplicated_key_kept():
    c = conn()
    c.execute("DELETE FROM custom_models WHERE slug = 'hunar-hf'")
    c.execute(
        "INSERT INTO custom_models (slug, provider, model, display_name, "
        "base_url, api_key_encrypted, is_active, status, last_error, "
        "created_at) VALUES ('hunar', 'custom', 'hunar', 'Hunar', ?, ?, "
        "1, 'unknown', '', ?)",
        ("https://abdal35-hunar-model.hf.space",
         encrypt_key("stored-token"), db.now_iso()))
    c.commit()
    # Nothing usable active (Groq key removed) -> existing row activates.
    c.execute("UPDATE providers SET api_key_encrypted = '' WHERE slug = 'groq'")
    prov.set_active_provider_id(c, "groq")
    os.environ["HF_TOKEN"] = "env-token-must-not-overwrite"
    try:
        prov.ensure_hf_hunar_model(c)
    finally:
        os.environ.pop("HF_TOKEN", None)
    rows = hf_rows(c)
    assert len(rows) == 1 and rows[0]["slug"] == "hunar"
    assert decrypt_key(rows[0]["api_key_encrypted"]) == "stored-token"
    assert prov.get_active_provider_id(c) == "custom:hunar"
    c.close()


def test_hf_token_env_fills_missing_key_only():
    c = conn()
    c.execute(
        "UPDATE custom_models SET api_key_encrypted = '' WHERE slug = 'hunar'")
    c.commit()
    os.environ["HF_TOKEN"] = "env-token-1"
    try:
        prov.ensure_hf_hunar_model(c)
        row = prov.get_custom_model(c, "hunar")
        assert decrypt_key(row["api_key_encrypted"]) == "env-token-1"
        assert prov.resolve_provider(c, "custom:hunar")["api_key"] == "env-token-1"
        # A later env change never overwrites the stored key.
        os.environ["HF_TOKEN"] = "env-token-2"
        prov.ensure_hf_hunar_model(c)
        row = prov.get_custom_model(c, "hunar")
        assert decrypt_key(row["api_key_encrypted"]) == "env-token-1"
    finally:
        os.environ.pop("HF_TOKEN", None)
    c.close()


def test_disabled_hf_row_stays_disabled():
    c = conn()
    c.execute("UPDATE custom_models SET is_active = 0 WHERE slug = 'hunar'")
    prov.set_active_provider_id(c, "groq")
    c.commit()
    prov.ensure_hf_hunar_model(c)
    row = prov.get_custom_model(c, "hunar")
    assert row["is_active"] == 0
    assert prov.get_active_provider_id(c) == "groq"
    c.close()


def test_startup_wires_auto_connect():
    # Full app startup (init_db + seed + ensure) on the same temp DB:
    # health answers and the HF provider row exists afterwards.
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/api/health").json() == {"ok": True}
    c = conn()
    assert len(hf_rows(c)) == 1
    c.close()


def _clear_hunar(c):
    c.execute("DELETE FROM custom_models WHERE lower(display_name) IN ('hunar', 'hunar pro') OR slug LIKE 'hunar%' OR lower(base_url) LIKE '%hf.space%'")
    c.execute("DELETE FROM settings WHERE key = ? OR key LIKE ?",
              (prov.HF_AUTO_CONNECT_DONE_SETTING,
               prov.LOCAL_AUTO_REGISTER_DONE_PREFIX + "%"))
    c.commit()


def _insert(c, slug, name, model, base_url):
    c.execute(
        "INSERT INTO custom_models (slug, provider, model, display_name, "
        "base_url, api_key_encrypted, is_active, status, last_error, "
        "created_at) VALUES (?, 'custom', ?, ?, ?, ?, 1, 'unknown', '', ?)",
        (slug, model, name, base_url, encrypt_key("k"), db.now_iso()))
    c.commit()


def test_hf_plus_local_duplicate_collapses_to_one_hf_hunar():
    # Live-site state Muhammad saw: HF Hunar + local Qwen Hunar both
    # showing. Startup must keep the HF one and remove the local one,
    # and the local one must never come back.
    c = conn()
    _clear_hunar(c)
    _insert(c, "hunar", "Hunar", "hunar",
            "https://abdal35-hunar-model.hf.space")
    _insert(c, "hunar-model-1-7b-v5", "Hunar", "Qwen 3-1.7B",
            "http://localhost:8001/v1")
    prov.set_active_provider_id(c, "groq")
    prov.ensure_local_hunar_model(c)
    prov.ensure_hf_hunar_model(c)
    rows = prov._hunar_rows(c)
    assert len(rows) == 1 and rows[0]["slug"] == "hunar", [r["slug"] for r in rows]
    # Restart / chat model list: local duplicate does not return.
    prov.ensure_local_hunar_model(c)
    prov.ensure_hf_hunar_model(c)
    assert [m["label"] for m in prov.list_chat_models(c)].count("Hunar") == 1
    assert len(prov._hunar_rows(c)) == 1
    c.close()


def test_admin_deleted_hf_hunar_never_comes_back():
    c = conn()
    _clear_hunar(c)
    prov.ensure_hf_hunar_model(c)
    assert len(hf_rows(c)) == 1
    row = hf_rows(c)[0]
    prov.note_custom_model_deleted(c, row)
    c.execute("DELETE FROM custom_models WHERE slug = ?", (row["slug"],))
    c.commit()
    prov.ensure_hf_hunar_model(c)
    prov.ensure_local_hunar_model(c)
    assert len(prov._hunar_rows(c)) == 0
    c.close()


def test_no_hf_row_created_beside_existing_hunar():
    c = conn()
    _clear_hunar(c)
    _insert(c, "hunar-model-1-7b-v5", "Hunar", "Qwen 3-1.7B",
            "http://localhost:8001/v1")
    prov.ensure_hf_hunar_model(c)
    assert len(hf_rows(c)) == 0
    assert len(prov._hunar_rows(c)) == 1
    # Admin deletes the local one -> HF auto-connect may now connect,
    # and the local one stays deleted.
    local = prov.get_custom_model(c, "hunar-model-1-7b-v5")
    prov.note_custom_model_deleted(c, local)
    c.execute("DELETE FROM custom_models WHERE slug = 'hunar-model-1-7b-v5'")
    c.commit()
    prov.ensure_local_hunar_model(c)
    assert prov.get_custom_model(c, "hunar-model-1-7b-v5") is None
    prov.ensure_hf_hunar_model(c)
    rows = prov._hunar_rows(c)
    assert len(rows) == 1 and "hf.space" in rows[0]["base_url"]
    c.close()


def test_duplicate_hf_rows_collapse_to_one():
    c = conn()
    _clear_hunar(c)
    _insert(c, "hunar", "Hunar", "hunar",
            "https://abdal35-hunar-model.hf.space")
    _insert(c, "hunar-hf", "Hunar", "hunar",
            "https://abdal35-hunar-model.hf.space")
    prov.ensure_hf_hunar_model(c)
    assert len(hf_rows(c)) == 1
    c.close()


if __name__ == "__main__":
    import inspect
    _names = [n for n, f in globals().items()
              if n.startswith("test_") and callable(f)]
    _names.sort(key=lambda n: inspect.getsourcelines(globals()[n])[1])
    for _name in _names:
        globals()[_name]()
        print("PASS", _name)
    print("all HF auto-connect tests passed")
