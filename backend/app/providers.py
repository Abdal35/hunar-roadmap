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

# Our own trained Hunar model hosted free on Hugging Face (ZeroGPU Space).
# It is auto-registered at startup (ensure_hf_hunar_model) so the website
# opens with the model already connected; the admin never has to add it
# by hand in Providers. An HF read token in the HF_TOKEN env var makes
# calls run on the account's own free GPU quota; without it the Space
# still answers on the small anonymous quota.
HF_HUNAR_SLUG = "hunar-hf"
HF_HUNAR_BASE_URL = "https://abdal35-hunar-model.hf.space"
HF_HUNAR_MODEL = "hunar"
HF_HUNAR_LABEL = "Hunar"

# One-time auto-registration markers (settings table). Auto-connect may
# create the Hunar provider ONCE; after that the admin's choice wins —
# if the admin deletes it, startup must never bring it back, and a
# second Hunar row (manual, HF, or local) must never be created beside
# an existing one.
HF_AUTO_CONNECT_DONE_SETTING = "hf_hunar_auto_connect_done"
LOCAL_AUTO_REGISTER_DONE_PREFIX = "local_hunar_auto_register_done:"
LOCAL_HUNAR_SLUGS = ("hunar-model-1-7b-v5", "hunar-model-4b-v5")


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
        if not key and "hf.space" in (row["base_url"] or "").lower():
            # HF token may live in the environment instead of the DB.
            key = (os.environ.get("HF_TOKEN") or "").strip()
        # HF Space providers may run without a token (key is optional).
        if not key and "hf.space" not in (row["base_url"] or "").lower():
            raise ValueError(f"No API key set for {row['display_name']}")
        return {"kind": "openai", "base_url": row["base_url"],
                "model": row["model"], "api_key": key,
                "label": row["display_name"], "provider_id": pid}
    raise ValueError(f"Unknown provider '{provider_id}'")


def resolve_active_provider(conn) -> dict:
    return resolve_provider(conn, get_active_provider_id(conn))


def _is_hunar_row(row) -> bool:
    """True for any row that already represents our trained model:
    named Hunar/Hunar Pro, a hunar* slug, or pointing at an HF Space."""
    if row is None:
        return False
    name = (row["display_name"] or "").strip().lower()
    slug = (row["slug"] or "").strip().lower()
    base = (row["base_url"] or "").strip().lower()
    return (name in ("hunar", "hunar pro") or slug.startswith("hunar")
            or "hf.space" in base)


def _hunar_rows(conn) -> list:
    return [r for r in conn.execute(
        "SELECT * FROM custom_models ORDER BY created_at, slug").fetchall()
        if _is_hunar_row(r)]


def _hf_hunar_rows(conn) -> list:
    return conn.execute(
        "SELECT * FROM custom_models WHERE lower(base_url) LIKE ? "
        "ORDER BY created_at, slug",
        ("%abdal35-hunar-model.hf.space%",)).fetchall()


def note_custom_model_deleted(conn, row) -> None:
    """Remember an admin deletion of an auto-registered Hunar row so
    startup auto-connect/auto-register never recreates it. The admin
    can still add the model back by hand at any time."""
    if row is None:
        return
    slug = (row["slug"] or "").strip().lower()
    base = (row["base_url"] or "").strip().lower()
    if slug in LOCAL_HUNAR_SLUGS:
        # Local row deleted: it stays deleted, but the HF Hunar may
        # still auto-connect (it is the one that should show).
        set_setting(conn, LOCAL_AUTO_REGISTER_DONE_PREFIX + slug, "1")
    elif _is_hunar_row(row):
        # HF / manual Hunar deleted: no Hunar row comes back on its
        # own, neither the HF one nor the local one.
        set_setting(conn, HF_AUTO_CONNECT_DONE_SETTING, "1")
        for local_slug in LOCAL_HUNAR_SLUGS:
            set_setting(conn, LOCAL_AUTO_REGISTER_DONE_PREFIX + local_slug, "1")
    if "hf.space" in base:
        set_setting(conn, HF_AUTO_CONNECT_DONE_SETTING, "1")


