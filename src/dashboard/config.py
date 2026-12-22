"""Environment configuration for the ZEDHELLKING dashboard.

Secrets come only from environment variables (Railway Variables panel).
There is no hardcoded or default password anywhere.
"""
from __future__ import annotations

import base64
import hashlib
import os

# Railway sets RAILWAY_ENVIRONMENT=production on production deployments.
PRODUCTION = bool(os.environ.get("RAILWAY_ENVIRONMENT")) or os.environ.get(
    "PRODUCTION", ""
).lower() in {"1", "true", "yes"}

DASHBOARD_PASSWORD = os.environ.get("DASHBOARD_PASSWORD", "")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")

SESSION_TTL_HOURS = max(1, min(72, int(os.environ.get("SESSION_TTL_HOURS", "8"))))
SESSION_COOKIE_NAME = "zk_session"

# Login rate limiting: attempts per window per client IP.
LOGIN_RATE_LIMIT = max(1, int(os.environ.get("LOGIN_RATE_LIMIT", "5")))
LOGIN_RATE_WINDOW_SECONDS = max(
    10, int(os.environ.get("LOGIN_RATE_WINDOW_SECONDS", "300"))
)

# Automation safeguards.
PER_RECIPIENT_MIN_GAP_SECONDS = max(
    1, int(os.environ.get("PER_RECIPIENT_MIN_GAP_SECONDS", "10"))
)
PER_ACCOUNT_MESSAGES_PER_MINUTE = max(
    1, int(os.environ.get("PER_ACCOUNT_MESSAGES_PER_MINUTE", "20"))
)
CONFIG_POLL_SECONDS = max(3, int(os.environ.get("CONFIG_POLL_SECONDS", "8")))


class ConfigurationError(RuntimeError):
    """Raised when required server configuration is missing or invalid."""


def require_configuration() -> None:
    """Fail fast with a clear server-side error when secrets are missing."""
    if not DASHBOARD_PASSWORD:
        raise ConfigurationError(
            "DASHBOARD_PASSWORD is not configured. Set it in the Railway "
            "Variables panel (or your shell environment) and redeploy. The "
            "dashboard refuses to start without a configured password."
        )
    if len(DASHBOARD_PASSWORD) < 8:
        raise ConfigurationError(
            "DASHBOARD_PASSWORD is too short; use at least 8 characters."
        )
    if not os.environ.get("SUPABASE_URL"):
        raise ConfigurationError(
            "SUPABASE_URL is not configured. Railway does not provide Supabase "
            "credentials automatically; add SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY in the Railway Variables panel."
        )
    if not os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        raise ConfigurationError(
            "SUPABASE_SERVICE_ROLE_KEY is not configured. The backend needs it "
            "to reach the dashboard tables. Never expose this key to the "
            "frontend; it stays in server-side environment variables only."
        )


def cookie_encryption_key() -> bytes:
    """Return a Fernet key for encrypting account cookies at rest.

    Prefers the COOKIE_ENCRYPTION_KEY environment variable (accepts either a
    32-byte urlsafe base64 key or a long passphrase, which is normalized).
    Falls back to a key derived from DASHBOARD_PASSWORD so no cookie is ever
    stored in plaintext even when the optional variable is unset.
    """
    raw = os.environ.get("COOKIE_ENCRYPTION_KEY", "").strip()
    if raw:
        try:
            decoded = base64.urlsafe_b64decode(raw.encode("utf-8"))
            if len(decoded) == 32:
                return raw.encode("utf-8")
        except (ValueError, TypeError):
            pass
        return base64.urlsafe_b64encode(
            hashlib.sha256(("zedhellking:" + raw).encode("utf-8")).digest()
        )
    return base64.urlsafe_b64encode(
        hashlib.sha256(
            ("zedhellking-cookie-key:" + DASHBOARD_PASSWORD).encode("utf-8")
        ).digest()
    )
