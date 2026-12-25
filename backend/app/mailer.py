"""Email sending + integration settings (SMTP, Google Client ID).

Settings live in the `settings` table, editable from Admin -> Settings.
The SMTP password is Fernet-encrypted and never returned. Env vars
(SMTP_HOST etc., GOOGLE_CLIENT_ID) work as fallbacks.
"""
import os
import smtplib
import ssl
from email.message import EmailMessage

from .crypto import decrypt_key, encrypt_key
from .db import connect
from .providers import get_setting, set_setting

_KEYS = {
    "smtp_host": "SMTP_HOST",
    "smtp_port": "SMTP_PORT",
    "smtp_user": "SMTP_USER",
    "smtp_from": "SMTP_FROM",
    "google_client_id": "GOOGLE_CLIENT_ID",
}


def _get(conn, key):
    val = get_setting(conn, key, "") or ""
    return val.strip() or os.environ.get(_KEYS[key], "").strip()


def integrations(conn):
    pw_enc = get_setting(conn, "smtp_password_enc", "") or ""
    return {
        "smtp_host": _get(conn, "smtp_host"),
        "smtp_port": _get(conn, "smtp_port") or "587",
        "smtp_user": _get(conn, "smtp_user"),
        "smtp_from": _get(conn, "smtp_from"),
        "smtp_password_set": bool(decrypt_key(pw_enc) or os.environ.get("SMTP_PASSWORD")),
        "google_client_id": _get(conn, "google_client_id"),
        "tavily_key_set": bool(
            decrypt_key(get_setting(conn, "tavily_api_key_enc", "") or "")
            or os.environ.get("TAVILY_API_KEY")),
    }


def save_integrations(conn, data: dict):
    for key in _KEYS:
        if key in data and data[key] is not None:
            set_setting(conn, key, str(data[key]).strip())
    # Password rule: only overwrite when a new one is actually entered.
    if data.get("smtp_password"):
        # Gmail shows App Passwords with spaces ("abcd efgh ..."); pasting
        # them verbatim breaks SMTP login, so strip all whitespace.
        set_setting(conn, "smtp_password_enc",
                    encrypt_key("".join(data["smtp_password"].split())))
    # Same keys rule for Tavily: blank keeps the saved key.
    if data.get("tavily_api_key"):
        set_setting(conn, "tavily_api_key_enc",
                    encrypt_key(data["tavily_api_key"].strip()))
    conn.commit()


def email_configured(conn) -> bool:
    cfg = integrations(conn)
    return bool(cfg["smtp_host"] and cfg["smtp_user"] and cfg["smtp_password_set"])


def send_email(to_addr: str, subject: str, body: str) -> None:
    conn = connect()
    try:
        cfg = integrations(conn)
        pw = decrypt_key(get_setting(conn, "smtp_password_enc", "") or "") \
            or os.environ.get("SMTP_PASSWORD", "")
    finally:
        conn.close()
    if not (cfg["smtp_host"] and cfg["smtp_user"] and pw):
        raise RuntimeError("Email service is not set up yet")
    msg = EmailMessage()
    msg["From"] = cfg["smtp_from"] or cfg["smtp_user"]
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)
    port = int(cfg["smtp_port"] or 587)
    if port == 465:
        with smtplib.SMTP_SSL(cfg["smtp_host"], port,
                              context=ssl.create_default_context(), timeout=20) as s:
            s.login(cfg["smtp_user"], pw)
            s.send_message(msg)
    else:
        with smtplib.SMTP(cfg["smtp_host"], port, timeout=20) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(cfg["smtp_user"], pw)
            s.send_message(msg)
