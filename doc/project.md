# 工作筆記：網頁報價協作系統（Web Quote Collaboration System）

## 🧭 專案大方向與核心細節 (Project Vision & Blueprint)
> ⚠️ 核心錨點：這個區塊定義專案要幹嘛，AI 不准刪。任何改動都要對得上這裡。

* **【專案終極目標】**：一套分層設計的多人報價協作系統。多個客戶端透過 TCP（NDJSON）連上同一台伺服器討論網站需求，伺服器依 halphastech.com 公開價目即時產生 TWD 報價單並廣播；伺服器與客戶端各有一個以 `webui2` 實作的本地桌面介面（三個頁面：伺服器主控台、討論室、報價試算）。交付物包含程式、測試、架構圖、正式報告。
* **【核心業務邏輯與細節】**：
  1. 金額只能由伺服器計算；客戶端只送需求 spec。
  2. 價格來自 halphastech.com（2026-11-19 抓的 48 項），不得自創。
  3. 折扣只套在有標 `std` / `adv` 的項目：標準版 95 折、進階版 75 折、基礎版原價。
  4. 電商、金流、會員、商品管理+、源代碼僅限標準版／進階版。
  5. 後台內容管理必須搭配主機代理。
  6. 主機 1,000／年；維護基礎 300／月、其他 1,200／月；敏感內容兩者加倍。
  7. 源代碼 100,000，會取消方案贈送的主機年。
  8. 進階版主機滿 8 年再送 2 年；進階版含 2 年網域。
  9. 討論訊息、提問（`ask` 的問題與 `answer` 回覆，含查無建議）與報價單都要廣播給所有連線。
  10. 協定為 NDJSON：一行一個 JSON、UTF-8、單筆上限 64 KiB。
  11. UI 只負責呈現，狀態一律留在 Python（頁面換頁不影響連線）。
* **【架構設計哲學】**：四層分離且單向依賴 `ui → transport → domain`、`transport → storage`、`domain` 不依賴任何人。`domain` 為純計算（無 I/O、無網路），因此可用單元測試鎖住每一條金額規則。UI 與 CLI 共用同一條 `RoomClient` 與同一份 `Bridge`，避免行為分叉。不做 framework magic，也不引入 ORM。
* **【長期擴充規劃】**：價目改由資料庫或 CMS 管理、WebSocket 版網頁討論室、報價單 PDF 與寄送、SQLite 寫入集中為單一 writer 執行緒、多討論室與權限。

## 📌 當前工作狀態 (Current Session)
* **【當前核心任務】**：已完成「提問（問題＋回答／查無建議）廣播給所有連線的客戶端，並標示發問者」。
* **【當前執行步驟 (Step-by-Step)】**：
  * [x] `doc/project.md` 核心業務邏輯第 9 條更新為「討論訊息、提問與報價單都要廣播」
  * [x] `quotesys/transport/server.py` `_on_ask`：`answer` 加上 `from: session.name`，成功與 not_found 都改用 `self._broadcast(...)`；空白／過長的 `error` 仍只回發問者
  * [x] `quotesys/ui/static/chat.js`：`answer` 氣泡標題顯示「發問者・問題」
  * [x] `quotesys/cli.py`：CLI 收到 `answer` 先印 `[提問] 發問者：問題` 再印回答
  * [x] `tools/benchmark.py`：`request()` 新增 `sender` 過濾，並列查詢時忽略別人的 `answer`（因為回答改為廣播）
  * [x] `tests/test_server.py` 新增 2 個（回答廣播、查無也廣播）、`tests/test_bridge.py` 新增 1 個（兩客戶端提問同步），共 230 個測試全數通過（34.434 秒）
  * [x] 重拍 `docs/images/ui-chat.png`、重建 `data/qa.db`、重算 metrics／charts、同步 README／REPORT／PROTOCOL／project.md，並重啟桌面模式三個視窗
* **【為什麼需要這樣做】**：同一間討論室裡客戶 A 的問題與答案客戶 B 看不到，資訊不同步；聊天與報價都是廣播，提問也應一致。
* **【與前一步驟的關聯】**：延續「主控台＋兩個獨立客戶端」；`_on_ask` 從 `_safe_send(session)` 改為 `_broadcast(...)`，兩邊即可同步看到問答。

