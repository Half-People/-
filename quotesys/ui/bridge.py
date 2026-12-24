"""前端指令橋接。

前端（webui2 視窗或 HTTP 預覽）送來的請求長這樣：

    {"cmd": "quote.preview", "payload": {"spec": {...}}}

`Bridge.dispatch()` 回傳可直接序列化的 dict，固定包含 `ok`；
失敗時附上 `error`（或 `problems`），前端不必解析例外。

所有狀態（連線、訊息快取、報價單）都留在 Bridge，頁面重新載入不會遺失。
"""

import threading
from collections import deque

from ..config import (
    DEFAULT_CLIENT_HOST,
    DEFAULT_HOST,
    DEFAULT_PORT,
    EVENT_BUFFER_SIZE,
    AppPaths,
)
from ..domain import QuoteError, build_quote
from ..domain.catalog import catalog_snapshot
from ..storage import Database
from ..transport.client import RoomClient
from ..transport.server import QuoteServer


class Bridge:
    def __init__(
        self,
        paths: AppPaths | None = None,
        database: Database | None = None,
        server: QuoteServer | None = None,
        default_name: str = "訪客",
    ):
        self.paths = paths or AppPaths()
        self.db = database or Database(self.paths.db, self.paths.seed)
        # 傳入既有的 server 時代表這是附加在共用伺服器上的客戶端 Bridge：
        # 共用同一個伺服器與資料庫，但各自有自己的 RoomClient 與訊息佇列。
        self._owns_server = server is None
        self.server = server or QuoteServer((DEFAULT_HOST, DEFAULT_PORT), database=self.db)
        self.default_name = default_name
        self.client: RoomClient | None = None
        self.messages: deque[dict] = deque(maxlen=EVENT_BUFFER_SIZE)
        self._seq = 0
        self._lock = threading.RLock()

    # ------------------------------------------------------------ 分派

    def dispatch(self, command: str, payload: dict | None = None) -> dict:
        payload = payload or {}
        handler = getattr(self, "_cmd_" + command.replace(".", "_"), None)
        if handler is None:
            return {"ok": False, "error": f"未知的指令：{command}"}
        try:
            return handler(payload)
        except QuoteError as exc:
            return {"ok": False, "error": "報價條件有誤", "problems": exc.problems}
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": str(exc)}
        except Exception as exc:  # pragma: no cover - 保底，讓 UI 不要白畫面
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    # ------------------------------------------------------------ 伺服器

    def _cmd_server_status(self, payload):
        status = self.server.status()
        status.update({"db_path": str(self.paths.db), "log_path": str(self.paths.log)})
        return {"ok": True, "status": status}

    def _cmd_server_start(self, payload):
        if self.server.running:
            return {"ok": True, "status": self.server.status(), "message": "伺服器已在執行"}
        host = str(payload.get("host") or DEFAULT_HOST)
        port = payload.get("port")
        port = DEFAULT_PORT if port is None else int(port)
        self.server.address = (host, port)
        actual = self.server.start()
        return {"ok": True, "port": actual, "status": self.server.status(), "message": f"已開始監聽 {host}:{actual}"}

    def _cmd_server_stop(self, payload):
        self.server.stop()
        return {"ok": True, "status": self.server.status(), "message": "伺服器已停止"}

    def _cmd_server_log(self, payload):
        limit = int(payload.get("limit") or 120)
        return {"ok": True, "lines": self.server.recent_log(limit)}

    def _cmd_server_questions(self, payload):
        return {"ok": True, "questions": self.db.list_questions(), "stats": self.db.stats()}

    def _cmd_server_add_question(self, payload):
        question_id = self.db.add_question(
            payload.get("question", ""), payload.get("answer", ""), payload.get("category") or "報價"
        )
        return {"ok": True, "id": question_id, "questions": self.db.list_questions()}

    def _cmd_server_delete_question(self, payload):
        deleted = self.db.delete_question(int(payload.get("id") or 0))
        return {"ok": True, "deleted": deleted, "questions": self.db.list_questions()}

    def _cmd_server_quotes(self, payload):
        limit = int(payload.get("limit") or 20)
        return {"ok": True, "quotes": self.db.recent_quotes(limit)}

    def _cmd_server_quote(self, payload):
        quote = self.db.get_quote(int(payload.get("id") or 0))
        if quote is None:
            return {"ok": False, "error": "找不到這張報價單"}
        return {"ok": True, "quote": quote}

    def _cmd_server_chat(self, payload):
        limit = int(payload.get("limit") or 60)
        return {"ok": True, "chat": self.db.recent_chat(limit)}

    # ------------------------------------------------------------ 客戶端

    def _client_status(self):
        client = self.client
        return {
            "connected": bool(client and client.connected),
            "name": client.name if client else self.default_name,
            "host": client.host if client else DEFAULT_CLIENT_HOST,
            "port": client.port if client else DEFAULT_PORT,
            "server_name": client.server_name if client else None,
            "client_id": client.client_id if client else None,
            "last_error": client.last_error if client else None,
        }

    def _cmd_client_status(self, payload):
        return {"ok": True, "client": self._client_status()}

    def _cmd_client_connect(self, payload):
        host = str(payload.get("host") or DEFAULT_CLIENT_HOST)
        port = int(payload.get("port") or DEFAULT_PORT)
        name = str(payload.get("name") or "訪客")
        with self._lock:
            if self.client and self.client.connected:
                self.client.close()
            client = RoomClient(host, port, name, on_message=self._on_client_message)
            welcome = client.connect()
            self.client = client
            # welcome 是連線時同步讀到的，手動補進訊息流，前端才有「已連線」的提示。
            self._on_client_message(welcome)
        return {
            "ok": True,
            "welcome": welcome,
            "client": self._client_status(),
            "message": f"已連線到 {host}:{port}",
        }

    def _cmd_client_disconnect(self, payload):
        with self._lock:
            if self.client:
                self.client.close()
        return {"ok": True, "client": self._client_status(), "message": "已離線"}

    def _cmd_client_send(self, payload):
        text = str(payload.get("text") or "").strip()
        if not text:
            return {"ok": False, "error": "訊息不能是空白"}
        if not self._require_client():
            return {"ok": False, "error": "尚未連線"}
        return {"ok": bool(self.client.chat(text))}

    def _cmd_client_ask(self, payload):
        question = str(payload.get("question") or "").strip()
        if not question:
            return {"ok": False, "error": "問題不能是空白"}
        if not self._require_client():
            return {"ok": False, "error": "尚未連線"}
        return {"ok": bool(self.client.ask(question))}

    def _cmd_client_command(self, payload):
        if not self._require_client():
            return {"ok": False, "error": "尚未連線"}
        return {"ok": bool(self.client.command(str(payload.get("name") or "help")))}

    def _cmd_client_rename(self, payload):
        name = str(payload.get("name") or "").strip()
        if not name:
            return {"ok": False, "error": "名稱不能是空白"}
        if not self._require_client():
            return {"ok": False, "error": "尚未連線"}
        return {"ok": bool(self.client.rename(name)), "client": self._client_status()}

    def _cmd_client_messages(self, payload):
        since = int(payload.get("since") or 0)
        with self._lock:
            messages = [item for item in self.messages if item["seq"] > since]
        return {
            "ok": True,
            "messages": messages,
            "last_seq": self._seq,
            "client": self._client_status(),
        }

    def _cmd_client_clear(self, payload):
        with self._lock:
            self.messages.clear()
        return {"ok": True}

    def _require_client(self) -> bool:
        return bool(self.client and self.client.connected)

    def _on_client_message(self, message: dict):
        """由讀取執行緒呼叫；只做記錄，不碰 UI。"""
        with self._lock:
            self._seq += 1
            record = {"seq": self._seq, **message}
            self.messages.append(record)
        return record

    # ------------------------------------------------------------ 報價

    def _cmd_quote_catalog(self, payload):
        return {"ok": True, "catalog": catalog_snapshot()}

    def _cmd_quote_preview(self, payload):
        spec = payload.get("spec")
        if not isinstance(spec, dict):
            return {"ok": False, "error": "spec 必須是 JSON 物件"}
        quote = build_quote(spec)
        return {"ok": True, "quote": quote}

    def _cmd_quote_submit(self, payload):
        spec = payload.get("spec")
        if not isinstance(spec, dict):
            return {"ok": False, "error": "spec 必須是 JSON 物件"}
        build_quote(spec)  # 先驗證，錯誤會直接轉成 problems 回傳
        if not self._require_client():
            return {"ok": False, "error": "請先在「討論室」分頁連線，伺服器才能記錄報價"}
        if not self.client.submit_quote(spec):
            return {"ok": False, "error": self.client.last_error or "送出失敗"}
        return {"ok": True, "message": "已送出，報價單會廣播給所有連線"}

    def _cmd_quote_history(self, payload):
        limit = int(payload.get("limit") or 10)
        quotes = []
        for row in self.db.recent_quotes(limit):
            detail = self.db.get_quote(row["id"])
            if detail:
                quotes.append(detail)
        return {"ok": True, "quotes": quotes}

    # ------------------------------------------------------------ 生命週期

    def shutdown(self):
        if self.client:
            self.client.close()
        if self._owns_server:
            self.server.stop()
