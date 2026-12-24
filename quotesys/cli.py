"""命令列入口：`server_main()` 與 `client_main()`。

WebUI 只是另一層外殼，核心行為（連線、聊天、報價）都在 `transport`，
所以 CLI 與桌面介面的結果一定一致。
"""

import argparse
import json
import sys

from .config import (
    DEFAULT_CLIENT_HOST,
    DEFAULT_DB_PATH,
    DEFAULT_HOST,
    DEFAULT_LOG_PATH,
    DEFAULT_PORT,
    DEFAULT_SEED_PATH,
    SERVER_NAME,
)
from .domain import ADDONS, CONTENT_LEVELS, PLANS, SITE_TYPES, STYLES, format_money
from .transport.client import RoomClient
from .transport.server import QuoteServer, configure_logging


# --------------------------------------------------------------------------- 伺服器


def server_main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="quoteroom-server", description=SERVER_NAME)
    parser.add_argument("host", nargs="?", default=DEFAULT_HOST)
    parser.add_argument("-p", "--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    parser.add_argument("--seed", default=str(DEFAULT_SEED_PATH))
    parser.add_argument("--log", default=str(DEFAULT_LOG_PATH))
    args = parser.parse_args(argv)

    configure_logging(args.log)
    print(f"=== {SERVER_NAME} ===")
    server = QuoteServer((args.host, args.port), args.db, args.seed)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n關閉中…")
    finally:
        server.stop()
    return 0


# --------------------------------------------------------------------------- 客戶端


class ConsoleClient:
    """把 `RoomClient` 的訊息印到終端機，並提供 `/quote` 精靈。"""

    def __init__(self, host: str, port: int, name: str):
        self.client = RoomClient(host, port, name, on_message=self._handle)

    # ---- 輸出 ----

    def _print(self, text: str):
        print(text, flush=True)

    def _handle(self, message: dict):
        kind = message.get("type")
        if kind == "welcome":
            self._print(f"[系統] 已連線到「{message.get('server')}」")
            self._print(f"[系統] {message.get('message')}")
        elif kind == "joined":
            self._print(f"[系統] 你的名稱是「{message.get('name')}」。")
        elif kind == "chat":
            self._print(f"[{str(message.get('ts', ''))[11:16]}] {message.get('from')}：{message.get('text')}")
        elif kind == "system":
            self._print(f"[系統] {message.get('text')}")
        elif kind == "answer":
            who = message.get("from")
            if who:
                self._print(f"\n[提問] {who}：{message.get('question')}")
            if message.get("status") == "success":
                self._print(f"[回答] {message.get('answer')}")
            else:
                self._print(f"[查詢] {message.get('message')}")
                for suggestion in message.get("suggestions", []):
                    self._print(f"  - {suggestion}")
        elif kind == "quote":
            self._print(self.format_quote(message.get("quote", {}), message.get("from", "")))
        elif kind == "error":
            self._print(f"\n[錯誤] {message.get('message')}")
            for problem in message.get("problems", []):
                self._print(f"  - {problem}")
        elif kind == "disconnected":
            self._print(f"\n[系統] {message.get('message')}")
        elif kind == "pong":
            self._print("[系統] pong")

    @staticmethod
    def format_quote(quote: dict, author: str = "") -> str:
        lines = ["", f"=== 報價單 #{quote.get('quote_id', '-')}（{author}）==="]
        lines.append(f"方案：{quote.get('base', {}).get('name', '-')}")
        lines.append("一次性費用：")
        for item in quote.get("items", []):
            qty = f" ×{item['qty']}" if item["qty"] != 1 else ""
            note = f"（{item['note']}）" if item.get("note") else ""
            lines.append(f"  - {item['name']}{qty}{item['unit']}  {format_money(item['amount'])}{note}")
        lines.append(f"  一次性小計：{format_money(quote.get('one_time_total', 0))}")
        lines.append("經常性費用（首期）：")
        for item in quote.get("recurring_items", []):
            lines.append(f"  - {item['name']} ×{item['qty']}{item['unit']}  {format_money(item['amount'])}")
        lines.append(f"  首期總額：{format_money(quote.get('first_period_total', 0))}")
        for warning in quote.get("warnings", []):
            lines.append(f"  ※ {warning}")
        return "\n".join(lines)

    # ---- 主迴圈 ----

    def run(self) -> int:
        try:
            self.client.connect()
        except ConnectionRefusedError:
            print(f"[錯誤] 連不上 {self.client.host}:{self.client.port}，伺服器有開嗎？")
            return 1
        except OSError as exc:
            print(f"[錯誤] 連線失敗：{exc}")
            return 1

        print("輸入 /help 查看指令；直接打字就是發言。")
        try:
            while self.client.connected:
                try:
                    line = input("你> ").strip()
                except (EOFError, KeyboardInterrupt):
                    print("")
                    break
                if not line:
                    continue
                if line.startswith("/") and not self._command(line):
                    break
                elif not line.startswith("/"):
                    self.client.chat(line)
        finally:
            self.client.close()
        return 0

    def _command(self, line: str) -> bool:
        parts = line.split(maxsplit=1)
        command = parts[0].lower()
        argument = parts[1].strip() if len(parts) > 1 else ""
        if command in ("/quit", "/exit"):
            return False
        if command == "/help":
            self._print(
                "指令：\n"
                "  /name <名稱>  改名\n"
                "  /ask <問題>   查詢報價知識庫\n"
                "  /quote        互動式報價精靈\n"
                "  /who          線上使用者\n"
                "  /stats        系統統計\n"
                "  /quit         離開\n"
                "其他文字直接送出就是發言；也可以用 !help、!stats、!list。"
            )
        elif command == "/name":
            if argument:
                self.client.rename(argument)
            else:
                self._print("用法：/name <名稱>")
        elif command == "/ask":
            if argument:
                self.client.ask(argument)
            else:
                self._print("用法：/ask 企業官網要多少錢？")
        elif command == "/quote":
            self._wizard()
        elif command in ("/who", "/stats", "/list", "/top", "/history"):
            self.client.command(command.lstrip("/"))
        else:
            self._print(f"未知指令：{command}。輸入 /help 查看說明。")
        return True

    # ---- 報價精靈 ----

    def _wizard(self):
        print("\n=== 報價精靈（直接 Enter 用預設值）===")
        plan_choices = [(code, {"name": plan.name, "price": plan.price}) for code, plan in PLANS.items()]
        plan = self._choose("基本方案", plan_choices, default=2)
        plan_info = PLANS[plan]
        spec = {"base": plan, "host_years": plan_info.min_host_years, "domain_years": 0}

        if not plan_info.solo:
            spec["types"] = self._choose_many(
                "網站類型（可多選，逗號分隔）",
                list(SITE_TYPES.items()),
                default=["personal"],
                required=True,
            )
            spec["style"] = self._choose("風格", list(STYLES.items()), default=1)
            spec["content"] = self._choose("內容製作", list(CONTENT_LEVELS.items()), default=1)
            spec["options"] = self._choose_many("加購項目（可多選，Enter 跳過）", list(ADDONS.items()), default=[])
            spec["extra_areas"] = self._ask_int("額外功能區域數量", 0)
            spec["languages"] = self._ask_int("語言總數（1 代表單語）", 1)
            spec["host_years"] = self._ask_int("主機年數", plan_info.min_host_years)
            spec["domain_years"] = self._ask_int("自訂網域年數（0 代表用方案子網域）", 0)
            spec["extra_pre_changes"] = self._ask_int("額外部署前修改次數", 0)
            spec["extra_post_changes"] = self._ask_int("額外部署後修改次數", 0)
            spec["source_code"] = self._ask_yes_no("是否加購源代碼（100,000）", False)
            spec["sensitive"] = self._ask_yes_no("是否含敏感訊息內容", False)

        print("\n需求規格：")
        print(json.dumps(spec, ensure_ascii=False, indent=2))
        if self._ask_yes_no("送出並產生報價", True):
            self.client.submit_quote(spec)
        else:
            self._print("已取消。")

    def _choose(self, title: str, choices, default: int = 1) -> str:
        print(f"\n{title}：")
        for index, (_, item) in enumerate(choices, 1):
            price = "免費" if not item.get("price") else format_money(item["price"])
            print(f"  {index}. {item['name']}（{price}）")
        while True:
            raw = input(f"選擇 1-{len(choices)}（預設 {default}）：").strip()
            if not raw:
                return choices[default - 1][0]
            try:
                index = int(raw)
                if 1 <= index <= len(choices):
                    return choices[index - 1][0]
            except ValueError:
                pass
            print("請輸入有效編號。")

    def _choose_many(self, title: str, choices, default, required: bool = False):
        print(f"\n{title}：")
        for index, (_, item) in enumerate(choices, 1):
            price = "免費" if not item.get("price") else format_money(item["price"])
            print(f"  {index}. {item['name']}（{price}）")
        default_text = ",".join(str(i + 1) for i, (code, _) in enumerate(choices) if code in default)
        while True:
            raw = input(f"輸入編號（逗號分隔，Enter 用 {default_text or '無'}）：").strip()
            if not raw:
                return list(default)
            try:
                indexes = [int(part) for part in raw.replace("，", ",").split(",") if part.strip()]
            except ValueError:
                print("請輸入數字，例如 1,3")
                continue
            if any(index < 1 or index > len(choices) for index in indexes):
                print("有編號超出範圍。")
                continue
            if required and not indexes:
                print("至少要選一項。")
                continue
            return [choices[index - 1][0] for index in indexes]

    @staticmethod
    def _ask_int(prompt: str, default: int) -> int:
        while True:
            raw = input(f"{prompt}（預設 {default}）：").strip()
            if not raw:
                return default
            try:
                value = int(raw)
                if value >= 0:
                    return value
            except ValueError:
                pass
            print("請輸入 0 或正整數。")

    @staticmethod
    def _ask_yes_no(prompt: str, default: bool) -> bool:
        hint = "Y/n" if default else "y/N"
        while True:
            raw = input(f"{prompt}？[{hint}] ").strip().lower()
            if not raw:
                return default
            if raw in ("y", "yes", "是"):
                return True
            if raw in ("n", "no", "否"):
                return False
            print("請輸入 y 或 n。")


def client_main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="quoteroom-client", description=f"{SERVER_NAME} 客戶端")
    parser.add_argument("host", nargs="?", default=DEFAULT_CLIENT_HOST)
    parser.add_argument("-p", "--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--name", default="訪客")
    args = parser.parse_args(argv)
    return ConsoleClient(args.host, args.port, args.name).run()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(client_main())
