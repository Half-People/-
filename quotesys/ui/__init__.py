"""介面層：webui2 桌面視窗、HTTP 預覽與前端指令橋接。

`Bridge` 是唯一的前端入口。它不 import webui，因此可以直接在單元測試裡呼叫，
webui2 與預覽伺服器都只是把它接到瀏覽器。
"""

from .bridge import Bridge

__all__ = ["Bridge"]
