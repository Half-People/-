"""HTTP 預覽伺服器（只用標準庫）。

用途有兩個：

1. 開發時用一般瀏覽器開頁面，不必等 webui2 開視窗。
2. 產出文件截圖（headless 瀏覽器需要一個真正的 HTTP 端點）。

頁面與 `/api` 分派都與 webui2 完全相同，因此預覽看到的行為就是桌面版的行為。
"""

import argparse
import json
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..config import DEFAULT_PORT, DEFAULT_PREVIEW_PORT, UI_DIR
from ..domain import build_quote
from ..transport.client import RoomClient
from .bridge import Bridge


class PreviewHandler(BaseHTTPRequestHandler):
    bridge: Bridge = None  # 由 serve() 指派

    server_version = "QuoteRoomPreview/1.0"

    def log_message(self, fmt, *args):  # 靜音：預覽不需要每個請求一行
        pass

    def _send(self, status: int, body: bytes, content_type: str):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, payload: dict, status: int = 200):
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        route = self.path.split("?")[0]
        if route in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/pages/server.html")
            self.end_headers()
            return
        if route == "/webui.js":
            # 預覽模式沒有 webui2 的橋接腳本；回空的讓 bridge.js 走 fetch("/api")。
            self._send(200, b"", "application/javascript; charset=utf-8")
            return
        if route.startswith("/pages/") or route.startswith("/static/"):
            target = (UI_DIR / route.lstrip("/")).resolve()
            if not str(target).startswith(str(UI_DIR.resolve())) or not target.is_file():
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if content_type.startswith("text/") or content_type in ("application/javascript", "image/svg+xml"):
                content_type += "; charset=utf-8"
            self._send(200, target.read_bytes(), content_type)
            return
        self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path.split("?")[0] != "/api":
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            request = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "JSON 格式錯誤"}, 400)
            return
        result = self.bridge.dispatch(request.get("cmd", ""), request.get("payload") or {})
        self._send_json(result)


def serve(port: int = DEFAULT_PREVIEW_PORT, bridge: Bridge | None = None):
    bridge = bridge or Bridge()
    handler = type("BoundPreviewHandler", (PreviewHandler,), {"bridge": bridge})
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    return httpd, bridge


# ---------------------------------------------------------------------------- 示範資料


def seed_demo(bridge: Bridge):
    """把系統弄成「已經有人在聊」的樣子，截圖與手動測試都用這套。"""
    bridge.dispatch("server.start", {"port": DEFAULT_PORT})
    port = bridge.server.address[1]
    bridge.dispatch("client.connect", {"host": "127.0.0.1", "port": port, "name": "劉筱駿"})

    guests = []
    for name in ("陳品妤", "王柏翔"):
        guest = RoomClient("127.0.0.1", port, name)
        guest.connect()
        guests.append(guest)

    bridge.db.add_question(
        "網站可以分幾期付款？",
        "一次性費用簽約先付 50%，上線驗收後付 50%；主機與維護按年／月開立。",
        "付款",
    )

    dialogue = [
        (guests[0], "我們公司想重做官網，大概 6 頁，需要放產品型錄。"),
        (guests[1], "型錄要不要可以自己在後台改？如果會改就建議加簡易後台。"),
        (guests[0], "要，另外希望有中英文切換。"),
        (None, "這樣建議走進階版，含 2 年主機與網域，後台內容管理也比較夠用。"),
    ]
    for guest, text in dialogue:
        (guest or bridge.client).chat(text)
        time.sleep(0.15)

    specs = [
        {
            "base": "std",
            "types": ["corporate"],
            "style": "tech",
            "content": "light",
            "options": ["seo", "cms_simple"],
            "extra_areas": 2,
            "languages": 2,
            "host_years": 1,
            "domain_years": 1,
        },
        {
            "base": "adv",
            "types": ["corporate", "landing"],
            "style": "luxury",
            "content": "heavy",
            "options": ["payment", "member", "seo"],
            "extra_areas": 3,
            "languages": 2,
            "host_years": 2,
            "domain_years": 2,
        },
    ]
    for spec in specs:
        quote = build_quote(spec)
        bridge.db.save_quote("陳品妤", spec, quote)
    bridge.client.submit_quote(specs[1])
    time.sleep(0.2)

    bridge.dispatch("client.ask", {"question": "做一個企業官網要多少錢？"})
    time.sleep(0.25)
    bridge.dispatch("client.ask", {"question": "電商網站要多少錢？"})
    time.sleep(0.25)
    bridge.dispatch("client.command", {"name": "stats"})
    time.sleep(0.2)

    for guest in guests:
        guest.close()
    return bridge


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="quoteroom-preview", description="網頁報價協作系統（瀏覽器預覽）")
    parser.add_argument("--port", type=int, default=DEFAULT_PREVIEW_PORT)
    parser.add_argument("--demo", action="store_true", help="先灌入示範資料（會啟動內建的 TCP 伺服器）")
    args = parser.parse_args(argv)

    bridge = Bridge()
    if args.demo:
        seed_demo(bridge)

    httpd, _ = serve(args.port, bridge)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    print(f"預覽已啟動：http://127.0.0.1:{args.port}/pages/server.html")
    print("按 Ctrl+C 結束。")
    try:
        while thread.is_alive():
            thread.join(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        httpd.shutdown()
        bridge.shutdown()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
