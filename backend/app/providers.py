"""Provider / custom-model registry for hunar-roadmap.

Built-in providers (Groq, Gemini, Claude) plus admin-added custom models
(any OpenAI-compatible provider: Kimi, DeepSeek, OpenRouter, OpenAI,
Together, Mistral, xAI, ...). Adapted from the old Hunar project's
CustomLLMProvider pattern (generic OpenAI-compatible adapter, ids like
"custom:<slug>", Fernet-encrypted keys that are never returned), rebuilt
for this FastAPI + SQLite stack.

The active provider is a DB setting ("active_provider") holding a provider
id: "groq" | "gemini" | "claude" | "custom:<slug>". Switching it takes
effect without a restart. Chat and roadmap generation always resolve the
active provider at call time.
"""
import os

from .crypto import decrypt_key, encrypt_key
from .db import connect as db_connect

CUSTOM_PREFIX = "custom:"

# Built-in providers. kind: "openai" (OpenAI-compatible chat completions),
# "gemini" (Google Generative AI), "claude" (Anthropic Messages API).
PROVIDERS = {
    "groq": {
        "label": "Groq",
        "kind": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "openai/gpt-oss-120b",
        "known_models": [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
        ],
        "env_key": "GROQ_API_KEY",
    },
    "gemini": {
        "label": "Gemini",
        "kind": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-3.5-flash-lite",
        "known_models": [
            "gemini-3.5-flash-lite",
            "gemini-3.5-flash",
            "gemini-2.5-flash",
            "gemini-2.0-flash",
        ],
        "env_key": "GEMINI_API_KEY",
    },
    "claude": {
        "label": "Claude",
        "kind": "claude",
        "base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-sonnet-4-5",
        "known_models": [
            "claude-sonnet-4-5",
            "claude-haiku-4-5",
            "claude-opus-4-1",
        ],
        "env_key": "ANTHROPIC_API_KEY",
    },
}

# Presets for the easy-add custom-model flow: tapping a card fills the
# base URL. "custom" means the admin types a base URL by hand.
PRESETS = [
    {"key": "kimi", "name": "Kimi (Moonshot)", "base_url": "https://api.moonshot.ai/v1"},
    {"key": "kimi-cn", "name": "Kimi (Moonshot China)", "base_url": "https://api.moonshot.cn/v1"},
    {"key": "deepseek", "name": "DeepSeek", "base_url": "https://api.deepseek.com"},
    {"key": "openai", "name": "OpenAI", "base_url": "https://api.openai.com/v1"},
    {"key": "openrouter", "name": "OpenRouter", "base_url": "https://openrouter.ai/api/v1"},
    {"key": "together", "name": "Together AI", "base_url": "https://api.together.xyz/v1"},
    {"key": "mistral", "name": "Mistral AI", "base_url": "https://api.mistral.ai/v1"},
    {"key": "xai", "name": "xAI", "base_url": "https://api.x.ai/v1"},
]
PRESET_MAP = {p["key"]: p for p in PRESETS}

DEFAULT_PROVIDER = "groq"


# ---- settings --------------------------------------------------------------

def get_setting(conn, key, default=None):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, key, value):
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def get_active_provider_id(conn) -> str:
    """Active provider id, validated. Falls back to groq when the setting
    is missing, unknown, or points at a custom model that no longer
    exists / is disabled / has no key."""
    pid = (get_setting(conn, "active_provider", DEFAULT_PROVIDER) or DEFAULT_PROVIDER).strip().lower()
    if pid in PROVIDERS:
        return pid
    if pid.startswith(CUSTOM_PREFIX):
        slug = pid[len(CUSTOM_PREFIX):]
        row = conn.execute(
            "SELECT * FROM custom_models WHERE slug = ? AND is_active = 1", (slug,)
        ).fetchone()
        if row is not None:
            return pid
    return DEFAULT_PROVIDER


def set_active_provider_id(conn, provider_id: str) -> None:
    set_setting(conn, "active_provider", provider_id)
    conn.commit()


# ---- built-in provider rows -------------------------------------------------

def get_provider_row(conn, slug):
    return conn.execute("SELECT * FROM providers WHERE slug = ?", (slug,)).fetchone()


def provider_key(conn, slug) -> str:
    """Stored (decrypted) key for a built-in provider, or its env var
    fallback. Returns "" when neither is set. Never returns a key to an
    API response — this is for server-side calls only."""
    row = get_provider_row(conn, slug)
    if row is not None:
        key = decrypt_key(row["api_key_encrypted"] or "")
        if key:
            return key
    env_key = PROVIDERS.get(slug, {}).get("env_key")
    if env_key:
        return (os.environ.get(env_key) or "").strip()
    return ""