## 🧠 AI 防忘筆記 (Working Memory Stack)
> 上下文斷掉時先看這裡。
* **目前大腦裡的變數快取**：
  * 可攜 Python：`python-3.12.10-embed-amd64.zip`（11,133,606 bytes），解壓到 `.runtime\python`。
  * embeddable 必須改 `python312._pth`：寫入 `python312.zip`、`.`、`Lib\site-packages`、`..\..`（專案根目錄）、`import site`；否則 `import quotesys` 會失敗（_pth 模式不把 cwd 放進 sys.path）。
  * get-pip：`https://bootstrap.pypa.io/get-pip.py`（2.4 MB）；pip install 用 `-r requirements.txt`（只有 webui2）。
  * webui2 內只有 `webui-windows-msvc-x64\webui-2.dll`，因此 ARM64 Windows 也用 amd64 的可攜版 Python（靠 x64 模擬）。
  * 已實測可攜 Python 可載入 `webui`、`sqlite3`、`difflib`，`build_quote` 結果仍為 77,750。
  * 官方完整安裝器（`python-3.12.10-amd64.exe /quiet InstallAllUsers=0 TargetDir=...`）在本機從 bat 直接呼叫會阻塞到安裝完（實測 139s），但會寫 registry、與其他同版本安裝衝突；改用 embeddable 較乾淨。
  * 已用 `.runtime\python\python.exe -m quotesys desktop` 實測桌面模式可啟動（process 存活、無 stderr）；`start.bat preview --port 5099` 實測頁面 200 與 `quote.catalog` API 正常。
  * `start.bat` 全檔必須 ASCII：第一版在 REM 與 echo 放中文（UTF-8 + chcp 65001）被 cmd 以舊碼頁切斷而噴 `'�攜版' is not recognized`，英文訊息即可避免。
  * 價目：基礎 3,000、標準 15,000、進階 32,000、UIUX 5,000、重構 40,000、咨詢 1,000。
  * 主機 1,000／年、維護 300（基礎）／1,200（其他）每月、網域 700／年、敏感 30,000、源代碼 100,000。
  * 兩張示範報價：一次性 46,550 / 72,125；首期 77,750 / 100,925。
  * 量測數字（write 進 `tools/metrics.json`）：循序查詢 8.15 ms/次（123 次/秒）、20 客戶端併發 128 次/秒、報價 22.92 ms/次；LOC 總計 5,911（測試 1,588）。
  * 示範資料：34 題、2 張報價、3 筆聊天。
  * `webui2` 2.5.8 已安裝，匯入方式 `from webui import webui`；JS 端 `webui.call('api', str)`，Python 端 `event.get_string()` / `event.return_string()`。
  * `webui.Window()` 可開多個視窗，主執行緒最後呼叫 `webui.wait()`；桌面模式開三個視窗：主控台 (1180,820)@(30,30)、客戶 A 討論室 (1080,760)@(90,90)、客戶 B 討論室 (1080,760)@(150,150)。
  * 桌面模式啟動流程：主 Bridge（擁有 server/db）→ 兩個附加 Bridge（`default_name="客戶 A"`／`"客戶 B"`，共用 paths/db/server）→ `_autostart()` 先 `server.start` 再各自 `client.connect`；`client.status` 回 `default_name`，前端拿來預填表單與改視窗標題。
  * 討論室提問：`chat.js` 有 `state.mode`（chat/ask）、`loadQuestions()` 打 `server.questions` 填 `<datalist id="qa-options">` 與側欄 `#qa-quick`；`messages` 與 `qa-quick` 用事件委派處理 `[data-question]` 點擊。`answer` 訊息由伺服器 `_broadcast` 給所有連線（含 `from`），前端氣泡標題顯示「發問者・問題」。
  * 用 force kill 掉 desktop 後 `.WebUI\WebUIChromeProfile` 的 chrome 視窗會殘留；重啟前要一併關掉該 chrome 行程（主行程命令列含 `--user-data-dir=...WebUIChromeProfile`）。
* **潛在隱患/未完成的思緒**：
  * Bridge 指令共 23 個（server 10、client 9、quote 4），文件若再增減要同步 PROTOCOL 與 REPORT 的表格。
  * `start.bat` 的 preview 退回路徑仍只開三個頁面分頁（共用同一個 preview Bridge）；桌面模式才是主控台＋兩客戶端獨立連線。
  * `data/qa.db` 由 TCP 伺服器與 UI 共用，必須 WAL + busy_timeout；跑 `preview --demo` 會對預設 DB 追加資料，交付前要跑 `python -m tools.demo` 重建。
  * `data/qa.db` 由 TCP 伺服器與 UI 共用，必須 WAL + busy_timeout。
  * Windows 上測試 `tearDown` 要等 0.2 秒再刪暫存資料夾，否則 SQLite 鎖檔（WinError 32）。
  * 截圖走 `quotesys.ui.preview --demo` + headless Edge，不要靠 webui 開的實體瀏覽器。
  * webui2 頁面切換用頁內連結（`/pages/quote.html`），不是重新 `window.show()`。
* **下一步直覺**：已修復桌面模式（ASCII root + `/webui.js`）；若之後要改價目，先改 `catalog.py`，再跑 `test_engine`，最後重跑 `tools.metrics` 與 `tools.charts.js`。

