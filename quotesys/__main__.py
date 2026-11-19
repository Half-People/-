"""`python -m quotesys <子命令>` 的入口。

- desktop：開 webui2 兩個視窗（預設）
- preview：開瀏覽器用的 HTTP 預覽
- server ：純命令列 TCP 伺服器
- client ：純命令列客戶端
"""

import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv and not argv[0].startswith("-") else "desktop"
    rest = argv[1:] if argv and not argv[0].startswith("-") else argv

    if command == "desktop":
        from .ui.desktop import main as run

        return run(rest)
    if command == "preview":
        from .ui.preview import main as run

        return run(rest)
    if command == "server":
        from .cli import server_main as run

        return run(rest)
    if command == "client":
        from .cli import client_main as run

        return run(rest)

    print("用法：python -m quotesys [desktop|preview|server|client] [參數]", file=sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
