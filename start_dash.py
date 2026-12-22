#!/usr/bin/env python3
"""Small dashboard + auto-reply + scheduled-message runner for fbchat-v2.

Place this file in the fbchat-v2 repository root and create account.json beside it.
The script uses fbchat-v2's own async E2EE/MQTT listener and sender methods.
"""
from __future__ import annotations

import asyncio
import base64
import html
import json
import os
import re
import sys
import threading
import time
import traceback
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

ACCOUNT_FILE = ROOT / "account.json"
CONFIG_FILE = ROOT / "bot_config.json"
STATE_DIR = ROOT / ".state"
DEVICE_FILE = STATE_DIR / "e2ee_device.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "targetIDs": [],
    "replyMessage": "مرحباً، وصلتني رسالتك.",
    "replyDelaySeconds": 4,
    "timerMessage": "مرحباً، هذه رسالة دورية تلقائية.",
    "timerMinutes": 5,
    "timerEnabled": False,
}


def log(tag: str, message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] [{tag}] {message}", flush=True)


def atomic_json_write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(temp, 0o600)
    os.replace(temp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _cookie_items_to_header(items: Any) -> str:
    """Convert common browser-export/FCA cookie arrays to a Cookie header."""
    if not isinstance(items, list):
        return ""
    pairs: dict[str, str] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("key")
        value = item.get("value")
        if not isinstance(name, str) or not name.strip() or value is None:
            continue
        domain = str(item.get("domain") or "").lower().lstrip(".")
        if domain and not (domain == "facebook.com" or domain.endswith(".facebook.com") or domain == "messenger.com" or domain.endswith(".messenger.com")):
            continue
        pairs[name.strip()] = str(value)
    return "; ".join(f"{name}={value}" for name, value in pairs.items())


def load_account_cookies() -> str:
    if not ACCOUNT_FILE.exists():
        atomic_json_write(ACCOUNT_FILE, {"cookies": ""})
        raise RuntimeError(
            "تم إنشاء account.json. ضع Cookie الحساب في الحقل cookies ثم شغّل الملف مرة أخرى."
        )
    try:
        account = json.loads(ACCOUNT_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("account.json ليس JSON صالحًا.") from exc

    cookies = ""
    if isinstance(account, str):
        cookies = account.strip()
    elif isinstance(account, list):
        # Supports cookie-export arrays and FCA appState arrays (name/key + value).
        cookies = _cookie_items_to_header(account)
    elif isinstance(account, dict):
        raw_cookies = account.get("cookies") or account.get("cookie")
        if isinstance(raw_cookies, str):
            cookies = raw_cookies.strip()
        elif isinstance(raw_cookies, list):
            cookies = _cookie_items_to_header(raw_cookies)
        elif isinstance(account.get("appState"), list):
            cookies = _cookie_items_to_header(account["appState"])
        elif all(isinstance(account.get(k), (str, int)) for k in ("c_user", "xs")):
            # Also accepts a simple name:value cookie object.
            cookies = "; ".join(
                f"{k}={v}" for k, v in account.items()
                if isinstance(v, (str, int)) and k not in {"cookies", "cookie"}
            )

    if not cookies:
        shape = type(account).__name__
        raise RuntimeError(
            f"صيغة account.json غير مدعومة (نوع JSON: {shape}). "
            'المطلوب إما {"cookies": "c_user=...; xs=...; datr=...; fr=..."} '
            "أو مصفوفة Cookie تحتوي عناصر name/value أو key/value. "
            "لم يتم عرض أي قيم سرية."
        )
    try:
        os.chmod(ACCOUNT_FILE, 0o600)
    except OSError:
        pass
    return cookies


def parse_targets(raw: str) -> list[str]:
    """Accept comma-separated numeric IDs, Messenger JIDs, or profile/thread URLs."""
    result: list[str] = []
    for piece in raw.split(","):
        item = piece.strip()
        if not item:
            continue
        if item.startswith(("http://", "https://")):
            parsed = urlparse(item)
            segments = [s for s in parsed.path.split("/") if s]
            item = segments[-1] if segments else ""
        item = item.split("?", 1)[0].split("#", 1)[0].strip().strip("/")
        match = re.search(r"(?:\d{5,}(?::\d+)?@[A-Za-z0-9._-]+|\d{5,})$", item)
        if match:
            item = match.group(0)
        if item and item not in result:
            result.append(item)
    return result


class Settings:
    def __init__(self) -> None:
        if CONFIG_FILE.exists():
            try:
                loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise RuntimeError("bot_config.json غير صالح JSON.") from exc
            if not isinstance(loaded, dict):
                raise RuntimeError("bot_config.json يجب أن يكون كائن JSON وليس قائمة أو نصًا. أعد تسميته مؤقتًا ليُنشأ ملف إعدادات جديد.")
            self.data = {**DEFAULT_CONFIG, **loaded}
        else:
            self.data = dict(DEFAULT_CONFIG)
            atomic_json_write(CONFIG_FILE, self.data)
        raw_targets = self.data.get("targetIDs", [])
        if isinstance(raw_targets, str):
            targets_text = raw_targets
        elif isinstance(raw_targets, list):
            targets_text = ",".join(map(str, raw_targets))
        else:
            targets_text = ""
        self.data["targetIDs"] = parse_targets(targets_text)
        self.lock = threading.RLock()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.changed: asyncio.Event | None = None

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.data)

    def update(self, values: dict[str, Any]) -> None:
        with self.lock:
            self.data = {**self.data, **values}
            atomic_json_write(CONFIG_FILE, self.data)
        if self.loop and self.changed:
            self.loop.call_soon_threadsafe(self.changed.set)


SETTINGS = Settings()


def make_page(config: dict[str, Any], status: str) -> str:
    targets = html.escape(", ".join(config.get("targetIDs", [])))
    reply = html.escape(str(config.get("replyMessage", "")))
    timer_message = html.escape(str(config.get("timerMessage", "")))
    timer_minutes = int(config.get("timerMinutes", 5))
    reply_delay = int(config.get("replyDelaySeconds", 4))
    enabled = bool(config.get("timerEnabled", False))
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Messenger Auto Reply</title><style>
*{{box-sizing:border-box}}body{{font-family:Arial,sans-serif;background:#0d0f12;color:#f5f6fa;padding:22px;margin:0}}
.container{{max-width:620px;margin:20px auto;background:#171b24;border:1px solid #303746;border-radius:14px;padding:24px}}
h2{{text-align:center;color:#4aa3ff;margin:0 0 6px}}.sub{{text-align:center;color:#aab3c2;margin:0 0 22px;font-size:13px}}
label{{display:block;margin:15px 0 6px;color:#c6cfdd;font-weight:bold}}input,textarea,select{{width:100%;padding:12px;border:1px solid #343d4d;border-radius:8px;background:#0f131a;color:#fff;font-size:14px}}
textarea{{min-height:82px;resize:vertical}}button{{width:100%;margin-top:20px;padding:13px;background:#1684ef;color:white;border:0;border-radius:8px;font-size:16px;font-weight:bold;cursor:pointer}}
.status{{margin-top:16px;text-align:center;color:#70df9b;font-size:13px}}.hint{{color:#9aa5b5;font-size:12px;line-height:1.7;margin-top:5px}}
</style></head><body><main class="container"><h2>Messenger Auto Reply</h2><p class="sub">رد تلقائي + رسالة دورية — FBChat-v2</p>
<form method="post" action="/update">
<label>معرفات المحادثات أو روابطها (افصل بينها بفاصلة):</label>
<input name="targetIDs" value="{targets}" placeholder="123456789, 987654321@msgr" required>
<p class="hint">للمحادثة العادية استخدم Thread ID الرقمي. للمحادثة الفردية المشفرة يمكن استخدام Chat JID مثل 123456789@msgr. والرد التلقائي يطابق أيضًا Sender ID.</p>
<label>نص الرد التلقائي:</label><textarea name="replyMessage" required>{reply}</textarea>
<label>التأخير قبل الرد (بالثواني):</label><input type="number" name="replyDelaySeconds" min="1" max="3600" value="{reply_delay}" required>
<hr style="border:0;border-top:1px dashed #354052;margin:22px 0">
<label>نظام الرسالة الدورية:</label><select name="timerEnabled"><option value="true" {'selected' if enabled else ''}>تشغيل الإرسال الدوري</option><option value="false" {'selected' if not enabled else ''}>إيقاف الإرسال الدوري</option></select>
<label>نص الرسالة الدورية:</label><textarea name="timerMessage">{timer_message}</textarea>
<label>وقت تكرار الإرسال (بالدقائق):</label><input type="number" name="timerMinutes" min="1" max="10080" value="{timer_minutes}" required>
<button type="submit">حفظ وتحديث الإعدادات</button></form>
<div class="status">الحالة: {html.escape(status)} | الرد التلقائي يعمل على الرسائل الواردة للمحادثات المحددة.</div>
</main></body></html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "FBChatDash/1.0"

    def _authorized(self) -> bool:
        password = os.environ.get("DASHBOARD_PASSWORD", "")
        if not password:
            return True
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        try:
            decoded = base64.b64decode(header[6:]).decode("utf-8")
            _username, supplied = decoded.split(":", 1)
            return supplied == password
        except Exception:
            return False

    def _send(self, code: int, body: str, content_type: str = "text/html; charset=utf-8") -> None:
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if not self._authorized():
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="FBChat dashboard"')
            self.end_headers()
            return
        self._send(200, make_page(SETTINGS.snapshot(), BOT_STATUS))

    def do_POST(self) -> None:  # noqa: N802
        if not self._authorized():
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="FBChat dashboard"')
            self.end_headers()
            return
        if self.path != "/update":
            self._send(404, "Not found")
            return
        try:
            length = min(int(self.headers.get("Content-Length", "0")), 100_000)
            form = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            get = lambda key, default="": form.get(key, [default])[0]
            values = {
                "targetIDs": parse_targets(get("targetIDs")),
                "replyMessage": get("replyMessage").strip(),
                "replyDelaySeconds": max(1, min(3600, int(get("replyDelaySeconds", "4")))),
                "timerMessage": get("timerMessage").strip(),
                "timerMinutes": max(1, min(10080, int(get("timerMinutes", "5")))),
                "timerEnabled": get("timerEnabled") == "true",
            }
            SETTINGS.update(values)
        except (ValueError, UnicodeDecodeError) as exc:
            self._send(400, f"<p>إعداد غير صالح: {html.escape(str(exc))}</p><a href='/'>رجوع</a>")
            return
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()

    def log_message(self, _format: str, *_args: Any) -> None:
        return


BOT_STATUS = "جارٍ بدء التشغيل"


def start_dashboard() -> ThreadingHTTPServer:
    host = os.environ.get("DASH_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "3003"))
    if host not in {"127.0.0.1", "localhost", "::1"} and not os.environ.get("DASHBOARD_PASSWORD"):
        raise RuntimeError("عند فتح اللوحة خارج الجهاز، عيّن DASHBOARD_PASSWORD لحمايتها.")
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    threading.Thread(target=server.serve_forever, name="dashboard", daemon=True).start()
    log("dashboard", f"اللوحة تعمل على http://{host}:{port}/")
    return server


class AutoReplyRunner:
    def __init__(self, listener: Any, own_id: str) -> None:
        self.listener = listener
        self.own_id = str(own_id)
        self.chat_jids: dict[str, str] = {}
        self.seen_ids: deque[str] = deque(maxlen=4096)
        self.seen_set: set[str] = set()
        self.reply_tasks: set[asyncio.Task[Any]] = set()

    @staticmethod
    def _jid_alias(jid: str) -> str:
        return jid.split("@", 1)[0].split(":", 1)[0]

    def _target_matches(self, targets: list[str], sender_id: str, thread_id: str, chat_jid: str) -> bool:
        candidates = {x for x in (sender_id, thread_id, chat_jid) if x}
        if chat_jid:
            candidates.add(self._jid_alias(chat_jid))
        return bool(candidates.intersection(set(targets)))

    async def _send_to_target(self, target: str, text: str) -> None:
        jid = target if "@" in target else self.chat_jids.get(target, "")
        if jid:
            result = await self.listener.send_e2ee_message(jid, text)
            if not isinstance(result, dict):
                log("timer", f"استجابة الإرسال المشفر غير متوقعة: {type(result).__name__}؛ لن تتم إعادة المحاولة.")
            elif result.get("deliveryStatus") == "unknown":
                log("timer", f"تأكيد التسليم غير معروف للمحادثة المشفرة {target}؛ لم تتم إعادة المحاولة منعًا للتكرار.")
            else:
                log("timer", f"تم تنفيذ إرسال الرسالة الدورية عبر E2EE إلى {target}.")
            return
        if not target.isdigit():
            raise ValueError(f"معرف غير صالح للإرسال الدوري: {target}")
        await self.listener.send_message(int(target), text)
        log("timer", f"تم إرسال الرسالة الدورية إلى {target}.")

    async def _delayed_reply(self, target: str) -> None:
        delay = int(SETTINGS.snapshot().get("replyDelaySeconds", 4))
        await asyncio.sleep(delay)

        cfg = SETTINGS.snapshot()
        text = str(cfg.get("replyMessage", "")).strip()
        if not text:
            return

        await self._send_to_target(target, text)
        log("reply", f"تم إرسال الرد التلقائي بنفس طريقة الرسائل الدورية إلى {target}.")

    async def handle_event(self, event: dict[str, Any]) -> None:
        if not isinstance(event, dict):
            log("event", f"تم تجاهل حدث غير متوقع من النوع {type(event).__name__}.")
            return
        event_type = event.get("type")

        # Handle undecryptable E2EE arrivals using metadata only.
        # Never access message content or ciphertext.
        if event_type == "raw":
            raw = event.get("data")
            if not isinstance(raw, dict):
                return

            source = str(raw.get("from", ""))
            raw_type = str(raw.get("type", ""))
            inner = raw.get("data")

            if (
                source != "whatsmeow"
                or raw_type != "UndecryptableMessage"
                or not isinstance(inner, dict)
            ):
                return

            info = inner.get("Info", inner.get("info", {}))
            if not isinstance(info, dict):
                return

            chat = str(info.get("Chat", "")).strip()
            raw_id = str(info.get("ID", info.get("Id", ""))).strip()
            is_group = info.get("IsGroup")
            is_from_me = info.get("IsFromMe")

            cfg = SETTINGS.snapshot()
            targets = {
                str(x).strip()
                for x in cfg.get("targetIDs", [])
                if str(x).strip()
            }

            # Require an exact configured private-chat match.
            if not chat or chat not in targets:
                return
            if is_group is not False or is_from_me is not False:
                return
            if not raw_id:
                log("reply-skip", "حدث وصول بلا معرّف؛ تم تجاهله لمنع الرد المكرر.")
                return

            dedupe_key = "raw-e2ee:" + raw_id
            if dedupe_key in self.seen_set:
                return

            if len(self.seen_ids) == self.seen_ids.maxlen:
                old = self.seen_ids.popleft()
                self.seen_set.discard(old)

            self.seen_ids.append(dedupe_key)
            self.seen_set.add(dedupe_key)

            log(
                "recv",
                f"تم رصد وصول رسالة للمحادثة المحددة دون قراءة محتواها؛ "
                f"سيُرسل الرد بعد {cfg.get('replyDelaySeconds', 4)} ثانية."
            )

            task = asyncio.create_task(self._delayed_reply(chat))
            self.reply_tasks.add(task)

            def finish_raw_reply(done_task: asyncio.Task[Any]) -> None:
                self.reply_tasks.discard(done_task)
                if done_task.cancelled():
                    return
                error = done_task.exception()
                if error is not None:
                    log("reply-error", f"{type(error).__name__}: {error}")

            task.add_done_callback(finish_raw_reply)
            return

        if event_type != "e2eeMessage":
            if event_type in {"reconnected", "disconnected", "e2eeConnected", "error", "bridge_fatal"}:
                log("connection", str(event_type))
            return
        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        message_id = str(data.get("id") or data.get("messageID") or "")
        sender_id = str(data.get("senderId") or data.get("senderID") or "")
        thread_id = str(data.get("threadId") or data.get("threadID") or "")
        chat_jid = str(data.get("chatJid") or "")

        if event_type == "e2eeMessage":
            log(
                "e2ee-id",
                f"threadId={thread_id}; chatJid={chat_jid}; "
                f"senderId={sender_id}"
            )
        if not sender_id:
            log("event-debug", f"message skipped: sender identity unavailable; data_keys={','.join(sorted(data.keys()))}")
            return
        if sender_id == self.own_id:
            log("event-debug", "message skipped: sent by the logged-in account")
            return
        if message_id:
            if message_id in self.seen_set:
                return
            if len(self.seen_ids) == self.seen_ids.maxlen:
                old = self.seen_ids.popleft()
                self.seen_set.discard(old)
            self.seen_ids.append(message_id)
            self.seen_set.add(message_id)

        # Remember E2EE JIDs so a plain numeric target entered in the dashboard
        # can use E2EE for future scheduled messages after the first incoming E2EE event.
        if chat_jid:
            self.chat_jids[thread_id] = chat_jid
            self.chat_jids[sender_id] = chat_jid
            self.chat_jids[self._jid_alias(chat_jid)] = chat_jid

        cfg = SETTINGS.snapshot()
        targets = list(cfg.get("targetIDs", []))
        target_set = {str(x).strip() for x in targets if str(x).strip()}
        jid_alias = self._jid_alias(chat_jid) if chat_jid else ""

        sender_match = sender_id in target_set
        thread_match = thread_id in target_set
        chat_jid_match = chat_jid in target_set
        jid_alias_match = jid_alias in target_set

        matched = sender_match or thread_match or chat_jid_match or jid_alias_match

        def masked(value: str) -> str:
            digits = "".join(ch for ch in value if ch.isdigit())
            return "..." + digits[-4:] if digits else "-"

        log(
            "event-debug",
            f"ID diagnostic: configured_link_id={'1524586149518127' in target_set}; "
            f"sender_match={sender_match}; thread_match={thread_match}; "
            f"chat_jid_match={chat_jid_match}; jid_alias_match={jid_alias_match}; "
            f"sender_tail={masked(sender_id)}; thread_tail={masked(thread_id)}; "
            f"jid_alias_tail={masked(jid_alias)}; "
            f"thread_id_value={thread_id!r}"
        )

        if not matched:
            return

        log("recv", f"رسالة جديدة من المحادثة المحددة ({thread_id or chat_jid or sender_id})؛ سيُرسل الرد بعد {cfg.get('replyDelaySeconds', 4)} ثانية.")
        matched_target = next(
            (target for target in targets
             if target in {sender_id, thread_id, chat_jid, jid_alias}),
            ""
        )
        if not matched_target:
            return

        task = asyncio.create_task(self._delayed_reply(matched_target))
        self.reply_tasks.add(task)

        def finish_reply(done_task: asyncio.Task[Any]) -> None:
            self.reply_tasks.discard(done_task)
            if done_task.cancelled():
                return
            error = done_task.exception()
            if error is not None:
                log("reply-error", f"{type(error).__name__}: {error}")

        task.add_done_callback(finish_reply)

    async def timer_loop(self, changed: asyncio.Event) -> None:
        while True:
            changed.clear()
            cfg = SETTINGS.snapshot()
            if not cfg.get("timerEnabled") or not cfg.get("targetIDs") or not str(cfg.get("timerMessage", "")).strip():
                await changed.wait()
                continue
            interval = max(1, int(cfg.get("timerMinutes", 5))) * 60
            try:
                await asyncio.wait_for(changed.wait(), timeout=interval)
                continue  # settings changed; restart the interval
            except asyncio.TimeoutError:
                pass
            latest = SETTINGS.snapshot()
            if not latest.get("timerEnabled"):
                continue
            text = str(latest.get("timerMessage", "")).strip()
            for target in list(latest.get("targetIDs", [])):
                try:
                    await self._send_to_target(target, text)
                except Exception as exc:
                    log("timer-error", f"فشل الإرسال إلى {target}: {type(exc).__name__}: {exc}")


async def run_bot() -> None:
    global BOT_STATUS
    from _core._session import dataGetHome
    from _core._transport import AccountTransport
    from _messaging._listening_e2ee import listeningE2EEEvent

    cookies = load_account_cookies()
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(STATE_DIR, 0o700)
    except OSError:
        pass

    loop = asyncio.get_running_loop()
    SETTINGS.loop = loop
    SETTINGS.changed = asyncio.Event()

    log("startup", "تم تحميل Cookie من account.json (لن يتم عرض قيمتها).")
    log("startup", "جاري فتح AccountTransport...")
    async with AccountTransport():
        log("login", "جاري التحقق من Cookie وإنشاء جلسة Messenger...")
        data_fb = await dataGetHome(cookies)
        log("login", f"استجابة إنشاء الجلسة: {type(data_fb).__name__}.")
        if not isinstance(data_fb, dict) or not str(data_fb.get("FacebookID") or "").isdigit():
            raise RuntimeError("فشل تسجيل الدخول. تحقق من Cookie داخل account.json.")
        own_id = str(data_fb["FacebookID"])
        log("login", f"تم تسجيل الدخول. Account ID: {own_id}")

        log("startup", "تم إنشاء جلسة الحساب؛ جاري تهيئة مستمع MQTT/E2EE...")
        listener = listeningE2EEEvent(
            data_fb,
            device_path=str(DEVICE_FILE),
            e2ee_memory_only=False,
            enable_e2ee=True,
            log_level="trace",
            debug_errors=True,
        )
        runner = AutoReplyRunner(listener, own_id)
        events: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=1000)

        def enqueue(event: dict[str, Any]) -> None:
            if isinstance(event, dict):
                payload = event.get("data")
                data_keys = ",".join(sorted(str(k) for k in payload.keys())) if isinstance(payload, dict) else "non-dict"
                log("event-debug", f"callback type={event.get('type')!r}; data_keys={data_keys}")
            else:
                log("event-debug", f"callback received unexpected type={type(event).__name__}")
            if events.full():
                try:
                    events.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            events.put_nowait(event)

        def on_event(event: dict[str, Any]) -> None:
            if not isinstance(event, dict):
                log("event", f"تم تجاهل callback غير متوقع من النوع {type(event).__name__}.")
                return
            try:
                loop.call_soon_threadsafe(enqueue, event)
            except RuntimeError:
                pass

        listener.on_message(on_event)
        listener_task = asyncio.create_task(listener.connect_mqtt(), name="fbchat-v2-listener")
        timer_task: asyncio.Task[Any] | None = None
        dashboard: ThreadingHTTPServer | None = None
        try:
            log("connection", "في انتظار جاهزية MQTT وE2EE...")
            ready = await asyncio.to_thread(
                listener.wait_until_connected,
                listener.startup_timeout,
                require_e2ee=True,
            )
            if not ready:
                raise TimeoutError("لم يكتمل اتصال E2EE ضمن المهلة المحددة.")
            BOT_STATUS = "متصل"
            dashboard = start_dashboard()
            timer_task = asyncio.create_task(runner.timer_loop(SETTINGS.changed), name="scheduled-message-timer")
            log("bot", "البوت جاهز. افتح http://127.0.0.1:3003/ للتحكم.")

            while True:
                if listener_task.done():
                    listener_task.result()
                    raise RuntimeError("توقّف مستمع fbchat-v2 بشكل غير متوقع.")
                try:
                    event = await asyncio.wait_for(events.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                try:
                    await runner.handle_event(event)
                except Exception as exc:
                    log("event-error", f"{type(exc).__name__}: {exc}")
        finally:
            BOT_STATUS = "متوقف"
            if timer_task:
                timer_task.cancel()
                try:
                    await timer_task
                except asyncio.CancelledError:
                    pass
            for task in list(runner.reply_tasks):
                task.cancel()
            if dashboard:
                dashboard.shutdown()
                dashboard.server_close()
            listener.stop()
            try:
                await asyncio.wait_for(listener_task, timeout=5)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                if not listener_task.done():
                    listener_task.cancel()


def main() -> None:
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        log("bot", "تم إيقاف البوت بواسطة المستخدم.")
    except Exception as exc:
        BOT_STATUS = "خطأ"
        detail = str(exc) if type(exc).__name__ == "BridgeStartupError" else ""
        log("fatal", f"{type(exc).__name__}: {detail or 'تعذر بدء التشغيل.'}")
        # Print filenames/line numbers only; never dump cookies or local variables.
        for frame in traceback.extract_tb(exc.__traceback__):
            log("trace", f"{Path(frame.filename).name}:{frame.lineno} في {frame.name}()")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
