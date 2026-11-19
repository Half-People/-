"""客戶端核心：一條 TCP 連線 + 背景讀取執行緒。

CLI 與 webui2 介面都使用這個類別，差別只在 `on_message` 要做什麼（印出來或丟進隊列）。
物件本身是執行緒安全的：送出的訊息會加鎖，接收則固定在同一條執行緒。
"""

import logging
import socket
import threading

from .protocol import MessageReader, ProtocolError, encode_message

logger = logging.getLogger("quotesys.client")


class RoomClient:
    """討論室連線。所有狀態留在 Python，前端只是視圖。"""

    def __init__(self, host: str = "127.0.0.1", port: int = 1060, name: str = "訪客", on_message=None):
        self.host = host
        self.port = port
        self.name = name
        self.on_message = on_message
        self.sock: socket.socket | None = None
        self.reader: MessageReader | None = None
        self.client_id: str | None = None
        self.server_name: str | None = None
        self.running = threading.Event()
        self._send_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self.last_error: str | None = None

    # ------------------------------------------------------------ 連線

    @property
    def connected(self) -> bool:
        return self.running.is_set()

    def connect(self) -> dict:
        """建立連線、送出 join，並等待 welcome（最多 5 秒）。"""
        self.close()
        self.sock = socket.create_connection((self.host, self.port), timeout=5)
        self.sock.settimeout(5)
        reader = MessageReader(self.sock)
        # 先同步讀 welcome，確定連線成功再開背景執行緒。
        welcome = reader.read()
        self.sock.settimeout(None)
        self.reader = reader
        self.client_id = welcome.get("client_id")
        self.server_name = welcome.get("server")
        self.running.set()
        self.last_error = None
        self._thread = threading.Thread(target=self._read_loop, name="client-read", daemon=True)
        self._thread.start()
        self.send({"type": "join", "name": self.name})
        return welcome

    def close(self):
        if self.running.is_set():
            self.send({"type": "leave"})
        self.running.clear()
        if self.sock is not None:
            for action in (lambda: self.sock.shutdown(socket.SHUT_RDWR), self.sock.close):
                try:
                    action()
                except OSError:
                    pass
            self.sock = None
        if self._thread is not None and self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)
        self._thread = None
        self.reader = None

    # ------------------------------------------------------------ 送出

    def send(self, payload: dict) -> bool:
        """送出一個訊息；失敗時記錄錯誤並回傳 False，不丟例外給 UI。"""
        if self.sock is None:
            self.last_error = "尚未連線"
            return False
        try:
            with self._send_lock:
                self.sock.sendall(encode_message(payload))
            return True
        except (OSError, ProtocolError) as exc:
            self.last_error = str(exc)
            logger.warning("送出失敗：%s", exc)
            self.running.clear()
            return False

    def chat(self, text: str) -> bool:
        return self.send({"type": "chat", "text": text})

    def ask(self, question: str) -> bool:
        return self.send({"type": "ask", "question": question})

    def rename(self, name: str) -> bool:
        self.name = name
        return self.send({"type": "join", "name": name})

    def submit_quote(self, spec: dict) -> bool:
        return self.send({"type": "quote", "spec": spec})

    def command(self, name: str) -> bool:
        return self.send({"type": "command", "name": name})

    def ping(self) -> bool:
        return self.send({"type": "ping"})

    # ------------------------------------------------------------ 接收

    def _read_loop(self):
        try:
            while self.running.is_set():
                message = self.reader.read()
                if message.get("type") == "joined":
                    self.name = message.get("name", self.name)
                self._deliver(message)
        except EOFError:
            self.last_error = "伺服器已關閉連線"
        except ProtocolError as exc:
            self.last_error = exc.message
        except OSError as exc:
            self.last_error = str(exc)
        finally:
            self.running.clear()
            if self.on_message:
                try:
                    self.on_message({"type": "disconnected", "message": self.last_error or "已離線"})
                except Exception:  # pragma: no cover - 回呼不該弄壞讀取執行緒
                    logger.exception("on_message 回呼失敗")

    def _deliver(self, message: dict):
        if not self.on_message:
            return
        try:
            self.on_message(message)
        except Exception:  # pragma: no cover
            logger.exception("on_message 回呼失敗")
