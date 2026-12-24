"""webui2 桌面入口：伺服器主控台 + 兩個獨立客戶端（共三個視窗）。

三個頁面分別是 `server.html`（主控台）、`chat.html`（討論室）、`quote.html`
（報價試算）。主控台用一個 Bridge 擁有伺服器與資料庫；兩個客戶端各自有一個附加在
同一個伺服器上的 Bridge，因此各自有自己的連線、身分與訊息流，可以在同一台電腦上
互相對話。啟動時會自動啟動伺服器並讓兩個客戶端連線（失敗才退回手動操作）。
客戶端視窗在討論室與報價試算之間切換，連線狀態留在 Python，換頁不會斷線。
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from ..config import DEFAULT_CLIENT_HOST, DEFAULT_HOST, DEFAULT_PORT, UI_DIR
from .bridge import Bridge


def _copy_ui_files(target: Path) -> None:
    """把 pages/ 與 static/ 同步到 target；檔案沒變就不覆寫。"""
    for folder in ("pages", "static"):
        source_dir = UI_DIR / folder
        for source in source_dir.rglob("*"):
            if not source.is_file():
                continue
            dest = target / folder / source.relative_to(source_dir)
            if (
                dest.exists()
                and dest.stat().st_size == source.stat().st_size
                and dest.stat().st_mtime >= source.stat().st_mtime
            ):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)


def _prepare_ui_root() -> Path:
    """回傳 webui2 可用的純 ASCII root folder。

    webui2 的 set_root_folder 在 Windows 上不支援非 ASCII 路徑（例如中文資料夾），
    因此把頁面與靜態檔複製到一個純 ASCII 的使用者路徑再交給它。
    """
    bases = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        bases.append(Path(local) / "QuoteSystem" / "ui")
    public = os.environ.get("PUBLIC") or r"C:\Users\Public"
    bases.append(Path(public) / "Documents" / "QuoteSystem" / "ui")
    if os.name == "nt":
        bases.append(Path(os.environ.get("ProgramData") or r"C:\ProgramData") / "QuoteSystem" / "ui")
    bases.append(Path(tempfile.gettempdir()) / "QuoteSystem" / "ui")

    errors = []
    for target in bases:
        if not str(target).isascii():
            continue
        try:
            target.mkdir(parents=True, exist_ok=True)
            _copy_ui_files(target)
            probe = target / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return target
        except OSError as exc:
            errors.append(f"{target}: {exc}")
    raise RuntimeError("找不到可寫入的 ASCII 路徑來放置 UI 檔案：" + "；".join(errors))


def _make_window(
    webui,
    title: str,
    page: str,
    size: tuple[int, int],
    position: tuple[int, int],
    ui_root: Path,
    bridge: Bridge,
):
    window = webui.Window()
    window.set_size(*size)
    window.set_minimum_size(880, 600)
    window.set_position(*position)
    if not window.set_root_folder(str(ui_root)):
        raise RuntimeError(f"webui2 無法設定 root folder：{ui_root}")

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

    try:
        ui_root = _prepare_ui_root()
    except (OSError, RuntimeError) as exc:
        print(f"無法準備 webui2 的頁面目錄：{exc}", file=sys.stderr)
        return 1

    bridge = Bridge()
    bridge.server.address = (args.host, args.port)

    client_names = ["客戶 A", "客戶 B"]
    clients = [
        Bridge(
            paths=bridge.paths,
            database=bridge.db,
            server=bridge.server,
            default_name=name,
        )
        for name in client_names
    ]
    _autostart(bridge, clients, args.host, args.port)

    # 一定要保留 Window 物件：Window 內含 ctypes callback，被 GC 回收會讓後端斷線。
    windows = [
        _make_window(webui, "伺服器主控台", "server.html", (1180, 820), (30, 30), ui_root, bridge),
        _make_window(webui, "討論室", "chat.html", (1080, 760), (90, 90), ui_root, clients[0]),
        _make_window(webui, "討論室", "chat.html", (1080, 760), (150, 150), ui_root, clients[1]),
    ]

    try:
        webui.wait()
    finally:
        for client in clients:
            client.shutdown()
        bridge.shutdown()
        windows.clear()
    return 0


def _autostart(bridge: Bridge, clients: list[Bridge], host: str, port: int) -> None:
    """啟動伺服器並讓兩個客戶端連線；任何一步失敗都保留手動操作。"""
    started = bridge.dispatch("server.start", {"host": host, "port": port})
    actual_port = started.get("port") if started.get("ok") else port
    target_host = DEFAULT_CLIENT_HOST if host in ("0.0.0.0", "::", "") else host
    for client in clients:
        client.dispatch(
            "client.connect",
            {"host": target_host, "port": actual_port, "name": client.default_name},
        )


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