def provider_configured(conn, slug) -> bool:
    return bool(provider_key(conn, slug))


def provider_public(conn, slug) -> dict:
    """Everything the admin panel may show — never the key, not even
    masked: a masked value still leaks length/prefix, and the panel
    only needs to know whether a key is saved."""
    info = PROVIDERS[slug]
    row = get_provider_row(conn, slug)
    stored = bool(row and decrypt_key(row["api_key_encrypted"] or ""))
    env_set = bool((os.environ.get(info["env_key"]) or "").strip())
    return {
        "slug": slug,
        "name": info["label"],
        "kind": info["kind"],
        "base_url": info["base_url"],
        "key_set": stored or env_set,
        "key_source": "stored" if stored else ("env" if env_set else None),
        "active_model": (row["active_model"] if row and row["active_model"]
                         else info["default_model"]),
        "known_models": list(info["known_models"]),
        "is_active": bool(row["is_active"]) if row is not None else True,
        "status": row["status"] if row else "unknown",
        "last_error": row["last_error"] if row else "",
    }


def list_providers_public(conn) -> list:
    return [provider_public(conn, slug) for slug in PROVIDERS]


def set_provider_key(conn, slug: str, api_key: str) -> None:
    conn.execute(
        "UPDATE providers SET api_key_encrypted = ?, status = 'unknown', last_error = '' "
        "WHERE slug = ?",
        (encrypt_key(api_key), slug),
    )
    conn.commit()


def set_provider_model(conn, slug: str, model: str) -> None:
    conn.execute("UPDATE providers SET active_model = ? WHERE slug = ?", (model, slug))
    conn.commit()


def set_provider_status(conn, provider_id: str, status: str, error: str = "") -> None:
    """Mark a provider ok/down after a test or a call. provider_id may be
    a built-in slug or "custom:<slug>"."""
    if provider_id.startswith(CUSTOM_PREFIX):
        slug = provider_id[len(CUSTOM_PREFIX):]
        conn.execute(
            "UPDATE custom_models SET status = ?, last_error = ? WHERE slug = ?",
            (status, error[:300], slug),
        )
    elif provider_id in PROVIDERS:
        conn.execute(
            "UPDATE providers SET status = ?, last_error = ? WHERE slug = ?",
            (status, error[:300], provider_id),
        )
    conn.commit()


# ---- custom models -----------------------------------------------------------

def custom_model_public(row) -> dict:
    """Public view of a custom_models row — never the key."""
    return {
        "id": f"{CUSTOM_PREFIX}{row['slug']}",
        "slug": row["slug"],
        "provider": row["provider"],
        "provider_name": (PRESET_MAP.get(row["provider"], {}).get("name")
                          or row["provider"].title()),
        "model": row["model"],
        "display_name": row["display_name"],
        "base_url": row["base_url"],
        "key_set": bool(decrypt_key(row["api_key_encrypted"] or "")),
        "is_active": bool(row["is_active"]),
        "status": row["status"],
        "last_error": row["last_error"],
    }


def list_custom_models_public(conn) -> list:
    rows = conn.execute("SELECT * FROM custom_models ORDER BY display_name").fetchall()
    return [custom_model_public(r) for r in rows]


def get_custom_model(conn, slug):
    return conn.execute("SELECT * FROM custom_models WHERE slug = ?", (slug,)).fetchone()


def resolve_provider(conn, provider_id: str) -> dict:
    """Resolve a provider id to call parameters. Raises ValueError when
    the provider does not exist or has no key. Returns a dict with kind,
    base_url, model, api_key and label. Server-side only — never returned
    by an API endpoint."""
    pid = (provider_id or "").strip().lower()
    if pid in PROVIDERS:
        info = PROVIDERS[pid]
        row = get_provider_row(conn, pid)
        model = (row["active_model"] if row and row["active_model"]
                 else info["default_model"])
        key = provider_key(conn, pid)
        if not key:
            raise ValueError(f"No API key set for {info['label']}")
        return {"kind": info["kind"], "base_url": info["base_url"],
                "model": model, "api_key": key, "label": info["label"],
                "provider_id": pid}
    if pid.startswith(CUSTOM_PREFIX):
        slug = pid[len(CUSTOM_PREFIX):]
        row = get_custom_model(conn, slug)
        if row is None:
            raise ValueError(f"Custom model '{slug}' not found")
        key = decrypt_key(row["api_key_encrypted"] or "")
        if not key:
            raise ValueError(f"No API key set for {row['display_name']}")
        return {"kind": "openai", "base_url": row["base_url"],
                "model": row["model"], "api_key": key,
                "label": row["display_name"], "provider_id": pid}
    raise ValueError(f"Unknown provider '{provider_id}'")