## ⚠️ 核心注意事項 (High Priority Caveats)
* **死線規則**：
  * 價格不得偏離官網；改價要更新抓取日期。
  * 金額一律整數 TWD。
  * `domain` 層不得 import `socket`、`sqlite3`、`webui`、`flask`（保持純計算）。
  * UI 不得自行計算金額，一律呼叫 domain 的 `build_quote()`。
  * 文件使用繁體中文、正式語氣、含架構圖；圖檔由 `tools/*.js` 產生，不手改 SVG。
* **歷史教訓**：
  * `commission.html` 會 308 到 `/commission`，抓不到內容。
  * 完整價目在 `JS/common.js` 的 `prices` 陣列。
  * `with sqlite3.connect()` 不會關連線，要自己包 contextmanager。
  * 廣播時對已斷線 socket `sendall` 會丟 `OSError`，要逐個接住。
  * 測試讀 socket 要「讀到符合的 type 為止」，因為隨時有加入／離開廣播插入。
  * Edge headless 對長頁面高度不穩，要給足高度再裁掉底部空白。
  * 官方 `.svg` 圖裡的 `<text>` 不會自動換行，長標籤要手動斷行，否則會溢出框線。
  * webui2 的 `set_root_folder` 不吃非 ASCII 路徑（回 False），畫面會變 `Resource Not Available`；UI 要複製到 ASCII 目錄。
  * webui2 頁面沒載入 `/webui.js` 就不會有 `window.webui`，`show()` 會等 15 秒逾時並顯示 `Connection with the backend is lost`。
  * webui2 的 C DLL 版本字串是 `2.5.0-beta.4`（套件是 2.5.8），錯誤頁上的版本號不是套件版本。

## 📂 當前文件結構與模塊解析 (Project Architecture)
* `quotesys/config.py`：路徑、預設埠、`EVENT_BUFFER_SIZE=400` 等常數（唯一設定來源）。
* `quotesys/domain/catalog.py`：48 項價目與折扣中繼資料。
* `quotesys/domain/models.py`：`QuoteRequest`、`QuoteLine`、`Quote` dataclass 與序列化。
* `quotesys/domain/engine.py`：`parse_request()` 與 `build_quote()`，純計算。
* `quotesys/domain/errors.py`：`QuoteError`（彙整所有驗證問題）。
* `quotesys/storage/database.py`：`Database`（qa / quotes / chat、統計、模糊搜尋、WAL）。
* `quotesys/transport/protocol.py`：`encode_message` / `decode_message` / `MessageReader`。
* `quotesys/transport/server.py`：`QuoteServer`、`ClientSession`、廣播、日誌環形緩衝。
* `quotesys/transport/client.py`：`RoomClient`，供 CLI 與 UI 共用。
* `quotesys/cli.py`：`server_main()`、`client_main()`（主控台入口）。
* `quotesys/ui/bridge.py`：`Bridge`，JSON 指令分派（不依賴 webui，可單測）；可傳入 `database`／`server` 附加在共用伺服器上（`_owns_server=False`）。
* `quotesys/ui/desktop.py`：webui2 三個視窗啟動器（主控台＋客戶 A／B），啟動即自動開伺服器並連線；把 `pages/`、`static/` 同步到 ASCII root folder（`%LOCALAPPDATA%\\QuoteSystem\\ui`）並保留 Window 參考。
* `quotesys/ui/preview.py`：stdlib HTTP 預覽伺服器（開發／截圖用）。
* `quotesys/ui/pages/`：`server.html`、`chat.html`、`quote.html`（都含 `<script src="/webui.js"></script>`）。
* `quotesys/ui/static/`：`app.css`、`bridge.js`、`server.js`、`chat.js`、`quote.js`。
* `tests/`：230 個 unittest 案例。
* `tools/`：demo、benchmark、metrics、charts.js、diagrams.js。
* `docs/`：`REPORT.md`（含架構章節）、`PROTOCOL.md`、`images/ui-*.png`、`images/cli-demo.png`、`images/diagrams/`、`images/charts/`。
* `start.bat`：Windows 一鍵啟動；首次在 `.runtime\` 建可攜 Python 3.12.10 + pip + webui2，再啟動 `quotesys desktop`，缺 WebView2 時退回 `preview`；只有 ASCII 內文。

## ⏳ 歷史狀態清理區 (Archived Conclusions)
* 第二版的扁平結構（`server/quote.py` 等五檔）與 Flask 後台已淘汰，別再引用。
* 舊版 222 個測試的數字已失效，現行基準是 230 個。
* 舊版「兩個視窗共用一個 Bridge」的桌面架構已淘汰，現行是主控台 Bridge 擁有伺服器＋兩個客戶端 Bridge 附加其上。
