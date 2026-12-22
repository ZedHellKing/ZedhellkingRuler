"""Server-side security primitives: login rate limiting, sessions, encryption.

All state here is process-local; the dashboard is a single backend instance.
Nothing in this module ever exposes DASHBOARD_PASSWORD or raw cookies.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from . import config


class LoginRateLimiter:
    """Sliding-window limiter per client IP for password attempts."""

    def __init__(
        self,
        limit: int = config.LOGIN_RATE_LIMIT,
        window_seconds: int = config.LOGIN_RATE_WINDOW_SECONDS,
        clock: Any = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._attempts: dict[str, deque[float]] = {}

    def _prune(self, key: str, cutoff: float) -> deque[float]:
        attempts = self._attempts.get(key) or deque()
        while attempts and attempts[0] <= cutoff:
            attempts.popleft()
        return attempts

    def check(self, client_key: str) -> bool:
        """Reserve one attempt slot; False when the client is over quota."""
        now = self._clock()
        with self._lock:
            attempts = self._prune(client_key, now - self._window)
            if len(attempts) >= self._limit:
                self._attempts[client_key] = attempts
                return False
            attempts.append(now)
            self._attempts[client_key] = attempts
            return True

    def reset(self, client_key: str) -> None:
        with self._lock:
            self._attempts.pop(client_key, None)


class SessionManager:
    """Server-side session store with expiration. Tokens are 256-bit random."""

    def __init__(self, ttl_seconds: int = config.SESSION_TTL_HOURS * 3600) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._sessions: dict[str, float] = {}
        self._principal: dict[str, str] = {}

    def create(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        now = time.time()
        with self._lock:
            self._purge(now)
            self._sessions[token] = now + self._ttl
            self._principal[token] = username
        return token

    def validate(self, token: str | None) -> str | None:
        """Return the username for a live token, else None."""
        if not token:
            return None
        now = time.time()
        with self._lock:
            expiry = self._sessions.get(token)
            if expiry is None or expiry <= now:
                self._sessions.pop(token, None)
                self._principal.pop(token, None)
                return None
            return self._principal.get(token)

    def destroy(self, token: str | None) -> None:
        if not token:
            return
        with self._lock:
            self._sessions.pop(token, None)
            self._principal.pop(token, None)

    def _purge(self, now: float) -> None:
        expired = [token for token, expiry in self._sessions.items() if expiry <= now]
        for token in expired:
            self._sessions.pop(token, None)
            self._principal.pop(token, None)


class PasswordHasher:
    """Salted PBKDF2-SHA256 hashing for credential comparison.

    The expected password lives only in the DASHBOARD_PASSWORD environment
    variable; it is never embedded in source or responses.
    """

    _ITERATIONS = 120_000

    @classmethod
    def hash(cls, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, cls._ITERATIONS
        )
        return f"pbkdf2_sha256${cls._ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"

    @classmethod
    def verify(cls, password: str, stored: str) -> bool:
        try:
            scheme, iterations, salt_b64, digest_b64 = stored.split("$", 3)
            if scheme != "pbkdf2_sha256":
                return False
            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                base64.b64decode(salt_b64),
                int(iterations),
            )
            return hmac.compare_digest(digest, base64.b64decode(digest_b64))
        except (ValueError, TypeError):
            return False


class CookieVault:
    """Authenticated encryption (Fernet) for Messenger account cookies."""

    def __init__(self, key: bytes | None = None) -> None:
        self._fernet = Fernet(key if key is not None else config.cookie_encryption_key())

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise ValueError(
                "Stored cookie could not be decrypted; the encryption key "
                "changed. Re-enter the account cookie."
            ) from exc

    @staticmethod
    def hint(plaintext: str) -> str:
        """A safe fingerprint (length + last 2 chars) - never the cookie."""
        body = plaintext.strip()
        if not body:
            return ""
        tail = "".join(ch for ch in body[-6:] if ch.isalnum())[-2:]
        return f"••••••{tail} ({len(body)} chars)" if tail else f"•••••• ({len(body)} chars)"
