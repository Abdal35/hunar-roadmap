"""Fernet encryption for provider API keys stored in the DB.

The encryption key comes from the FERNET_KEY environment variable only.
It is never written to the repo. If FERNET_KEY is missing or invalid, an
ephemeral key is generated at process start (and a warning is logged):
keys encrypted under it cannot be decrypted after a restart, so the
Codespace/backend must set the same FERNET_KEY in its environment.
Generate one with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""
import logging
import os

from cryptography.fernet import Fernet, InvalidToken

log = logging.getLogger("hunar.crypto")

_FERNET = None
_EPHEMERAL = False


def _load_fernet() -> Fernet:
    global _FERNET, _EPHEMERAL
    if _FERNET is not None:
        return _FERNET
    raw = (os.environ.get("FERNET_KEY") or "").strip()
    if raw:
        try:
            _FERNET = Fernet(raw.encode())
            return _FERNET
        except Exception:
            log.warning("FERNET_KEY is set but invalid; using an ephemeral key")
    _FERNET = Fernet(Fernet.generate_key())
    _EPHEMERAL = True
    log.warning(
        "FERNET_KEY is not set; using an ephemeral key. "
        "Provider keys saved now will NOT decrypt after a restart. "
        "Set FERNET_KEY in the backend environment."
    )
    return _FERNET


def fernet_is_ephemeral() -> bool:
    _load_fernet()
    return _EPHEMERAL


def encrypt_key(plaintext: str) -> str:
    """Encrypt a provider API key for storage. Returns the ciphertext."""
    if not plaintext:
        return ""
    return _load_fernet().encrypt(plaintext.encode()).decode()


def decrypt_key(ciphertext: str) -> str:
    """Decrypt a stored key. Returns "" when nothing is stored or the
    ciphertext cannot be decrypted (e.g. FERNET_KEY changed since save)."""
    if not ciphertext:
        return ""
    try:
        return _load_fernet().decrypt(ciphertext.encode()).decode()
    except (InvalidToken, ValueError):
        return ""
