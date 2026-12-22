"""Bridge between the dashboard API and the live automation runner.

The runner (single background thread/asyncio loop) registers itself here so the
HTTP layer can query real backend status and trigger real connectivity tests.
When the runner is not running (e.g. database-only mode), tests report that
honestly instead of fabricating success.
"""
from __future__ import annotations

import threading
import time
from typing import Any


class RunnerNotRunning(RuntimeError):
    pass


_lock = threading.Lock()
_runner: Any = None


def register_runner(runner: Any) -> None:
    global _runner
    with _lock:
        _runner = runner


def unregister_runner() -> None:
    global _runner
    with _lock:
        _runner = None


def get_status() -> dict[str, Any]:
    with _lock:
        runner = _runner
    if runner is None:
        return {
            "backend": "stopped",
            "listenerState": "offline",
            "accountsOnline": 0,
            "lastMessageAt": None,
            "detail": "Automation runner is not running; dashboard is in configuration-only mode.",
        }
    return runner.status_snapshot()


def test_account(account_row: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        runner = _runner
    if runner is None:
        return {
            "ok": False,
            "detail": "Runner is not running; the cookie was saved encrypted but "
            "connectivity could not be tested. Start the automation to test it.",
        }
    return runner.test_account(account_row)


def test_send_to_recipient(recipient_row: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        runner = _runner
    if runner is None:
        return {
            "ok": False,
            "detail": "Runner is not running; cannot send a test message now.",
        }
    return runner.test_send_to_recipient(recipient_row)
