"""HTTP API for the ZEDHELLKING dashboard.

Every dashboard endpoint independently verifies the session cookie. Login is
rate limited per client IP. Session cookies are HTTP-only, SameSite=Lax, and
Secure in production. Raw cookies are never returned by any response.
"""
from __future__ import annotations

import json
import time
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlparse

from . import store
from .config import (
    ADMIN_USERNAME,
    DASHBOARD_PASSWORD,
    SESSION_COOKIE_NAME,
    SESSION_TTL_HOURS,
)
from .security import (
    CookieVault,
    LoginRateLimiter,
    PasswordHasher,
    SessionManager,
)

_vault = CookieVault()
_sessions = SessionManager()
_login_limiter = LoginRateLimiter()

# Precompute the expected hash so login comparison is uniform.
_EXPECTED_HASH = PasswordHasher.hash(DASHBOARD_PASSWORD) if DASHBOARD_PASSWORD else ""

_CONVERSATION_ID_RE = r"^[A-Za-z0-9._:@\-]{5,120}$"
_NAME_MAX = 80
_MESSAGE_MAX = 4000


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def _json_body(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8")) if raw else {}
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(400, "Invalid JSON body.") from exc
    if not isinstance(data, dict):
        raise ApiError(400, "JSON body must be an object.")
    return data


def _client_key(headers: dict[str, str]) -> str:
    forwarded = headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return headers.get("x-real-ip", "") or "direct"


def _session_token(headers: dict[str, str]) -> str | None:
    cookie_header = headers.get("cookie", "")
    if not cookie_header:
        return None
    cookies = SimpleCookie()
    try:
        cookies.load(cookie_header)
    except Exception:
        return None
    morsel = cookies.get(SESSION_COOKIE_NAME)
    return morsel.value if morsel else None


def _require_auth(headers: dict[str, str]) -> str:
    username = _sessions.validate(_session_token(headers))
    if not username:
        raise ApiError(401, "Authentication required.")
    return username


def _cookie_headers(token: str, max_age: int) -> list[tuple[str, str]]:
    from .config import PRODUCTION

    secure = " Secure;" if PRODUCTION else ""
    return [
        (
            "Set-Cookie",
            f"{SESSION_COOKIE_NAME}={token}; HttpOnly;{secure} SameSite=Lax; "
            f"Path=/; Max-Age={max_age}",
        )
    ]


def _public_account(row: dict) -> dict:
    """Strip encrypted material from an account row before any response."""
    return {
        "id": row.get("id"),
        "name": row.get("name"),
        "enabled": row.get("enabled"),
        "status": row.get("status"),
        "facebookId": row.get("facebook_id"),
        "cookieHint": row.get("cookie_hint"),
        "hasCookie": bool(row.get("cookie_ciphertext")),
        "lastCheckedAt": row.get("last_checked_at"),
        "createdAt": row.get("created_at"),
    }


def _public_recipient(row: dict) -> dict:
    return {
        "id": row.get("id"),
        "displayName": row.get("display_name"),
        "conversationId": row.get("conversation_id"),
        "accountId": row.get("account_id"),
        "autoReplyEnabled": row.get("auto_reply_enabled"),
        "autoReplyMessage": row.get("auto_reply_message"),
        "replyDelaySeconds": row.get("reply_delay_seconds"),
        "periodicEnabled": row.get("periodic_enabled"),
        "periodicMessage": row.get("periodic_message"),
        "periodicIntervalMinutes": row.get("periodic_interval_minutes"),
        "status": row.get("status"),
        "lastActivityAt": row.get("last_activity_at"),
        "lastIncomingAt": row.get("last_incoming_at"),
        "lastOutgoingAt": row.get("last_outgoing_at"),
        "sendSuccessCount": row.get("send_success_count"),
        "sendErrorCount": row.get("send_error_count"),
        "createdAt": row.get("created_at"),
    }


def _validate_name(name: object) -> str:
    if not isinstance(name, str) or not (1 <= len(name.strip()) <= _NAME_MAX):
        raise ApiError(400, f"Name must be 1-{_NAME_MAX} characters.")
    return name.strip()


def _validate_conversation_id(value: object) -> str:
    import re

    if not isinstance(value, str) or not re.match(_CONVERSATION_ID_RE, value.strip()):
        raise ApiError(
            400,
            "Conversation ID must be a numeric thread ID or a JID like "
            "123456789@msgr (5-120 characters).",
        )
    return value.strip()


def _validate_message(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise ApiError(400, f"{field} must be text.")
    if len(value) > _MESSAGE_MAX:
        raise ApiError(400, f"{field} is too long (max {_MESSAGE_MAX} characters).")
    return value


def _validate_delay(value: object) -> int:
    try:
        delay = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ApiError(400, "Reply delay must be a number of seconds.") from exc
    if not 1 <= delay <= 3600:
        raise ApiError(400, "Reply delay must be between 1 and 3600 seconds.")
    return delay


def _validate_interval(value: object) -> int:
    try:
        interval = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ApiError(400, "Interval must be a number of minutes.") from exc
    if not 1 <= interval <= 10080:
        raise ApiError(400, "Interval must be between 1 and 10080 minutes.")
    return interval


def _ensure_account_exists(account_id: str) -> None:
    if not store.get_account(account_id):
        raise ApiError(400, "Selected account does not exist.")


def handle_login(method: str, headers: dict[str, str], body: bytes):
    if method != "POST":
        raise ApiError(405, "Method not allowed.")
    payload = _json_body(body)
    client = _client_key(headers)
    if not _login_limiter.check(client):
        raise ApiError(429, "Too many login attempts. Wait a few minutes and try again.")
    password = payload.get("password")
    # Username is optional for backwards compatibility; the password alone
    # (DASHBOARD_PASSWORD) is sufficient and is the primary credential.
    username = payload.get("username") or ADMIN_USERNAME
    if not isinstance(password, str) or not password:
        raise ApiError(400, "Password is required.")
    ok = (
        str(username).strip() == ADMIN_USERNAME
        and PasswordHasher.verify(password, _EXPECTED_HASH)
    )
    if not ok:
        raise ApiError(401, "Incorrect password.")
    _login_limiter.reset(client)
    token = _sessions.create(ADMIN_USERNAME)
    from .config import PRODUCTION

    secure = " Secure;" if PRODUCTION else ""
    return (
        200,
        {"ok": True, "username": ADMIN_USERNAME},
        [
            (
                "Set-Cookie",
                f"{SESSION_COOKIE_NAME}={token}; HttpOnly;{secure} SameSite=Lax; "
                f"Path=/; Max-Age={SESSION_TTL_HOURS * 3600}",
            )
        ],
    )


def handle_logout(headers: dict[str, str]):
    _sessions.destroy(_session_token(headers))
    return 200, {"ok": True}, _cookie_headers("", 0)


def handle_health():
    from .config import require_configuration

    try:
        require_configuration()
        configured = True
    except Exception:
        configured = False
    return 200, {"status": "ok", "configured": configured, "time": time.time()}, []


def handle_api(method: str, path: str, headers: dict[str, str], body: bytes):
    """Route an authenticated /api request. Returns (status, json, headers)."""
    parsed = urlparse(path)
    route = parsed.path.rstrip("/") or "/api"
    query = parse_qs(parsed.query)

    if route == "/api/session" and method == "GET":
        username = _sessions.validate(_session_token(headers))
        return 200, {"authenticated": bool(username), "username": username or None}, []

    if route == "/api/logout" and method == "POST":
        return handle_logout(headers)

    _require_auth(headers)

    if route == "/api/status" and method == "GET":
        from . import runner_state

        return 200, runner_state.get_status(), []

    if route == "/api/overview" and method == "GET":
        return 200, _overview(), []

    if route == "/api/accounts" and method == "GET":
        rows = store.list_accounts()
        return 200, {"accounts": [_public_account(r) for r in rows]}, []

    if route == "/api/accounts" and method == "POST":
        payload = _json_body(body)
        name = _validate_name(payload.get("name"))
        cookie = payload.get("cookie")
        if not isinstance(cookie, str) or len(cookie.strip()) < 20:
            raise ApiError(400, "A valid session cookie (at least 20 characters) is required.")
        cookie = cookie.strip()
        row = store.create_account(
            {
                "name": name,
                "cookie_ciphertext": _vault.encrypt(cookie),
                "cookie_hint": CookieVault.hint(cookie),
            }
        )
        return 201, {"account": _public_account(row)}, []

    if route.startswith("/api/accounts/"):
        parts = route.split("/")
        account_id = parts[3] if len(parts) > 3 else ""
        if not account_id:
            raise ApiError(404, "Not found.")
        if len(parts) == 5 and parts[4] == "test" and method == "POST":
            return _handle_account_test(account_id)
        if method == "DELETE":
            store.delete_account(account_id)
            return 200, {"ok": True}, []
        if method in {"PATCH", "POST"}:
            payload = _json_body(body)
            values: dict = {}
            if "name" in payload:
                values["name"] = _validate_name(payload.get("name"))
            if "enabled" in payload:
                values["enabled"] = bool(payload.get("enabled"))
            if isinstance(payload.get("cookie"), str) and payload["cookie"].strip():
                cookie = payload["cookie"].strip()
                if len(cookie) < 20:
                    raise ApiError(400, "A valid session cookie is required.")
                values["cookie_ciphertext"] = _vault.encrypt(cookie)
                values["cookie_hint"] = CookieVault.hint(cookie)
            if not values:
                raise ApiError(400, "Nothing to update.")
            row = store.update_account(account_id, values)
            return 200, {"account": _public_account(row)}, []
        raise ApiError(405, "Method not allowed.")

    if route == "/api/recipients" and method == "GET":
        rows = store.list_recipients()
        return 200, {"recipients": [_public_recipient(r) for r in rows]}, []

    if route == "/api/recipients" and method == "POST":
        payload = _json_body(body)
        values: dict = {
            "display_name": _validate_name(payload.get("displayName")),
            "conversation_id": _validate_conversation_id(payload.get("conversationId")),
        }
        if payload.get("accountId"):
            _ensure_account_exists(str(payload["accountId"]))
            values["account_id"] = payload["accountId"]
        row = store.create_recipient(values)
        return 201, {"recipient": _public_recipient(row)}, []

    if route.startswith("/api/recipients/"):
        parts = route.split("/")
        recipient_id = parts[3] if len(parts) > 3 else ""
        if not recipient_id:
            raise ApiError(404, "Not found.")
        if len(parts) == 5 and parts[4] == "test" and method == "POST":
            return _handle_recipient_test(recipient_id)
        if method == "DELETE":
            store.delete_recipient(recipient_id)
            return 200, {"ok": True}, []
        if method == "GET":
            row = store.get_recipient(recipient_id)
            if not row:
                raise ApiError(404, "Recipient not found.")
            return 200, {"recipient": _public_recipient(row)}, []
        if method in {"PATCH", "POST"}:
            payload = _json_body(body)
            values: dict = {}
            if "displayName" in payload:
                values["display_name"] = _validate_name(payload.get("displayName"))
            if "conversationId" in payload:
                values["conversation_id"] = _validate_conversation_id(
                    payload.get("conversationId")
                )
            if "accountId" in payload:
                if payload.get("accountId"):
                    _ensure_account_exists(str(payload["accountId"]))
                    values["account_id"] = payload["accountId"]
                else:
                    values["account_id"] = None
            if "autoReplyEnabled" in payload:
                values["auto_reply_enabled"] = bool(payload.get("autoReplyEnabled"))
            if "autoReplyMessage" in payload:
                values["auto_reply_message"] = _validate_message(
                    payload.get("autoReplyMessage"), "Auto-reply message"
                )
            if "replyDelaySeconds" in payload:
                values["reply_delay_seconds"] = _validate_delay(
                    payload.get("replyDelaySeconds")
                )
            if "periodicEnabled" in payload:
                values["periodic_enabled"] = bool(payload.get("periodicEnabled"))
            if "periodicMessage" in payload:
                values["periodic_message"] = _validate_message(
                    payload.get("periodicMessage"), "Periodic message"
                )
            if "periodicIntervalMinutes" in payload:
                values["periodic_interval_minutes"] = _validate_interval(
                    payload.get("periodicIntervalMinutes")
                )
            if not values:
                raise ApiError(400, "Nothing to update.")
            row = store.update_recipient(recipient_id, values)
            return 200, {"recipient": _public_recipient(row)}, []
        raise ApiError(405, "Method not allowed.")

    if route == "/api/logs" and method == "GET":
        rows = store.list_activity_logs(
            account_id=(query.get("accountId") or [None])[0],
            recipient_id=(query.get("recipientId") or [None])[0],
            event_type=(query.get("eventType") or [None])[0],
            status=(query.get("status") or [None])[0],
            limit=int((query.get("limit") or ["200"])[0]),
        )
        return 200, {"logs": rows}, []

    raise ApiError(404, "Not found.")


def _handle_account_test(account_id: str):
    row = store.get_account(account_id)
    if not row:
        raise ApiError(404, "Account not found.")
    from .runner_state import test_account

    result = test_account(row)
    store.update_account(
        account_id,
        {
            "status": "online" if result.get("ok") else "error",
            "last_checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
    )
    store.log_activity(
        {
            "account_id": account_id,
            "event_type": "account_test",
            "status": "success" if result.get("ok") else "failure",
            "error_category": "" if result.get("ok") else "connectivity",
            "detail": result.get("detail", ""),
        }
    )
    return 200, result, []


def _handle_recipient_test(recipient_id: str):
    row = store.get_recipient(recipient_id)
    if not row:
        raise ApiError(404, "Recipient not found.")
    from .runner_state import test_send_to_recipient

    result = test_send_to_recipient(row)
    return 200, result, []


def _overview() -> dict:
    accounts = store.list_accounts()
    recipients = store.list_recipients()
    last_outgoing = [
        r.get("last_outgoing_at") for r in recipients if r.get("last_outgoing_at")
    ]
    return {
        "accounts": [_public_account(r) for r in accounts],
        "recipients": [_public_recipient(r) for r in recipients],
        "stats": {
            "totalAccounts": len(accounts),
            "enabledAccounts": sum(1 for a in accounts if a.get("enabled")),
            "totalRecipients": len(recipients),
            "activeRecipients": sum(
                1
                for r in recipients
                if r.get("auto_reply_enabled") or r.get("periodic_enabled")
            ),
            "messagesSent": sum(int(r.get("send_success_count") or 0) for r in recipients),
            "messagesFailed": sum(int(r.get("send_error_count") or 0) for r in recipients),
            "lastOutgoingAt": max(last_outgoing) if last_outgoing else None,
        },
        "config": store.configuration_report(),
    }
