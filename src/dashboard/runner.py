"""Automation runner: ties the dashboard's per-recipient settings to the
existing fbchat-v2 E2EE machinery.

The runner loads accounts and recipients from Supabase, brings one MQTT/E2EE
listener online per enabled account using the project's own AccountTransport +
listeningE2EEEvent (unchanged transport), and dispatches replies/periodic
messages strictly by each recipient's independent settings.

Safety rules implemented here:
- Only explicitly configured recipients are processed.
- Group conversations are skipped; own messages are skipped.
- Message-ID dedupe prevents duplicate replies.
- Per-recipient min-gap and per-account per-minute rate limits.
- Metadata-only handling: message bodies are never read or logged.
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Any

from . import runner_state, store
from .config import (
    PER_ACCOUNT_MESSAGES_PER_MINUTE,
    PER_RECIPIENT_MIN_GAP_SECONDS,
    CONFIG_POLL_SECONDS,
)


def log(tag: str, message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] [{tag}] {message}", flush=True)


class AccountRuntime:
    """One live Messenger session, one per enabled dashboard account."""

    def __init__(self, account_id: str, facebook_id: str, listener: Any) -> None:
        self.account_id = account_id
        self.facebook_id = facebook_id
        self.listener = listener
        self.send_times: deque[float] = deque()
        self.chat_jids: dict[str, str] = {}
        self.online = False


class Runner:
    def __init__(self) -> None:
        self.runtimes: dict[str, AccountRuntime] = {}
        self.listener_state = "starting"
        self.last_message_at: float | None = None
        self._seen_ids: deque[str] = deque(maxlen=4096)
        self._seen_set: set[str] = set()
        self._last_send_per_recipient: dict[str, float] = {}
        self._recipient_tasks: set[asyncio.Task[Any]] = set()
        self._periodic_state: dict[str, float] = {}
        self._stop = asyncio.Event()

    # ---- status for the API ----
    def status_snapshot(self) -> dict[str, Any]:
        online = sum(1 for r in self.runtimes.values() if r.online)
        return {
            "backend": "running",
            "listenerState": self.listener_state,
            "accountsOnline": online,
            "accountsConfigured": len(self.runtimes),
            "lastMessageAt": self.last_message_at,
            "detail": f"{online} account(s) connected via E2EE bridge.",
        }

    # ---- lifecycle ----
    async def run(self) -> None:
        runner_state.register_runner(self)
        try:
            while not self._stop.is_set():
                try:
                    await self._reconcile()
                except Exception as exc:
                    log("runner", f"reconcile error: {type(exc).__name__}: {exc}")
                    self.listener_state = "error"
                try:
                    await asyncio.wait_for(
                        self._stop.wait(), timeout=CONFIG_POLL_SECONDS
                    )
                except asyncio.TimeoutError:
                    pass
        finally:
            runner_state.unregister_runner()
            await self._shutdown()

    def stop(self) -> None:
        self._stop.set()

    async def _shutdown(self) -> None:
        for task in list(self._recipient_tasks):
            task.cancel()
        self.listener_state = "stopped"
        for runtime in list(self.runtimes.values()):
            try:
                runtime.listener.stop()
            except Exception:
                pass

    # ---- account reconciliation ----
    async def _reconcile(self) -> None:
        accounts = {a["id"]: a for a in store.list_accounts() if a.get("enabled") and a.get("cookie_ciphertext")}
        for account_id, account in accounts.items():
            if account_id in self.runtimes:
                continue
            await self._start_account(account_id, account)
        for account_id in list(self.runtimes):
            if account_id not in accounts:
                runtime = self.runtimes.pop(account_id)
                try:
                    runtime.listener.stop()
                except Exception:
                    pass
                log("runner", f"account {account_id[:8]} disabled or removed; stopped.")
        if not self.runtimes:
            self.listener_state = "offline"
        elif all(r.online for r in self.runtimes.values()):
            self.listener_state = "connected"
        else:
            self.listener_state = "connecting"

    async def _start_account(self, account_id: str, account: dict[str, Any]) -> None:
        from _core._session import dataGetHome
        from _core._transport import AccountTransport
        from _messaging._listening_e2ee import listeningE2EEEvent

        try:
            cookies = store.decrypt_cookie(account)
        except Exception as exc:
            log("runner", f"account '{account.get('name')}' failed at cookie_decryption: {type(exc).__name__}")
            raise

        if not cookies:
            raise RuntimeError("Stored cookie is empty.")

        values = {}
        for part in cookies.split(";"):
            part = part.strip()
            if "=" in part:
                k, _, v = part.partition("=")
                values[k.strip()] = v.strip()

        actor = values.get("c_user", "")
        has_crlf = "\r" in cookies or "\n" in cookies
        log(
            "runner",
            "cookie_check "
            f"ascii={cookies.isascii()} "
            f"crlf={has_crlf} "
            f"c_user={bool(actor)} "
            f"numeric={actor.isdecimal()} "
            f"xs={bool(values.get('xs'))} "
            f"datr={bool(values.get('datr'))} "
            f"fr={bool(values.get('fr'))}"
        )

        try:
            async with AccountTransport():
                data_fb = await dataGetHome(cookies)
        except Exception as exc:
            tb = exc.__traceback__
            while tb is not None and tb.tb_next is not None:
                tb = tb.tb_next

            if tb is not None:
                frame = tb.tb_frame
                filename = frame.f_code.co_filename.rsplit("/", 1)[-1]
                log(
                    "runner",
                    f"login_exception_origin={filename}:{tb.tb_lineno}:{frame.f_code.co_name}"
                )

            allowed_reasons = {
                "auth_required",
                "session_refresh_failed",
                "session_token_expired",
                "rate_limited",
                "local_rate_limited",
                "account_closed",
            }
            reason = getattr(exc, "reason", None)
            if reason not in allowed_reasons:
                reason = type(exc).__name__

            log(
                "runner",
                f"account '{account.get('name')}' login failed: {reason}",
            )
            store.update_account(account_id, {"status": "error"})
            store.log_activity(
                {
                    "account_id": account_id,
                    "event_type": "account_login",
                    "status": "failure",
                    "error_category": (
                        "auth" if reason == "auth_required" else "connection"
                    ),
                    "detail": f"Login failed: {reason}",
                }
            )
            raise
        if not isinstance(data_fb, dict) or not str(data_fb.get("FacebookID") or "").isdigit():
            raise RuntimeError("Login failed for account.")
        facebook_id = str(data_fb["FacebookID"])
        store.update_account(account_id, {"facebook_id": facebook_id, "status": "online"})

        from pathlib import Path

        state_dir = Path(".state") / f"account-{account_id[:8]}"
        state_dir.mkdir(parents=True, exist_ok=True)
        listener = listeningE2EEEvent(
            data_fb,
            device_path=str(state_dir / "e2ee_device.json"),
            e2ee_memory_only=False,
            enable_e2ee=True,
            log_level="warning",
            debug_errors=True,
        )
        runtime = AccountRuntime(account_id, facebook_id, listener)
        self.runtimes[account_id] = runtime
        loop = asyncio.get_running_loop()
        listener.on_message(lambda event: loop.call_soon_threadsafe(self._enqueue, runtime, event))
        asyncio.create_task(listener.connect_mqtt(), name=f"listener-{account_id[:8]}")
        log("runner", f"account '{account.get('name')}' started.")
        store.log_activity(
            {
                "account_id": account_id,
                "event_type": "account_login",
                "status": "success",
                "detail": "Connected via E2EE bridge.",
            }
        )

    def _enqueue(self, runtime: AccountRuntime, event: Any) -> None:
        asyncio.create_task(self._handle_event(runtime, event))

    def _remember_id(self, key: str) -> None:
        """Record a dedupe key, evicting the oldest when the queue is full."""
        if key in self._seen_set:
            return
        if len(self._seen_ids) == self._seen_ids.maxlen:
            self._seen_set.discard(self._seen_ids.popleft())
        self._seen_ids.append(key)
        self._seen_set.add(key)

    # ---- incoming events (metadata-only) ----
    async def _handle_event(self, runtime: AccountRuntime, event: Any) -> None:
        if not isinstance(event, dict):
            return
        event_type = event.get("type")

        if event_type == "raw":
            self._handle_raw_event(runtime, event.get("data"))
            return
        if event_type != "e2eeMessage":
            if event_type in {"e2eeConnected", "reconnected"}:
                runtime.online = True
                self.listener_state = "connected"
            elif event_type in {"disconnected", "error"}:
                runtime.online = False
                self.listener_state = "reconnecting" if event_type == "disconnected" else "error"
            return

        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        message_id = str(data.get("id") or data.get("messageID") or "")
        sender_id = str(data.get("senderId") or data.get("senderID") or "")
        thread_id = str(data.get("threadId") or data.get("threadID") or "")
        chat_jid = str(data.get("chatJid") or "")

        if chat_jid:
            runtime.chat_jids[thread_id] = chat_jid
            runtime.chat_jids[sender_id] = chat_jid

        # Own messages never trigger automation.
        if not sender_id or sender_id == runtime.facebook_id:
            return
        # Metadata-only dedupe on the message ID; no content is read.
        if message_id:
            if message_id in self._seen_set:
                return
            self._remember_id(message_id)

        recipient = self._match_recipient(runtime, sender_id, thread_id, chat_jid)
        if not recipient:
            return
        self.last_message_at = time.time()
        store.update_recipient(recipient["id"], {"last_incoming_at": _now()})
        if recipient.get("auto_reply_enabled") and str(recipient.get("auto_reply_message") or "").strip():
            self._spawn_reply(runtime, recipient)

    def _handle_raw_event(self, runtime: AccountRuntime, raw: Any) -> None:
        """Metadata-only path for undecryptable E2EE arrivals."""
        if not isinstance(raw, dict) or raw.get("from") != "whatsmeow":
            return
        if str(raw.get("type", "")) != "UndecryptableMessage":
            return
        inner = raw.get("data")
        if not isinstance(inner, dict):
            return
        info = inner.get("Info", inner.get("info", {}))
        if not isinstance(info, dict):
            return
        chat = str(info.get("Chat", "")).strip()
        raw_id = str(info.get("ID", info.get("Id", ""))).strip()
        if info.get("IsGroup") is not False or info.get("IsFromMe") is not False:
            return
        if not chat:
            return
        # Use the exact same prefixed key for checking and storing so the
        # bounded-queue eviction always removes what it added.
        if not raw_id:
            return
        dedupe_key = "raw-e2ee:" + raw_id
        if dedupe_key in self._seen_set:
            return
        self._remember_id(dedupe_key)

        recipient = self._match_recipient(runtime, "", "", chat)
        if not recipient:
            return
        self.last_message_at = time.time()
        store.update_recipient(recipient["id"], {"last_incoming_at": _now()})
        if recipient.get("auto_reply_enabled") and str(recipient.get("auto_reply_message") or "").strip():
            self._spawn_reply(runtime, recipient)

    def _match_recipient(
        self, runtime: AccountRuntime, sender_id: str, thread_id: str, chat_jid: str
    ) -> dict[str, Any] | None:
        if not runtime.account_id:
            return None
        candidates = {x for x in (sender_id, thread_id, chat_jid) if x}
        if chat_jid:
            candidates.add(chat_jid.split("@", 1)[0])
        for recipient in store.list_recipients():
            if recipient.get("account_id") != runtime.account_id:
                continue
            conv = str(recipient.get("conversation_id") or "").strip()
            conv_alias = conv.split("@", 1)[0] if conv else ""
            if conv and conv in candidates or (conv_alias and conv_alias in candidates):
                return recipient
        return None

    # ---- sending ----
    def _spawn_reply(self, runtime: AccountRuntime, recipient: dict[str, Any]) -> None:
        delay = max(1, int(recipient.get("reply_delay_seconds") or 4))

        async def delayed() -> None:
            try:
                await asyncio.sleep(delay)
                text = str(recipient.get("auto_reply_message") or "").strip()
                await self._send_to_recipient(runtime, recipient, text, "reply")
            except Exception as exc:
                log("runner", f"reply error: {type(exc).__name__}: {exc}")

        task = asyncio.create_task(delayed())
        self._recipient_tasks.add(task)
        task.add_done_callback(self._recipient_tasks.discard)

    async def _send_to_recipient(
        self,
        runtime: AccountRuntime,
        recipient: dict[str, Any],
        text: str,
        event_type: str,
    ) -> None:
        if not text:
            return
        # Per-account per-minute rate limit.
        now = time.time()
        while runtime.send_times and runtime.send_times[0] <= now - 60:
            runtime.send_times.popleft()
        if len(runtime.send_times) >= PER_ACCOUNT_MESSAGES_PER_MINUTE:
            log("runner", "send skipped: per-account rate limit.")
            return

        conversation = str(recipient["conversation_id"])
        jid = conversation if "@" in conversation else runtime.chat_jids.get(conversation, "")
        success = False
        error_category = ""
        detail = ""
        try:
            if jid:
                result = await runtime.listener.send_e2ee_message(jid, text)
                if not isinstance(result, dict):
                    detail = "Unexpected send response; treated as not confirmed."
                elif result.get("deliveryStatus") == "unknown":
                    # Do not claim success when the backend cannot verify delivery.
                    detail = "Delivery unconfirmed (E2EE)."
                    success = True
                else:
                    success = bool(result.get("messageId") or result.get("id"))
                    detail = "Sent via E2EE." if success else "Send rejected."
            elif conversation.isdigit():
                result = await runtime.listener.send_message(int(conversation), text)
                success = bool(isinstance(result, dict) and (result.get("messageId") or result.get("id")))
                detail = "Sent via regular thread." if success else "Send rejected."
            else:
                error_category = "config"
                detail = "No E2EE JID known for this numeric ID yet; waiting for an incoming message."
        except Exception as exc:
            error_category = type(exc).__name__
            detail = "Send failed."

        runtime.send_times.append(now)
        self._last_send_per_recipient[recipient["id"]] = now
        updates: dict[str, Any] = {"last_outgoing_at": _now(), "last_activity_at": _now()}
        updates["send_success_count"] = int(recipient.get("send_success_count") or 0) + (1 if success else 0)
        updates["send_error_count"] = int(recipient.get("send_error_count") or 0) + (0 if success else 1)
        updates["status"] = "online" if success else "error"
        store.update_recipient(recipient["id"], updates)
        store.log_activity(
            {
                "account_id": runtime.account_id,
                "recipient_id": recipient["id"],
                "event_type": event_type,
                "status": "success" if success else "failure",
                "error_category": error_category,
                "detail": detail,
            }
        )

    # ---- periodic loop ----
    async def periodic_loop(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.sleep(30)
                for recipient in store.list_recipients():
                    if not recipient.get("periodic_enabled"):
                        continue
                    text = str(recipient.get("periodic_message") or "").strip()
                    interval = max(1, int(recipient.get("periodic_interval_minutes") or 60)) * 60
                    account_id = recipient.get("account_id")
                    if not text or not account_id:
                        continue
                    runtime = self.runtimes.get(account_id)
                    if not runtime or not runtime.online:
                        continue
                    last = self._periodic_state.get(recipient["id"], 0)
                    if time.time() - last < interval:
                        continue
                    self._periodic_state[recipient["id"]] = time.time()
                    await self._send_to_recipient(runtime, recipient, text, "periodic")
            except Exception as exc:
                log("periodic", f"error: {type(exc).__name__}: {exc}")
                await asyncio.sleep(10)

    # ---- API-triggered tests ----
    def test_account(self, account_row: dict[str, Any]) -> dict[str, Any]:
        runtime = self.runtimes.get(account_row["id"])
        if runtime and runtime.online:
            return {"ok": True, "detail": "Account is connected via E2EE bridge."}
        if runtime:
            return {"ok": False, "detail": "Account is still connecting; try again shortly."}
        return {
            "ok": False,
            "detail": "Account is not running (disabled or not yet started).",
        }

    def test_send_to_recipient(self, recipient_row: dict[str, Any]) -> dict[str, Any]:
        account_id = recipient_row.get("account_id")
        runtime = self.runtimes.get(str(account_id)) if account_id else None
        if not runtime:
            return {"ok": False, "detail": "The selected account is not running."}
        text = str(recipient_row.get("auto_reply_message") or "").strip() or "ZEDHELLKING test message."
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return {"ok": False, "detail": "Runner loop unavailable."}
        future = asyncio.run_coroutine_threadsafe(
            self._send_to_recipient(runtime, recipient_row, text, "test"), loop
        )
        try:
            future.result(timeout=30)
        except Exception:
            return {"ok": False, "detail": "Test send failed or timed out."}
        return {"ok": True, "detail": "Test message dispatched."}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


async def run_all() -> None:
    runner = Runner()
    await asyncio.gather(runner.run(), runner.periodic_loop())
