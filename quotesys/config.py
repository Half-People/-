"""全域設定：路徑、網路預設值、UI 尺寸。

所有模組都從這裡取設定，避免同一件事在好幾個檔案各寫一次。
"""

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
UI_DIR = Path(__file__).resolve().parent / "ui"

DEFAULT_DB_PATH = DATA_DIR / "qa.db"
DEFAULT_SEED_PATH = DATA_DIR / "questions.json"
DEFAULT_LOG_PATH = PROJECT_ROOT / "server.log"

DEFAULT_HOST = "0.0.0.0"
DEFAULT_CLIENT_HOST = "127.0.0.1"
DEFAULT_PORT = 1060
DEFAULT_PREVIEW_PORT = 5080

PROTOCOL_NAME = "NDJSON/1.0"
SERVER_NAME = "網頁報價協作系統"
MAX_CHAT_CHARS = 1000
MAX_QUESTION_CHARS = 500

# UI 事件保留筆數（伺服器日誌、聊天、報價各一份環形緩衝）。
EVENT_BUFFER_SIZE = 400


@dataclass
class AppPaths:
    """一組可覆寫的路徑；測試用暫存目錄建立自己的實例。"""

    db: Path = DEFAULT_DB_PATH
    seed: Path = DEFAULT_SEED_PATH
    log: Path = DEFAULT_LOG_PATH

    @classmethod
    def in_directory(cls, directory) -> "AppPaths":
        base = Path(directory)
        return cls(db=base / "qa.db", seed=DEFAULT_SEED_PATH, log=base / "server.log")
