"""示範腳本：兩個客戶端在同一間討論室討論，並各自產生一張報價單。

執行：python -m tools.demo
會重建 data/qa.db（給桌面介面與報告用），並把過程寫進 server.log。
"""

import logging
import time
from pathlib import Path

from quotesys.config import DEFAULT_LOG_PATH
from quotesys.domain import format_money
from quotesys.transport.client import RoomClient
from quotesys.transport.server import QuoteServer

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "qa.db"
SEED = ROOT / "data" / "questions.json"

SPEC_A = {
    "base": "std",
    "types": ["corporate"],
    "style": "tech",
    "content": "light",
    "options": ["seo", "form"],
    "extra_areas": 1,
    "languages": 1,
    "host_years": 2,
    "domain_years": 2,
}

SPEC_B = {
    "base": "adv",
    "types": ["ecommerce"],
    "style": "luxury",
    "content": "self",
    "options": ["payment", "product_mgmt", "member", "seo"],
    "host_years": 2,
    "domain_years": 2,
}


def show(message: dict):
    kind = message.get("type")
    if kind == "chat":
        print(f"[{message['from']}] {message['text']}")
    elif kind == "system":
        print(f"【系統】{message['text']}")
    elif kind == "answer":
        if message["status"] == "success":
            print(f"【回答】{message['answer']}")
        else:
            print(f"【查詢】{message['message']} 建議：{'、'.join(message['suggestions'])}")
    elif kind == "quote":
        quote = message["quote"]
        print(
            f"【報價】#{message['quote_id']} {message['from']}：{quote['base']['name']}，"
            f"首期 {format_money(quote['first_period_total'])}"
            f"（一次性 {format_money(quote['one_time_total'])}）"
        )
    elif kind == "error":
        print(f"【錯誤】{message['message']}")


def take(inbox, kind, sender=None, timeout=5.0):
    """等某一種類型的訊息（廣播會插進別人的加入／離開通知）。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        for index, message in enumerate(inbox):
            if message.get("type") == kind and (sender is None or message.get("from") == sender):
                return inbox.pop(index)
        time.sleep(0.02)
    raise TimeoutError(f"等不到 {kind}，目前：{inbox}")


def main():
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(DB_PATH) + suffix)
        if path.exists():
            path.unlink()

    logger = logging.getLogger("quotesys.server")
    logger.setLevel(logging.INFO)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    handler = logging.FileHandler(DEFAULT_LOG_PATH, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)

    server = QuoteServer(("127.0.0.1", 0), DB_PATH, SEED)
    port = server.start()
    print(f"伺服器啟動於 127.0.0.1:{port}，資料庫 {DB_PATH.name}\n")

    inbox_a, inbox_b = [], []
    ming = RoomClient("127.0.0.1", port, "小明", on_message=inbox_a.append)
    mei = RoomClient("127.0.0.1", port, "小美", on_message=inbox_b.append)
    ming.connect()
    mei.connect()
    print("小明、小美 已加入討論室\n")

    print("--- 討論（伺服器廣播給所有客戶端）---")
    inbox_a.clear()
    inbox_b.clear()
    ming.chat("大家好，我想做一個企業形象官網，大約 5 頁。")
    show(take(inbox_a, "chat", sender="小明"))
    mei.chat("我要做電商，需要金流和會員系統。")
    show(take(inbox_b, "chat", sender="小美"))
    print()

    print("--- 查詢（精確命中與模糊建議）---")
    inbox_a.clear()
    inbox_b.clear()
    ming.ask("做一個企業官網要多少錢？")
    show(take(inbox_a, "answer"))
    mei.ask("電商網站要多少錢？")
    show(take(inbox_b, "answer"))
    mei.ask("做一個電商網站要多少錢？")
    show(take(inbox_b, "answer"))
    print()

    print("--- 報價（廣播給討論室所有人）---")
    inbox_a.clear()
    inbox_b.clear()
    ming.submit_quote(SPEC_A)
    show(take(inbox_a, "quote", sender="小明"))
    mei.submit_quote(SPEC_B)
    show(take(inbox_b, "quote", sender="小美"))
    print()

    inbox_a.clear()
    ming.chat("看起來不錯，我再和老闆討論預算。")
    show(take(inbox_a, "chat", sender="小明"))

    ming.close()
    mei.close()
    server.stop()
    logger.info("示範結束，資料已寫入 %s", DB_PATH.name)
    logger.removeHandler(handler)
    handler.close()
    print("\n已寫入 data/qa.db 與 server.log")


if __name__ == "__main__":
    main()