def ensure_local_hunar_model(conn) -> None:
    """Register our own trained models so they show in Admin Providers and
    the chat model switcher on a fresh/local install too.

    v5 models (Qwen3-1.7B on port 8001, Qwen3-4B on port 8002) register
    ONLY when their trained adapter folder really exists (or an env URL
    points at a running server) — never show a model that is not there.
    Never overwrites an existing row or changes the active provider.
    Registration is one-time per slug: once registered (or once any
    other Hunar row, e.g. the HF auto-connect one, exists) it is never
    created again, so an admin deletion sticks and the model switcher
    never shows two Hunar entries. On Render the adapter files are in
    the repo but no local model server runs there, so the localhost
    row is not registered there at all (the HF Hunar is the one shown);
    an explicit env URL still registers it."""
    try:
        from pathlib import Path
        from .db import now_iso
        model_dir = Path(__file__).resolve().parent.parent.parent / "model"
        specs = [
            # slug, model id, display name, adapter folder, env url, default url
            ("hunar-model-1-7b-v5", "Qwen 3-1.7B", "Hunar",
             "hunar-lora-1.7b-v6", "HUNAR_MODEL_1_7B_URL",
             "http://localhost:8001/v1"),
            ("hunar-model-4b-v5", "Qwen 3-4B", "Hunar Pro",
             "hunar-lora-4b-v5", "HUNAR_MODEL_4B_URL",
             "http://localhost:8002/v1"),
        ]
        for slug, model_id, label, folder, env_name, default_url in specs:
            adapter_dir = model_dir / folder
            # Repo carries the adapter as .partNN pieces (GitHub API size
            # limit); serve script joins them on first run. Either form
            # means the trained model really is in place.
            adapter = adapter_dir / "adapter_model.safetensors"
            has_adapter = adapter.exists() or bool(
                list(adapter_dir.glob("adapter_model.safetensors.part*")))
            base_url = (os.environ.get(env_name) or "").strip()
            existing = get_custom_model(conn, slug)
            if existing is not None:
                set_setting(conn, LOCAL_AUTO_REGISTER_DONE_PREFIX + slug, "1")
                # Rename already-registered rows to the final names
                # shown to users (Hunar / Qwen 3-1.7B and
                # Hunar Pro / Qwen 3-4B).
                if (existing["display_name"] != label
                        or existing["model"] != model_id):
                    conn.execute(
                        "UPDATE custom_models SET display_name = ?, "
                        "model = ? WHERE slug = ?", (label, model_id, slug))
                continue
            # One-time only: the admin deleted it (or it was already
            # registered once) — never bring it back.
            if get_setting(conn, LOCAL_AUTO_REGISTER_DONE_PREFIX + slug):
                continue
            if not base_url and not has_adapter:
                continue
            # Render: repo carries the adapter but no local server runs
            # there; the HF auto-connect Hunar is the one that shows.
            if not base_url and os.environ.get("RENDER"):
                continue
            # Another Hunar row already exists (HF auto-connect or a
            # manual one) — never add a second Hunar beside it. The
            # 4B "Hunar Pro" is a different model, so it may still
            # register beside the 1.7B Hunar.
            others = [r for r in _hunar_rows(conn) if r["slug"] != slug]
            if label == "Hunar" and others:
                continue
            if label == "Hunar Pro" and any(
                    (r["display_name"] or "").strip().lower() == "hunar pro"
                    for r in others):
                continue
            conn.execute(
                "INSERT OR IGNORE INTO custom_models (slug, provider, model, "
                "display_name, base_url, api_key_encrypted, is_active, status, "
                "last_error, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, 'unknown', '', ?)",
                (slug, "custom", model_id, label,
                 base_url or default_url, encrypt_key("hunar"), now_iso()))
            set_setting(conn, LOCAL_AUTO_REGISTER_DONE_PREFIX + slug, "1")
        conn.commit()
    except Exception:
        pass


def _active_provider_usable(conn) -> bool:
    """True when the currently active provider can really answer: a
    built-in with a key set, or an enabled custom model with a key
    (HF Space models may run keyless). The seeded default (Groq with
    no key) is NOT usable, so auto-connect may take over from it; a
    provider the admin deliberately activated and configured is."""
    pid = get_active_provider_id(conn)
    if pid in PROVIDERS:
        return provider_configured(conn, pid)
    slug = pid[len(CUSTOM_PREFIX):]
    row = get_custom_model(conn, slug)
    if row is None or not row["is_active"]:
        return False
    return bool(decrypt_key(row["api_key_encrypted"] or "")
                or "hf.space" in (row["base_url"] or "").lower())


