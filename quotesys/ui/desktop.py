"""webui2 桌面入口：開兩個獨立視窗（伺服器主控台 + 客戶端）。

三個頁面分別是 `server.html`（主控台）、`chat.html`（討論室）、`quote.html`
（報價試算）。客戶端視窗在討論室與報價試算之間切換；因為連線狀態留在 Python，
換頁不會斷線，也不需要重新載入資料。
"""

import argparse
import json
import sys

from ..config import DEFAULT_HOST, DEFAULT_PORT, UI_DIR
from .bridge import Bridge


def _make_window(webui, title: str, page: str, size: tuple[int, int], position: tuple[int, int], bridge: Bridge):
    window = webui.Window()
    window.set_size(*size)
    window.set_minimum_size(880, 600)
    window.set_position(*position)
    window.set_root_folder(str(UI_DIR))

    def on_api(event):
        try:
            request = json.loads(event.get_string() or "{}")
            result = bridge.dispatch(request.get("cmd", ""), request.get("payload") or {})
        except Exception as exc:  # pragma: no cover - 回給前端而不是崩潰
            result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        event.return_string(json.dumps(result, ensure_ascii=False))

    window.bind("api", on_api)
    window.show(f"pages/{page}")
    return window


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="quoteroom-desktop", description="網頁報價協作系統（桌面介面）")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="伺服器預設埠")
    parser.add_argument("--host", default=DEFAULT_HOST)
    args = parser.parse_args(argv)

    try:
        from webui import webui
    except ImportError:
        print("找不到 webui2。請先執行：pip install webui2", file=sys.stderr)
        return 1

    bridge = Bridge()
    bridge.server.address = (args.host, args.port)

    _make_window(webui, "伺服器主控台", "server.html", (1200, 840), (40, 40), bridge)
    _make_window(webui, "討論室", "chat.html", (1120, 800), (120, 120), bridge)

    try:
        webui.wait()
    finally:
        bridge.shutdown()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
