"""Supabase persistence for accounts, recipients, and activity logs.

Synchronous HTTP via httpx because the dashboard runs on a threading server.
The backend authenticates with the service role key; access control is enforced
by the dashboard's password gate and RLS in the database.
"""
from __future__ import annotations

import os
from typing import Any

import httpx

from .config import DASHBOARD_PASSWORD
from .security import CookieVault

_vault = CookieVault()


def decrypt_cookie(account_row: dict[str, Any]) -> str:
    """Decrypt a stored cookie for the runner; raises on key mismatch."""
    return _vault.decrypt(account_row.get("cookie_ciphertext") or "")


class SupabaseUnavailable(RuntimeError):
    """Raised when the database is unreachable or misconfigured."""


def _base_url() -> str:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    if not url:
        raise SupabaseUnavailable("SUPABASE_URL is not configured.")
    return url


def _client() -> httpx.Client:
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not key:
        raise SupabaseUnavailable("SUPABASE_SERVICE_ROLE_KEY is not configured.")
    return httpx.Client(
        base_url=f"{_base_url()}/rest/v1",
        headers={
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        timeout=15.0,
    )


def _raise(response: httpx.Response, action: str) -> None:
    if response.status_code >= 400:
        raise SupabaseUnavailable(
            f"Database {action} failed (HTTP {response.status_code})."
        )


def list_accounts() -> list[dict[str, Any]]:
    with _client() as client:
        response = client.get(
            "/accounts", params={"select": "*", "order": "created_at.asc"}
        )
        _raise(response, "read accounts")
        return response.json() or []


def get_account(account_id: str) -> dict[str, Any] | None:
    with _client() as client:
        response = client.get("/accounts", params={"id": f"eq.{account_id}", "select": "*"})
        _raise(response, "read account")
        rows = response.json() or []
        return rows[0] if rows else None


def create_account(values: dict[str, Any]) -> dict[str, Any]:
    with _client() as client:
        response = client.post(
            "/accounts", json=values, headers={"Prefer": "return=representation"}
        )
        _raise(response, "create account")
        rows = response.json() or []
        if not rows:
            raise SupabaseUnavailable("Database did not return the created account.")
        return rows[0]


def update_account(account_id: str, values: dict[str, Any]) -> dict[str, Any]:
    with _client() as client:
        response = client.patch(
            "/accounts",
            params={"id": f"eq.{account_id}"},
            json=values,
            headers={"Prefer": "return=representation"},
        )
        _raise(response, "update account")
        rows = response.json() or []
        if not rows:
            raise SupabaseUnavailable("Account not found.")
        return rows[0]


def delete_account(account_id: str) -> None:
    with _client() as client:
        response = client.delete("/accounts", params={"id": f"eq.{account_id}"})
        _raise(response, "delete account")


def list_recipients() -> list[dict[str, Any]]:
    with _client() as client:
        response = client.get(
            "/recipients", params={"select": "*", "order": "created_at.asc"}
        )
        _raise(response, "read recipients")
        return response.json() or []


def get_recipient(recipient_id: str) -> dict[str, Any] | None:
    with _client() as client:
        response = client.get(
            "/recipients", params={"id": f"eq.{recipient_id}", "select": "*"}
        )
        _raise(response, "read recipient")
        rows = response.json() or []
        return rows[0] if rows else None


def create_recipient(values: dict[str, Any]) -> dict[str, Any]:
    with _client() as client:
        response = client.post(
            "/recipients", json=values, headers={"Prefer": "return=representation"}
        )
        _raise(response, "create recipient")
        rows = response.json() or []
        if not rows:
            raise SupabaseUnavailable("Database did not return the created recipient.")
        return rows[0]


def update_recipient(recipient_id: str, values: dict[str, Any]) -> dict[str, Any]:
    with _client() as client:
        response = client.patch(
            "/recipients",
            params={"id": f"eq.{recipient_id}"},
            json=values,
            headers={"Prefer": "return=representation"},
        )
        _raise(response, "update recipient")
        rows = response.json() or []
        if not rows:
            raise SupabaseUnavailable("Recipient not found.")
        return rows[0]


def delete_recipient(recipient_id: str) -> None:
    with _client() as client:
        response = client.delete("/recipients", params={"id": f"eq.{recipient_id}"})
        _raise(response, "delete recipient")


def log_activity(values: dict[str, Any]) -> None:
    with _client() as client:
        response = client.post("/activity_logs", json=values)
        _raise(response, "write activity log")


def list_activity_logs(
    *,
    account_id: str | None = None,
    recipient_id: str | None = None,
    event_type: str | None = None,
    status: str | None = None,
    since: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    params: dict[str, str] = {
        "select": "*",
        "order": "created_at.desc",
        "limit": str(max(1, min(1000, limit))),
    }
    if account_id:
        params["account_id"] = f"eq.{account_id}"
    if recipient_id:
        params["recipient_id"] = f"eq.{recipient_id}"
    if event_type:
        params["event_type"] = f"eq.{event_type}"
    if status:
        params["status"] = f"eq.{status}"
    if since:
        params["created_at"] = f"gte.{since}"
    with _client() as client:
        response = client.get("/activity_logs", params=params)
        _raise(response, "read activity logs")
        return response.json() or []


def configuration_report() -> dict[str, Any]:
    """Safe booleans only - never secret values."""
    return {
        "supabaseConfigured": bool(
            os.environ.get("SUPABASE_URL")
            and os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        ),
        "passwordConfigured": bool(DASHBOARD_PASSWORD),
        "encryptionKeyConfigured": bool(
            os.environ.get("COOKIE_ENCRYPTION_KEY") or DASHBOARD_PASSWORD
        ),
    }
