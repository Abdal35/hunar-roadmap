"""Admin-controlled site settings, stored in the settings table.

Every key here is wired to real behaviour (auth, reminders, live search,
public config/theme defaults, announcement banner, admin landing page).
No fake toggles: if a setting is shown in Admin -> Settings, changing it
changes the running app.
"""
from .providers import get_setting, set_setting

# key -> (default, kind, allowed/range)
DEFS = {
    # Website (user side)
    "site_name": ("Hunar", "str", 40),
    "announcement_text": ("", "str", 200),
    "support_email": ("", "str", 120),
    "registration_open": (True, "bool", None),
    "google_signin_enabled": (True, "bool", None),
    "forgot_password_enabled": (True, "bool", None),
    "reminders_enabled": (True, "bool", None),
    "live_search_enabled": (True, "bool", None),
    # User defaults for new users
    "default_theme": ("light", "choice", ["light", "dark"]),
    "default_font_size": ("medium", "choice", ["small", "medium", "large"]),
    "default_language": ("English", "choice", ["English", "Urdu", "Roman Urdu"]),
    "default_duration": ("2 months", "choice",
                         ["1 month", "2 months", "3 months", "6 months"]),
    "default_time_per_day": ("2 hours", "choice",
                             ["30 minutes", "1 hour", "2 hours", "3 hours", "4 hours"]),
    # Security / system
    "min_password_length": (4, "int", (4, 32)),
    "login_max_tries": (4, "int", (1, 10)),
    "login_lockout_minutes": (60, "int", (1, 1440)),
    "reset_code_minutes": (15, "int", (5, 120)),
    # Admin panel
    "admin_default_page": ("/admin", "choice",
                           ["/admin", "/admin/users", "/admin/roadmaps",
                            "/admin/providers", "/admin/reports", "/admin/settings"]),
}

PUBLIC_KEYS = ["site_name", "announcement_text", "support_email",
               "registration_open", "google_signin_enabled",
               "forgot_password_enabled", "reminders_enabled",
               "default_theme", "default_font_size", "default_language",
               "default_duration", "default_time_per_day", "admin_default_page"]


def _coerce(key, raw):
    default, kind, rule = DEFS[key]
    if raw is None:
        return default
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    if kind == "int":
        try:
            v = int(raw)
        except (TypeError, ValueError):
            return default
        lo, hi = rule
        return max(lo, min(hi, v))
    if kind == "choice":
        return raw if raw in rule else default
    return str(raw).strip()[:rule]


def get_site_settings(conn) -> dict:
    return {k: _coerce(k, get_setting(conn, "site_" + k, None)) for k in DEFS}


def get_site_setting(conn, key):
    return _coerce(key, get_setting(conn, "site_" + key, None))


def _validate(key, value):
    """Strict check for values coming FROM the admin panel. Reading stays
    lenient (_coerce), but saving garbage must fail loudly with a 400
    instead of silently flipping a toggle off or resetting a number to
    its default. Raises ValueError with a user-facing message."""
    _default, kind, rule = DEFS[key]
    if kind == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in (
                "1", "0", "true", "false", "yes", "no", "on", "off"):
            return value.strip().lower() in ("1", "true", "yes", "on")
        raise ValueError(f"{key} must be true or false")
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise ValueError(f"{key} must be a whole number")
        try:
            v = int(str(value).strip())
        except ValueError:
            raise ValueError(f"{key} must be a whole number")
        lo, hi = rule
        if not lo <= v <= hi:
            raise ValueError(f"{key} must be between {lo} and {hi}")
        return v
    if kind == "choice":
        if value not in rule:
            raise ValueError(f"{key} must be one of: {', '.join(rule)}")
        return value
    # plain string
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    v = value.strip()
    if len(v) > rule:
        raise ValueError(f"{key} must be at most {rule} characters")
    if key == "site_name" and not v:
        raise ValueError("site_name must not be empty")
    if key == "support_email" and v and (
            "@" not in v or "." not in v.split("@")[-1] or " " in v):
        raise ValueError("support_email must be a valid email address")
    return v


def save_site_settings(conn, data: dict) -> dict:
    # Validate everything first: a bad value rejects the whole save, so
    # the panel never ends up half-updated.
    cleaned = {}
    for key, value in (data or {}).items():
        if key not in DEFS or value is None:
            continue
        cleaned[key] = _validate(key, value)
    for key, v in cleaned.items():
        if DEFS[key][1] == "bool":
            v = "1" if v else "0"
        set_setting(conn, "site_" + key, str(v))
    conn.commit()
    return get_site_settings(conn)


def public_site_settings(conn) -> dict:
    all_s = get_site_settings(conn)
    return {k: all_s[k] for k in PUBLIC_KEYS}
