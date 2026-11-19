"""NDJSON 收送：一行一個 JSON、UTF-8、單筆上限 64 KiB。

TCP 是位元組流、沒有訊息邊界，因此以換行當分隔。`MessageReader` 會處理
「一個封包含多筆」與「一筆被切成多個封包」兩種情況。
"""

import json

MAX_MESSAGE_BYTES = 64 * 1024


class ProtocolError(Exception):
    """協定層錯誤，帶穩定的 `code` 讓前端辨識。"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def encode_message(payload: dict) -> bytes:
    if not isinstance(payload, dict):
        raise ProtocolError("encode_error", "訊息必須是 JSON 物件")
    try:
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise ProtocolError("encode_error", f"訊息無法序列化：{exc}") from exc
    raw = text.encode("utf-8") + b"\n"
    if len(raw) > MAX_MESSAGE_BYTES:
        raise ProtocolError("too_large", "訊息超過 64 KiB 上限")
    return raw


def decode_message(raw: bytes) -> dict:
    if len(raw) > MAX_MESSAGE_BYTES:
        raise ProtocolError("too_large", "訊息超過 64 KiB 上限")
    try:
        text = raw.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise ProtocolError("bad_encoding", "訊息必須是 UTF-8") from exc
    if not text:
        raise ProtocolError("empty", "訊息為空")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProtocolError("bad_json", f"JSON 格式錯誤：{exc.msg}（第 {exc.pos} 字元）") from exc
    if not isinstance(payload, dict):
        raise ProtocolError("bad_json", "JSON 頂層必須是物件")
    return payload


class MessageReader:
    """把 socket 的位元組流切成訊息；不依賴 socket.timeout 行為。"""

    def __init__(self, sock, max_bytes: int = MAX_MESSAGE_BYTES):
        self.sock = sock
        self.max_bytes = max_bytes
        self.buffer = b""

    def read(self) -> dict:
        while True:
            index = self.buffer.find(b"\n")
            if index >= 0:
                line = self.buffer[:index]
                self.buffer = self.buffer[index + 1 :]
                if len(line) > self.max_bytes:
                    raise ProtocolError("too_large", "訊息超過 64 KiB 上限")
                return decode_message(line)
            if len(self.buffer) > self.max_bytes:
                raise ProtocolError("too_large", "訊息超過 64 KiB 上限")
            chunk = self.sock.recv(4096)
            if not chunk:
                if self.buffer.strip():
                    raise ProtocolError("incomplete", "連線在訊息結束前關閉")
                raise EOFError("socket closed")
            self.buffer += chunk