def resolve_active_provider(conn) -> dict:
    return resolve_provider(conn, get_active_provider_id(conn))


def ensure_local_hunar_model(conn) -> None:
    """Register our own trained models so they show in Admin Providers and
    the chat model switcher on a fresh/local install too.

    v5 models (Qwen3-1.7B on port 8001, Qwen3-4B on port 8002) register
    ONLY when their trained adapter folder really exists (or an env URL
    points at a running server) — never show a model that is not there.
    The old v2 adapter keeps working until the v5 1.7B adapter replaces it.
    Never overwrites an existing row or changes the active provider."""
    try:
        from pathlib import Path
        from .db import now_iso
        model_dir = Path(__file__).resolve().parent.parent.parent / "model"
        specs = [
            # slug, model id, display name, adapter folder, env url, default url
            ("hunar-model-1-7b-v5", "Qwen 3-1.7B", "Hunar",
             "hunar-lora-1.7b-v5", "HUNAR_MODEL_1_7B_URL",
             "http://localhost:8001/v1"),
            ("hunar-model-4b-v5", "Qwen 3-4B", "Hunar Pro",
             "hunar-lora-4b-v5", "HUNAR_MODEL_4B_URL",
             "http://localhost:8002/v1"),
        ]
        v5_17b_ready = False
        for slug, model_id, label, folder, env_name, default_url in specs:
            adapter_dir = model_dir / folder
            # Repo carries the adapter as .partNN pieces (GitHub API size
            # limit); serve script joins them on first run. Either form
            # means the trained model really is in place.
            adapter = adapter_dir / "adapter_model.safetensors"
            has_adapter = adapter.exists() or bool(
                list(adapter_dir.glob("adapter_model.safetensors.part*")))
            base_url = (os.environ.get(env_name) or "").strip()
            if not base_url and not has_adapter:
                continue
            if slug == "hunar-model-1-7b-v5":
                v5_17b_ready = True
            existing = get_custom_model(conn, slug)
            if existing is not None:
                # Rename already-registered rows to the final names
                # shown to users (Hunar / Qwen 3-1.7B and
                # Hunar Pro / Qwen 3-4B).
                if (existing["display_name"] != label
                        or existing["model"] != model_id):
                    conn.execute(
                        "UPDATE custom_models SET display_name = ?, "
                        "model = ? WHERE slug = ?", (label, model_id, slug))
                continue
            conn.execute(
                "INSERT OR IGNORE INTO custom_models (slug, provider, model, "
                "display_name, base_url, api_key_encrypted, is_active, status, "
                "last_error, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, 'unknown', '', ?)",
                (slug, "custom", model_id, label,
                 base_url or default_url, encrypt_key("hunar"), now_iso()))
        # Old adapter: only auto-register while v5 1.7B is not in place,
        # so port 8001 never has two names for different models.
        if not v5_17b_ready and get_custom_model(conn, "hunar-model") is None:
            adapter = model_dir / "hunar-lora"
            base_url = (os.environ.get("HUNAR_MODEL_URL") or "").strip()
            if base_url or adapter.exists():
                conn.execute(
                    "INSERT OR IGNORE INTO custom_models (slug, provider, model, "
                    "display_name, base_url, api_key_encrypted, is_active, status, "
                    "last_error, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, 'unknown', '', ?)",
                    ("hunar-model", "custom", "hunar", "Hunar Model",
                     base_url or "http://localhost:8001/v1",
                     encrypt_key("hunar"), now_iso()))
        conn.commit()
    except Exception:
        pass


def list_chat_models(conn) -> list:
    """Models the chat model-switcher may show: ONLY admin-added or
    admin-configured ones (built-in providers with a key set, custom
    models added in the Admin Panel). Never keys. is_active marks the
    provider currently active in the Admin Panel."""
    ensure_local_hunar_model(conn)
    active = get_active_provider_id(conn)
    out = []
    for slug in PROVIDERS:
        pub = provider_public(conn, slug)
        if pub["key_set"]:
            out.append({"id": slug, "label": pub["name"], "provider": slug,
                        "model": pub["active_model"],
                        "is_active": slug == active})
    for row in conn.execute(
            "SELECT * FROM custom_models WHERE is_active = 1 "
            "ORDER BY display_name").fetchall():
        pub = custom_model_public(row)
        if pub["key_set"]:
            out.append({"id": pub["id"], "label": pub["display_name"],
                        "provider": pub["provider"], "model": pub["model"],
                        "is_active": pub["id"] == active})
    return out

def new_conn():
    return db_connect()
