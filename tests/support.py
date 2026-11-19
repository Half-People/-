"""測試共用工具：暫存資料庫與可回收的伺服器。"""

import shutil
import tempfile
import time
import unittest
from pathlib import Path

from quotesys.transport.protocol import MessageReader, decode_message, encode_message
from quotesys.transport.server import QuoteServer


class TempDirMixin(unittest.TestCase):
    """每個測試一份暫存目錄，結束時關閉資料庫再刪除（Windows 會鎖檔）。"""

    def setUp(self):
        self._dir = Path(tempfile.mkdtemp(prefix="quotesys-"))
        super().setUp()

    def tearDown(self):
        super().tearDown()
        time.sleep(0.15)
        shutil.rmtree(self._dir, ignore_errors=True)


class ServerTestCase(TempDirMixin):
    """啟動一台綁在隨機埠的伺服器，並提供簡易客戶端。"""

    def setUp(self):
        super().setUp()
        self.clients = []
        self.server = QuoteServer(("127.0.0.1", 0), self._dir / "qa.db")
        self.port = self.server.start()
        self.pending = []

    def tearDown(self):
        for client in self.clients:
            try:
                client.close()
            except OSError:
                pass
        self.server.stop()
        super().tearDown()

    # ---- 測試用客戶端 ----

    def connect(self, name: str = "測試員"):
        import socket

        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        sock.settimeout(5)
        reader = MessageReader(sock)
        welcome = reader.read()
        sock.sendall(encode_message({"type": "join", "name": name}))
        joined = self.read_until(reader, "joined")
        client = {"sock": sock, "reader": reader, "welcome": welcome, "joined": joined}
        self.clients.append(_ClientHandle(sock))
        return client

    @staticmethod
    def read_until(reader, wanted: str, limit: int = 40):
        for _ in range(limit):
            message = reader.read()
            if message.get("type") == wanted:
                return message
        raise AssertionError(f"等不到 {wanted} 訊息")

    @staticmethod
    def drain(reader):
        """把目前 socket 上已到達的訊息讀完。"""
        messages = []
        reader.sock.settimeout(0.2)
        try:
            while True:
                messages.append(reader.read())
        except (TimeoutError, OSError):
            pass
        finally:
            reader.sock.settimeout(5)
        return messages


class _ClientHandle:
    def __init__(self, sock):
        self.sock = sock

    def close(self):
        try:
            self.sock.sendall(encode_message({"type": "leave"}))
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def call(client, payload: dict):
    client["sock"].sendall(encode_message(payload))