def ensure_hf_hunar_model(conn) -> None:
    """Auto-connect our trained Hunar model on Hugging Face — once.

    At startup: if no Hunar provider row exists at all (no HF row, no
    manual Hunar, no local Hunar), create one (Hunar /
    https://abdal35-hunar-model.hf.space / model "hunar"), taking the
    HF token from the HF_TOKEN env var when set. Creation is one-time:
    a settings marker records that auto-connect already ran, so if the
    admin deletes the row it never comes back on restart — the admin
    can re-add it by hand. Then make it the active provider ONLY when
    nothing usable is active already (fresh install / seeded Groq
    default with no key) — a provider the admin activated themselves
    is never changed. An existing HF row is never duplicated (extra
    rows pointing at the same Space are removed, keeping the active /
    key-holding one) and its stored key is never overwritten; a
    missing key is filled from HF_TOKEN when that env var appears
    later. A row the admin disabled stays disabled. When the HF Hunar
    is present, a leftover local (localhost) Hunar row is removed so
    exactly one Hunar — the HF one — shows and stays connected."""
    try:
        from .db import now_iso
        token = (os.environ.get("HF_TOKEN") or "").strip()
        rows = _hf_hunar_rows(conn)
        row = None
        if rows:
            raw_active = (get_setting(conn, "active_provider", "") or "").strip().lower()
            def _keep_rank(r):
                return (
                    0 if raw_active == f"{CUSTOM_PREFIX}{r['slug']}" else 1,
                    0 if decrypt_key(r["api_key_encrypted"] or "") else 1,
                    0 if r["is_active"] else 1,
                )
            rows_sorted = sorted(rows, key=_keep_rank)
            row = rows_sorted[0]
            for extra in rows_sorted[1:]:
                conn.execute("DELETE FROM custom_models WHERE slug = ?",
                             (extra["slug"],))
            set_setting(conn, HF_AUTO_CONNECT_DONE_SETTING, "1")
            # Exactly one Hunar: the HF one stays connected and the
            # local (localhost) duplicate is removed, never to return.
            for local_slug in LOCAL_HUNAR_SLUGS:
                local = get_custom_model(conn, local_slug)
                if local is None:
                    continue
                if (local["display_name"] or "").strip().lower() != "hunar":
                    continue
                conn.execute("DELETE FROM custom_models WHERE slug = ?",
                             (local_slug,))
                set_setting(conn,
                            LOCAL_AUTO_REGISTER_DONE_PREFIX + local_slug, "1")
                if raw_active == f"{CUSTOM_PREFIX}{local_slug}":
                    set_setting(conn, "active_provider",
                                f"{CUSTOM_PREFIX}{row['slug']}")
            if token and not decrypt_key(row["api_key_encrypted"] or ""):
                conn.execute(
                    "UPDATE custom_models SET api_key_encrypted = ? WHERE slug = ?",
                    (encrypt_key(token), row["slug"]))
        else:
            if get_setting(conn, HF_AUTO_CONNECT_DONE_SETTING):
                # Auto-connect already ran once and the admin deleted
                # the row — admin's choice wins, never recreate it.
                conn.commit()
                return
            if _hunar_rows(conn):
                # A Hunar row already exists (local or manual) — never
                # create a second one beside it.
                conn.commit()
                return
            conn.execute(
                "INSERT OR IGNORE INTO custom_models (slug, provider, model, "
                "display_name, base_url, api_key_encrypted, is_active, status, "
                "last_error, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, 'unknown', '', ?)",
                (HF_HUNAR_SLUG, "custom", HF_HUNAR_MODEL, HF_HUNAR_LABEL,
                 HF_HUNAR_BASE_URL, encrypt_key(token), now_iso()))
            set_setting(conn, HF_AUTO_CONNECT_DONE_SETTING, "1")
            row = get_custom_model(conn, HF_HUNAR_SLUG)
            if row is None:
                conn.commit()
                return
        if row["is_active"] and not _active_provider_usable(conn):
            set_setting(conn, "active_provider",
                        f"{CUSTOM_PREFIX}{row['slug']}")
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
        if pub["key_set"] or "hf.space" in (row["base_url"] or "").lower():
            out.append({"id": pub["id"], "label": pub["display_name"],
                        "provider": pub["provider"], "model": pub["model"],
                        "is_active": pub["id"] == active})
    return out

def new_conn():
    return db_connect()
