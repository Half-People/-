"""傳輸層：NDJSON 協定、TCP 伺服器與客戶端核心。

伺服器與客戶端都只依賴 `domain` / `storage`，UI 與 CLI 都重用這一層，
確保兩種介面的行為一致。
"""

from .client import RoomClient
from .protocol import MessageReader, ProtocolError, decode_message, encode_message
from .server import QuoteServer, configure_logging

__all__ = [
    "MessageReader",
    "ProtocolError",
    "QuoteServer",
    "RoomClient",
    "configure_logging",
    "decode_message",
    "encode_message",
]
