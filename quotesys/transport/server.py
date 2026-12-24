"""TCP 報價伺服器：一個討論室、每個客戶端一條執行緒。

訊息依 `type` 分派：join / chat / ask / quote / command / ping / leave。
金額一律由伺服器計算，客戶端只送需求規格。

為了讓 UI 能顯示即時狀態，伺服器額外維護：
- 日誌環形緩衝（`recent_log`），UI 直接輪詢即可。
- 連線清單（`sessions`）與統計（`status`）。
"""

import logging
import socket
import threading
import uuid
from collections import deque
from datetime import datetime

from ..config import (
    DEFAULT_DB_PATH,
    DEFAULT_SEED_PATH,
    EVENT_BUFFER_SIZE,
    MAX_CHAT_CHARS,
    MAX_QUESTION_CHARS,
    PROTOCOL_NAME,
    SERVER_NAME,
)
from ..domain import QuoteError, build_quote, format_money
from ..domain.catalog import PRICE_FETCHED_AT, PRICE_SOURCE
from ..storage import Database
from .protocol import MessageReader, ProtocolError, encode_message

CLIENT_COMMANDS = ["/help", "/name <名稱>", "/ask <問題>", "/quote", "/who", "/stats", "/quit"]


def _ts() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _listen(address):
    """建立 listener。SO_REUSEADDR 讓重啟時不必等 TIME_WAIT。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(address)
    sock.listen(64)
    return sock


def _clean_name(raw) -> str:
    if not isinstance(raw, str):
        raise ValueError("名稱必須是字串")
    name = "".join(ch for ch in raw.strip() if ch.isprintable())[:24]
    if not name:
        raise ValueError("名稱不能是空白")
    return name


class _LogBuffer(logging.Handler):
    """把日誌記錄留在記憶體，讓 UI 不必重讀檔案。"""

    def __init__(self, size: int = EVENT_BUFFER_SIZE):
        super().__init__()
        self.records = deque(maxlen=size)

    def emit(self, record: logging.LogRecord):
        try:
            self.records.append(
                {
                    "ts": datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="seconds"),
                    "level": record.levelname,
                    "text": record.getMessage(),
                }
            )
        except Exception:  # pragma: no cover - 日誌不該讓伺服器掛掉
            self.handleError(record)

    def recent(self, limit: int = 100):
        items = list(self.records)
        return items[-limit:] if limit else items


class ClientSession:
    """一個連線。`send` 有鎖，避免多條執行緒交錯寫同一個 socket。"""

    def __init__(self, sock, address, server):
        self.sock = sock
        self.address = address
        self.server = server
        self.id = uuid.uuid4().hex[:8]
        self.name = f"訪客-{self.id[:4]}"
        self.send_lock = threading.Lock()
        self.connected_at = _ts()

    def send(self, payload: dict):
        raw = encode_message(payload)
        with self.send_lock:
            self.sock.sendall(raw)

    def close(self):
        for action in (lambda: self.sock.shutdown(socket.SHUT_RDWR), self.sock.close):
            try:
                action()
            except OSError:
                pass


class QuoteServer:
    """多執行緒 TCP 伺服器，可嵌入 UI 或獨立執行。"""

    def __init__(self, address, db_path=None, seed_path=None, database=None):
        self.address = tuple(address)
        self.db = database or Database(db_path or DEFAULT_DB_PATH, seed_path or DEFAULT_SEED_PATH)
        self.listener = None
        self.logger = logging.getLogger("quotesys.server")
        if self.logger.level == logging.NOTSET:
            self.logger.setLevel(logging.INFO)
        for handler in [h for h in self.logger.handlers if isinstance(h, _LogBuffer)]:
            self.logger.removeHandler(handler)
        self.log_buffer = _LogBuffer()
        self.logger.addHandler(self.log_buffer)
        self._sessions: dict[str, ClientSession] = {}
        self._lock = threading.RLock()
        self._running = threading.Event()
        self._thread = None
        self.started_at = None

    # ------------------------------------------------------------ 啟動 / 關閉

    def start(self):
        """在背景執行緒接受連線，回傳實際綁定的 port（0 代表由系統配發）。"""
        self.listener = _listen(self.address)
        self.address = self.listener.getsockname()
        self._running.set()
        self.started_at = _ts()
        self.logger.info("伺服器啟動，監聽 %s:%s", self.address[0], self.address[1])
        self.logger.info("問答資料庫共 %s 筆", self.db.stats()["question_count"])
        self._thread = threading.Thread(target=self._accept_loop, name="accept", daemon=True)
        self._thread.start()
        return self.address[1]

    def serve_forever(self):
        self.listener = _listen(self.address)
        self.address = self.listener.getsockname()
        self._running.set()
        self.started_at = _ts()
        self.logger.info("伺服器啟動，監聽 %s:%s", self.address[0], self.address[1])
        self.logger.info("問答資料庫共 %s 筆", self.db.stats()["question_count"])
        try:
            self._accept_loop()
        finally:
            self.stop()

    def stop(self):
        if not self._running.is_set():
            return
        self._running.clear()
        if self.listener is not None:
            try:
                self.listener.close()
            except OSError:
                pass
            self.listener = None
        with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for session in sessions:
            session.close()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._thread = None
        self.logger.info("伺服器已停止")

    @property
    def running(self) -> bool:
        return self._running.is_set()

    # ------------------------------------------------------------ 狀態查詢（給 UI）

    def status(self) -> dict:
        with self._lock:
            sessions = [self._session_info(session) for session in self._sessions.values()]
        return {
            "running": self.running,
            "host": self.address[0],
            "port": self.address[1],
            "server_name": SERVER_NAME,
            "protocol": PROTOCOL_NAME,
            "price_source": PRICE_SOURCE,
            "price_fetched_at": PRICE_FETCHED_AT,
            "started_at": self.started_at,
            "online": len(sessions),
            "sessions": sessions,
            "stats": self.db.stats(),
        }

    @staticmethod
    def _session_info(session: ClientSession) -> dict:
        host, port = session.address[0], session.address[1]
        return {"id": session.id, "name": session.name, "address": f"{host}:{port}", "connected_at": session.connected_at}

    def recent_log(self, limit: int = 100):
        return self.log_buffer.recent(limit)

    # ------------------------------------------------------------ 連線處理

    def _accept_loop(self):
        while self._running.is_set():
            try:
                sock, address = self.listener.accept()
            except OSError:
                break
            session = ClientSession(sock, address, self)
            with self._lock:
                self._sessions[session.id] = session
            self.logger.info("接受連線 %s:%s（%s）", address[0], address[1], session.id)
            threading.Thread(target=self._handle_client, args=(session,), daemon=True).start()

    def _handle_client(self, session: ClientSession):
        try:
            session.send(
                {
                    "type": "welcome",
                    "client_id": session.id,
                    "name": session.name,
                    "server": SERVER_NAME,
                    "protocol": PROTOCOL_NAME,
                    "commands": CLIENT_COMMANDS,
                    "message": "已連線。直接輸入文字即可加入討論；輸入 /quote 產生報價。",
                }
            )
            reader = MessageReader(session.sock)
            while self._running.is_set():
                try:
                    message = reader.read()
                except ProtocolError as exc:
                    self.logger.warning("客戶端 %s 協定錯誤：%s", session.id, exc.message)
                    self._safe_send(session, {"type": "error", "code": exc.code, "message": exc.message})
                    break
                if not self._dispatch(session, message):
                    break
        except (EOFError, ConnectionError, OSError):
            pass
        except Exception:  # pragma: no cover - 保護伺服器主迴圈
            self.logger.exception("客戶端 %s 發生未預期錯誤", session.id)
        finally:
            self._remove(session)

    def _dispatch(self, session: ClientSession, message: dict) -> bool:
        mtype = message.get("type")
        if mtype == "join":
            return self._on_join(session, message)
        if mtype == "chat":
            return self._on_chat(session, message)
        if mtype == "ask":
            return self._on_ask(session, message)
        if mtype == "quote":
            return self._on_quote(session, message)
        if mtype == "command":
            return self._on_command(session, message.get("name", ""))
        if mtype == "ping":
            self._safe_send(session, {"type": "pong", "ts": _ts()})
            return True
        if mtype == "leave":
            return False
        self._safe_send(session, {"type": "error", "code": "unknown_type", "message": f"未知的訊息類型：{mtype}"})
        return True

    def _on_join(self, session, message) -> bool:
        try:
            name = _clean_name(message.get("name"))
        except ValueError as exc:
            self._safe_send(session, {"type": "error", "code": "invalid_name", "message": str(exc)})
            return True
        with self._lock:
            used = {other.name for other in self._sessions.values() if other is not session}
        base, suffix = name, 2
        while name in used:
            name = f"{base}#{suffix}"
            suffix += 1
        old_name, session.name = session.name, name
        self._safe_send(session, {"type": "joined", "name": name, "previous_name": old_name})
        self._broadcast({"type": "system", "text": f"{name} 加入討論室", "ts": _ts()}, exclude=session)
        self.logger.info("%s 改名為 %s", session.id, name)
        return True

    def _on_chat(self, session, message) -> bool:
        text = message.get("text")
        if not isinstance(text, str) or not text.strip():
            self._safe_send(session, {"type": "error", "code": "invalid_chat", "message": "訊息不能是空白"})
            return True
        text = text.strip()
        if len(text) > MAX_CHAT_CHARS:
            self._safe_send(
                session, {"type": "error", "code": "invalid_chat", "message": f"訊息最多 {MAX_CHAT_CHARS} 字"}
            )
            return True
        if text.startswith("!"):
            return self._on_command(session, text)

        self.db.log_chat(session.name, text)
        self._broadcast({"type": "chat", "from": session.name, "text": text, "ts": _ts()})
        self.logger.info("CHAT %s：%s", session.name, text)
        return True

    def _on_ask(self, session, message) -> bool:
        question = message.get("question")
        if not isinstance(question, str) or not question.strip():
            self._safe_send(session, {"type": "error", "code": "invalid_question", "message": "問題不能是空白"})
            return True
        question = question.strip()
        if len(question) > MAX_QUESTION_CHARS:
            self._safe_send(
                session, {"type": "error", "code": "invalid_question", "message": f"問題最多 {MAX_QUESTION_CHARS} 字"}
            )
            return True

        answer = self.db.get_answer(question)
        if answer is None:
            self._broadcast(
                {
                    "type": "answer",
                    "from": session.name,
                    "question": question,
                    "answer": None,
                    "status": "not_found",
                    "suggestions": self.db.find_similar(question),
                    "message": "找不到完全相符的答案，試試下面的問題或使用 /quote。",
                    "ts": _ts(),
                }
            )
            self.logger.info("ASK(miss) %s：%s", session.name, question)
            return True

        self._broadcast(
            {
                "type": "answer",
                "from": session.name,
                "question": question,
                "answer": answer,
                "status": "success",
                "ts": _ts(),
            }
        )
        self.logger.info("ASK %s：%s", session.name, question)
        return True

    def _on_quote(self, session, message) -> bool:
        spec = message.get("spec")
        if not isinstance(spec, dict):
            self._safe_send(session, {"type": "error", "code": "invalid_spec", "message": "spec 必須是 JSON 物件"})
            return True
        try:
            quote = build_quote(spec)
        except QuoteError as exc:
            self._safe_send(
                session,
                {
                    "type": "error",
                    "code": "quote_invalid",
                    "message": "報價條件有誤，請修正後再送出。",
                    "problems": exc.problems,
                },
            )
            self.logger.info("QUOTE(invalid) %s：%s", session.name, exc.problems)
            return True

        quote_id = self.db.save_quote(session.name, quote["spec"], quote)
        self._broadcast({"type": "quote", "from": session.name, "quote_id": quote_id, "quote": quote})
        self.logger.info(
            "QUOTE #%s %s：%s（一次性 %s、首期 %s）",
            quote_id,
            session.name,
            quote["base"]["name"],
            format_money(quote["one_time_total"]),
            format_money(quote["first_period_total"]),
        )
        return True

    def _on_command(self, session, raw_name) -> bool:
        name = str(raw_name or "").strip().lstrip("!").rstrip("?？").lower()
        if name in ("help", "h", ""):
            text = (
                "可用指令：\n"
                "!help    顯示本說明\n"
                "!list    列出問答資料（前 20 筆）\n"
                "!stats   系統統計\n"
                "!top     最常被問的問題\n"
                "!who     線上使用者\n"
                "!history 最近的報價單\n"
                "客戶端另有 /quote 報價精靈、/ask 提問、/name 改名、/quit 離開。"
            )
        elif name == "list":
            rows = self.db.list_questions()
            text = "問答資料（前 20 筆）：\n" + "\n".join(
                f"{index}. {row['question']}" for index, row in enumerate(rows[:20], 1)
            )
            text += f"\n共 {len(rows)} 筆。"
        elif name == "stats":
            stats = self.db.stats()
            with self._lock:
                online = len(self._sessions)
            text = (
                f"線上使用者：{online}\n"
                f"問答筆數：{stats['question_count']}\n"
                f"累計查詢：{stats['total_queries']}\n"
                f"報價單數：{stats['quote_count']}\n"
                f"討論訊息：{stats['chat_count']}"
            )
        elif name == "top":
            top = self.db.top_questions(5)
            text = (
                "熱門問題：\n"
                + "\n".join(f"{index}. {row['question']}（{row['count']} 次）" for index, row in enumerate(top, 1))
                if top
                else "目前還沒有查詢紀錄。"
            )
        elif name == "who":
            with self._lock:
                names = sorted(other.name for other in self._sessions.values())
            text = "線上使用者：\n" + "\n".join(f"- {name}" for name in names)
        elif name == "history":
            rows = self.db.recent_quotes(5)
            text = (
                "最近報價：\n"
                + "\n".join(
                    f"#{row['id']} {row['created_at'][:16]} {row['client']} {format_money(row['total'])}"
                    for row in rows
                )
                if rows
                else "目前還沒有報價紀錄。"
            )
        else:
            text = f"未知指令：!{name}。輸入 !help 查看可用指令。"

        self._safe_send(session, {"type": "system", "command": name, "text": text, "ts": _ts()})
        return True

    # ------------------------------------------------------------ 廣播 / 清理

    def _safe_send(self, session, payload):
        try:
            session.send(payload)
        except (OSError, ProtocolError):
            self._drop(session)

    def _broadcast(self, payload, exclude=None):
        with self._lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            if session is exclude:
                continue
            try:
                session.send(payload)
            except (OSError, ProtocolError):
                self._drop(session)

    def _drop(self, session):
        with self._lock:
            self._sessions.pop(session.id, None)
        session.close()

    def _remove(self, session):
        with self._lock:
            existed = self._sessions.pop(session.id, None)
        if existed is not None and self._running.is_set():
            self._broadcast({"type": "system", "text": f"{session.name} 離開討論室", "ts": _ts()})
            self.logger.info("%s（%s）離線", session.name, session.id)
        session.close()


def configure_logging(log_path: str):
    """同時輸出到檔案與主控台；UI 另外用 `_LogBuffer` 抓記憶體副本。"""
    logger = logging.getLogger("quotesys.server")
    logger.setLevel(logging.INFO)
    for handler in list(logger.handlers):
        if isinstance(handler, logging.FileHandler):
            logger.removeHandler(handler)
            handler.close()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for handler in (logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler()):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger
