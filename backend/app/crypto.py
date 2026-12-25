"""Fernet encryption for provider API keys stored in the DB.

The encryption key comes from the FERNET_KEY environment variable only.
It is never written to the repo. A proper Fernet key is used as-is; any
other non-empty value (e.g. a long random string typed by hand) is
deterministically derived into a Fernet key with SHA-256, so the same
FERNET_KEY always decrypts keys saved before a restart. Only when
FERNET_KEY is missing entirely is an ephemeral key generated at process
start (and a warning is logged): keys encrypted under it cannot be
decrypted after a restart, so the Codespace/backend must set the same
FERNET_KEY in its environment.
Generate a proper one with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""
import base64
import hashlib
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
            # Hand-typed random string: derive a stable Fernet key from it
            # instead of falling back to an ephemeral key that would lose
            # saved provider keys on every restart.
            derived = base64.urlsafe_b64encode(
                hashlib.sha256(raw.encode()).digest()
            )
            _FERNET = Fernet(derived)
            log.info("FERNET_KEY derived from configured value")
            return _FERNET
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
