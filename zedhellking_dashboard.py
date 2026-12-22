#!/usr/bin/env python3
"""ZEDHELLKING dashboard server + automation runner.

Entry point for Railway. Binds 0.0.0.0:$PORT, serves the password-gated
dashboard, protected JSON API, health endpoint, and runs the multi-account
automation using the existing fbchat-v2 E2EE machinery.

Refuses to start when DASHBOARD_PASSWORD is not configured.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
for candidate in (SRC, ROOT):
    if str(candidate) not in os.sys.path:
        os.sys.path.insert(0, str(candidate))

from src.dashboard import api, pages, runner_state  # noqa: E402
from src.dashboard.config import PRODUCTION, require_configuration  # noqa: E402

MAX_BODY_BYTES = 200_000


class Handler(BaseHTTPRequestHandler):
    server_version = "ZEDHELLKING/1.0"

    # -- helpers --
    def _headers_dict(self) -> dict[str, str]:
        return {k.lower(): v for k, v in self.headers.items()}

    def _send_json(
        self,
        status: int,
        payload: dict,
        extra: list[tuple[str, str]] | None = None,
    ) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in extra or []:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if PRODUCTION:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, location: str) -> None:
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    # -- routing --
    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        headers = self._headers_dict()
        if path == "/health" or path == "/api/health":
            status, payload, extra = api.handle_health()
            self._send_json(status, payload, extra)
            return
        if path.startswith("/api/"):
            try:
                status, payload, extra = api.handle_api(
                    "GET", self.path, headers, b""
                )
                self._send_json(status, payload, extra)
            except api.ApiError as exc:
                self._send_json(exc.status, {"error": exc.message})
            except Exception:
                self._send_json(500, {"error": "Internal server error."})
            return
        # Pages: the dashboard HTML is only served to authenticated sessions.
        if path == "/login":
            self._send_html(200, pages.render_login_page())
            return
        username = api._sessions.validate(api._session_token(headers))
        if not username:
            self._redirect("/login")
            return
        self._send_html(200, pages.render_dashboard_page())

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        headers = self._headers_dict()
        length = min(int(self.headers.get("Content-Length", "0") or 0), MAX_BODY_BYTES)
        body = self.rfile.read(length) if length else b""

        if path == "/api/login":
            try:
                status, payload, extra = api.handle_login("POST", headers, body)
                self._send_json(status, payload, extra)
            except api.ApiError as exc:
                self._send_json(exc.status, {"error": exc.message})
            except Exception:
                self._send_json(500, {"error": "Internal server error."})
            return

        if path.startswith("/api/"):
            try:
                status, payload, extra = api.handle_api("POST", self.path, headers, body)
                self._send_json(status, payload, extra)
            except api.ApiError as exc:
                self._send_json(exc.status, {"error": exc.message})
            except Exception:
                self._send_json(500, {"error": "Internal server error."})
            return

        self._send_json(404, {"error": "Not found."})

    def do_PATCH(self) -> None:  # noqa: N802
        self.do_POST()

    def do_DELETE(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        headers = self._headers_dict()
        if path.startswith("/api/"):
            try:
                status, payload, extra = api.handle_api("DELETE", self.path, headers, b"")
                self._send_json(status, payload, extra)
            except api.ApiError as exc:
                self._send_json(exc.status, {"error": exc.message})
            except Exception:
                self._send_json(500, {"error": "Internal server error."})
            return
        self._send_json(404, {"error": "Not found."})

    def log_message(self, _format: str, *_args) -> None:  # keep secrets out of logs
        return


class DashboardServer:
    def __init__(self) -> None:
        host = os.environ.get("HOST", "0.0.0.0")
        port = int(os.environ.get("PORT", "8080"))
        self.server = ThreadingHTTPServer((host, port), Handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever, name="zedhellking-dashboard", daemon=True
        )

    def start(self) -> None:
        self.thread.start()
        port = self.server.server_address[1]
        print(f"[dashboard] ZEDHELLKING listening on 0.0.0.0:{port}", flush=True)


async def run() -> None:
    require_configuration()  # refuses to start without DASHBOARD_PASSWORD
    from src.dashboard.runner import Runner

    server = DashboardServer()
    server.start()

    runner = Runner()
    try:
        await asyncio.gather(runner.run(), runner.periodic_loop())
    finally:
        server.server.shutdown()


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("[bot] stopped by user.", flush=True)
    except Exception as exc:
        print(f"[fatal] {type(exc).__name__}: {exc}", flush=True)
        for frame in traceback.extract_tb(exc.__traceback__):
            print(f"[trace] {Path(frame.filename).name}:{frame.lineno} in {frame.name}()", flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
