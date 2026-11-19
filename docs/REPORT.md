# 網頁開發報價協作系統 — 專案報告

| 項目 | 內容 |
| --- | --- |
| 姓名／學號 | 劉筱駿 / isu11303305a |
| 姓名／學號 |  / isu11303304a |
| 日期 | 2026-11-19 |
| 價目來源 | <https://halphastech.com/quote>（2026-11-19 抓取，TWD） |
| 執行環境 | Python 3.13、SQLite 3、webui2 2.5.8、Windows 11 |
| 程式規模 | 5,551 行（含測試 1,482 行） |
| 測試 | 222 個單元／整合測試，全數通過（約 30 秒） |

---

## 1. 摘要

本專案實作一個「多人同時使用」的網站開發報價系統。客戶端在同一個討論室描述需求，
可以即時發問（由知識庫回答）、也可以直接送出需求規格；報價一律在伺服器端依公開價目
計算，產生的報價單會廣播給所有連線，並寫入 SQLite 供日後查詢與統計。

系統採四層架構（介面、傳輸、領域、儲存）。領域層是純計算，不碰網路與資料庫，因此
每一條金額規則都能被單元測試直接鎖住；傳輸層自訂一套 NDJSON over TCP 的協定，處理
封包切割、合併與大小上限；介面層以 webui2 開啟兩個原生視窗（伺服器主控台、客戶端），
同一個客戶端視窗內可切換「討論室」與「報價試算」兩個頁面，且換頁不會斷線。

---

## 2. 需求與範圍

### 2.1 原始需求

| 編號 | 需求 | 實作位置 |
| --- | --- | --- |
| R1 | 依官網價目計算網站開發報價（TWD） | `domain/catalog.py`、`domain/engine.py` |
| R2 | 多客戶端同時連線，訊息即時廣播 | `transport/server.py` |
| R3 | JSON 格式的應用層協定 | `transport/protocol.py` |
| R4 | 歷史資料持久化與查詢 | `storage/database.py` |
| R5 | 後台管理知識庫與報價紀錄 | 主控台 `server.html` |
| R6 | 伺服器日誌（含連線事件） | `transport/server.py`、主控台日誌面板 |
| R7 | 問題模糊比對與建議 | `storage/database.py` + `difflib` |
| R8 | 使用統計（連線、查詢、報價次數） | `server.status`、`stats` 指令 |
| R9 | 多執行緒伺服器 | 每連線一個執行緒 |
| R10 | 三個本地頁面（主控台、討論室、報價試算） | `ui/pages/`、webui2 |

### 2.2 範圍外

- 帳號密碼與權限：目前任何連上的人都能使用同一個討論室，僅適合內網或本機。
- 線上付款、電子發票、報價單 PDF 輸出。
- 對外部署（TLS、反向代理、雲端資料庫）。

---

## 3. 系統總覽

系統由一個伺服器行程與多個客戶端組成。桌面模式會在同一台機器開兩個 webui2 視窗，
並刻意錯開位置避免完全重疊：伺服器主控台（啟動伺服器、看日誌、管理知識庫與紀錄）與
客戶端（連線後可在討論室與報價試算間切換）。

![主控台](images/ui-server.png)

*圖 3-1：伺服器主控台。上方分頁切換概況、即時日誌、問答資料、報價紀錄與討論紀錄；概況頁顯示連線中的客戶端與統計。*

![討論室](images/ui-chat.png)

*圖 3-2：討論室。訊息流包含一般對話、知識庫回答、系統訊息與報價卡片；右側為線上名單。*

![報價試算](images/ui-quote.png)

*圖 3-3：報價試算。左側勾選需求，右側即時顯示估價單；送出後報價單會出現在所有人的討論室。*

命令列模式另有 `python -m quotesys server` 與 `python -m quotesys client`，兩者與桌面模式共用同一套
傳輸與領域程式碼：

![命令列示範](images/cli-demo.png)

*圖 3-4：`python -m tools.demo` 的輸出，涵蓋加入、對話、精確查詢、模糊建議與兩張報價單。*

---

## 4. 軟體架構

### 4.1 分層架構

![分層架構](images/diagrams/layers.svg)

*圖 4-1：四層架構與依賴方向。箭頭一律由上往下，下層不知道上層存在。*

| 層 | 套件 | 職責 | 允許依賴 |
| --- | --- | --- | --- |
| 介面層 | `quotesys.ui`、`quotesys.cli` | 視窗、頁面、指令解析、把使用者操作轉成 Bridge 指令 | 全部 |
| 傳輸層 | `quotesys.transport` | NDJSON 編解碼、TCP 伺服器與客戶端、廣播、日誌緩衝 | domain、storage |
| 領域層 | `quotesys.domain` | 價目資料、需求驗證、報價計算 | 無（僅標準庫） |
| 儲存層 | `quotesys.storage` | SQLite 存取、查詢統計、模糊比對 | 無 |

這條規則讓領域層可以在毫秒內被測試上千次，也讓「金額算錯」與「網路斷線」這兩類問題
不會混在一起。實際檢查方式：`quotesys/domain/` 底下沒有任何 `import socket`、`import sqlite3`
或 UI 相關的 import。

### 4.2 模組與檔案

![模組依賴](images/diagrams/modules.svg)

*圖 4-2：模組依賴圖。`ui.bridge` 是唯一同時接上伺服器與客戶端的模組。*

| 檔案 | 行數 | 職責 |
| --- | --- | --- |
| `quotesys/config.py` | 43 | 路徑、通訊埠、緩衝大小等預設值 |
| `quotesys/domain/catalog.py` | 223 | 48 項價目資料、折扣查詢、對外價目快照 |
| `quotesys/domain/models.py` | 116 | `QuoteRequest`、`QuoteLine`、`Quote` 資料類別 |
| `quotesys/domain/errors.py` | 17 | `QuoteError`（一次攜帶多個問題） |
| `quotesys/domain/engine.py` | 368 | 驗證、折扣套用、一次性與經常性費用計算 |
| `quotesys/storage/database.py` | 222 | 三張表的存取、連線設定、模糊搜尋、統計 |
| `quotesys/transport/protocol.py` | 76 | 單筆編碼、讀取器（處理切割與合併） |
| `quotesys/transport/server.py` | 475 | 連線執行緒、名稱管理、指令、廣播、日誌 |
| `quotesys/transport/client.py` | 139 | 背景讀取執行緒、執行緒安全送出 |
| `quotesys/ui/bridge.py` | 243 | 23 個 UI 指令的分派與錯誤包裝 |
| `quotesys/ui/desktop.py` | 62 | 開兩個 webui2 視窗、綁定 `api` |
| `quotesys/ui/preview.py` | 183 | 標準庫 HTTP 伺服器，供瀏覽器除錯與截圖 |
| `quotesys/ui/pages/*.html` | 286 | 三個頁面的結構 |
| `quotesys/ui/static/*.js` | 648 | 頁面邏輯與 `API.call` 封裝 |
| `quotesys/ui/static/app.css` | 233 | 共用樣式 |
| `quotesys/cli.py` | 288 | 命令列入口、互動式客戶端 |

行數為檔案實際行數（含空白與註解）；第 11 節的統計則只計非空白、非註解行。

### 4.3 類別設計

![類別圖](images/diagrams/classes.svg)

*圖 4-3：主要類別與關係。*

| 類別 | 責任 | 關鍵方法 |
| --- | --- | --- |
| `QuoteRequest` | 正規化後的輸入 | `to_dict()` |
| `QuoteLine` | 單一計價列 | `amount` 屬性（`qty × unit_price`） |
| `Quote` | 整張報價單 | `one_time_total`、`recurring_total`、`first_period_total`、`to_dict()` |
| `QuoteError` | 一次回報所有驗證問題 | `problems` 清單 |
| `Database` | SQLite 存取 | `add_question`、`find_answer`、`log_quote`、`recent_quotes`、`stats` |
| `MessageReader` | 從 socket 切出完整訊息 | `feed()`、`next_line()` |
| `QuoteServer` | 監聽、接受連線、生命週期 | `start()`、`stop()`、`broadcast()` |
| `ClientSession` | 單一連線的狀態 | `send()`、`handle()` |
| `RoomClient` | 客戶端核心 | `connect()`、`send()`、`messages()` |
| `Bridge` | UI 與核心之間的介面 | `dispatch(cmd, payload)` |

`Quote` 不自己算總額，而是由 `QuoteLine` 的 `amount` 加總；因此在測試裡只要驗證
「列金額」與「總額」兩層，就能定位錯誤是落在單價折扣還是加總。

### 4.4 執行時架構

![執行時部署](images/diagrams/deployment.svg)

*圖 4-4：執行時元件。桌面模式下所有元件都在同一個行程，但網路路徑與跨機器完全相同。*

執行緒模型：

| 執行緒 | 數量 | 工作 |
| --- | --- | --- |
| 主執行緒 | 1 | webui2 事件迴圈（或 HTTP 預覽伺服器） |
| 伺服器 accept | 1 | 等待新連線，交棒給工作執行緒 |
| 連線工作執行緒 | 每個連線 1 個 | 讀取、驗證、計算、查詢、寫入、廣播 |
| 客戶端讀取 | 每個客戶端 1 個 | 阻塞讀 socket，把訊息放進佇列 |
| UI 輪詢 | webui2 內部 | 討論室每 0.8 秒、主控台每 1.5 秒呼叫一次 Bridge |

共享狀態只有兩處：伺服器端的 `_sessions`（以鎖保護）與資料庫（以 WAL + 短連線處理）。
UI 端不直接碰 socket，而是透過 `RoomClient` 的佇列，避免前端輪詢與網路讀取互相阻塞。

---

## 5. 價目與計算

### 5.1 價目來源

官網把完整 48 項價格放在 `JS/common.js` 的 `prices` 陣列，頁面上只顯示部分金額。
本專案把這些數字整理成三類結構：

- **方案**（6 種）：基礎 3,000／標準 15,000／進階 32,000／單獨 UI-UX 5,000／重構 40,000／技術咨詢 1,000。
- **選項**（可多選）：網站類型 10 種、風格 7 種、內容製作 3 級、加購 11 項。
- **費率**：主機 1,000／年、維護 300（基礎）或 1,200／月、網域 700／年、源代碼 100,000、敏感內容 30,000。

![方案價格](images/charts/plans.svg)

*圖 5-1：六種方案的基礎價格。單獨服務（UI/UX、重構、咨詢）不含切版、主機與維護。*

單獨服務（`solo`）在驗證階段就會忽略其他選項，只輸出一列方案費，並附上「其他加購已忽略」警告。

### 5.2 折扣規則

折扣只看「方案 × 項目」，不累乘：

```python
def discount_for(base_code, item):
    if base_code == "std" and "std" in item:
        return item["std"], f"標準版 {int(item['std']*100)} 折"
    if base_code == "adv" and "adv" in item:
        return item["adv"], f"進階版 {int(item['adv']*100)} 折"
    return 1.0, ""
```

![折扣比較](images/charts/discounts.svg)

*圖 5-2：同一項目在標準版與進階版下的實付價格。*

| 規則 | 內容 |
| --- | --- |
| 標準版 | 加購折扣 95 折；進階版為 75 折 |
| 進階版 | 企業／品牌官網、Landing Page、金流、商品管理、多語系、額外部署後修改、表單等 75 折 |
| 基礎版 | 無折扣，且不可加購電商、金流、會員、商品管理+、源代碼 |
| 進階版滿 8 年主機 | 再送 2 年主機（`ADV_GIFT_THRESHOLD`） |

折扣一律四捨五入到整數，並在該列備註「標準版 95 折」等字樣，讓客戶看得出來為什麼金額不是原價。

### 5.3 計算流程

![計算流程](images/diagrams/flow.svg)

*圖 5-3：`build_quote()` 的計算順序。*

1. **驗證**：型別、範圍、方案限制（例如電商只能標準／進階）、加購前置條件（複雜後台需要主機代理）。
   所有問題一次收集，回傳 `problems[]`。
2. **一次性費用**：方案 → 網站類型（各一列）→ 風格（客製化 +2,000）→ 內容製作（9,000／15,000）
   → 加購 → 額外區域（1,000／區）→ 多語系（3,000／語）→ 額外修改（前 200／次、後 2,000／次）
   → 源代碼（100,000）→ 敏感內容（30,000）。
3. **經常性費用**：主機（扣除方案贈送與活動贈送）、維護（`12 × host_years` 個月）、網域（扣除贈送）。
4. **加總**：`first_period_total = one_time_total + recurring_total`。
5. **警告**：估算性質、起價項目、多語系不含翻譯、源代碼不贈主機、敏感內容加倍等。

金額只在這一層產生。客戶端送出的 `spec` 不含任何價格，即使有人手動改前端也改不了報價。

### 5.4 驗算

**案例 A：企業形象官網**（標準版、企業官網、科技感、輕量內容、SEO、表單、1 個額外區域、2 年主機、2 年網域）

| 項目 | 數量 | 單價 | 金額 |
| --- | --- | --- | --- |
| 標準版 | 1 | 15,000 | 15,000 |
| 企業／品牌官網 | 1 | 5,000 | 5,000 |
| 輕量級內容製作 | 1 | 9,000 | 9,000 |
| SEO 基礎設定 | 1 | 8,550（95 折） | 8,550 |
| 表單／預約系統 | 1 | 8,000 | 8,000 |
| 多加一個功能區域 | 1 | 1,000 | 1,000 |
| **一次性小計** | | | **46,550** |
| 主機代理 | 1 年（方案含 1 年） | 1,000 | 1,000 |
| 每月維護 | 24 個月 | 1,200 | 28,800 |
| 自訂網域 | 2 年 | 700 | 1,400 |
| **首期總計** | | | **77,750** |

**案例 B：電商網站**（進階版、電商、精品風格、自備內容、金流、商品管理、會員、SEO、2 年主機＋網域）

| 項目 | 數量 | 單價 | 金額 |
| --- | --- | --- | --- |
| 進階版 | 1 | 32,000 | 32,000 |
| 電商／購物網站 | 1 | 5,000 | 5,000 |
| 金流串接 | 1 | 11,250（75 折） | 11,250 |
| 商品管理 | 1 | 4,125（75 折） | 4,125 |
| 會員系統／登入 | 1 | 13,000 | 13,000 |
| SEO 基礎設定 | 1 | 6,750（75 折） | 6,750 |
| **一次性小計** | | | **72,125** |
| 主機代理 | 0 年（方案含 2 年） | 1,000 | 0 |
| 每月維護 | 24 個月 | 1,200 | 28,800 |
| 自訂網域 | 0 年（方案含 2 年） | 700 | 0 |
| **首期總計** | | | **100,925** |

![案例 A 金額組成](images/charts/quote1.svg)

*圖 5-4：案例 A 的金額組成。*

![案例 B 金額組成](images/charts/quote2.svg)

*圖 5-5：案例 B 的金額組成，折扣列以較淺的色塊標示。*

![兩案比較](images/charts/compare.svg)

*圖 5-6：兩案的類別佔比。兩案維護費相同，差別主要在方案與加購。*

這兩個案例同時是 `tests/test_engine.py` 的斷言對象，任何改動價目或規則導致總額變動，測試會立刻失敗。

---

## 6. 通訊協定

完整的欄位定義見 [PROTOCOL.md](PROTOCOL.md)，本節只摘要設計重點。

![時序圖](images/diagrams/sequence.svg)

*圖 6-1：連線、發問、報價的時序。*

- **框架**：一行一個 JSON（NDJSON），UTF-8，單筆上限 64 KiB。
- **邊界處理**：`MessageReader` 保留未完成的片段，處理「一個封包多筆」與「一筆跨多個封包」。
- **分層錯誤**：協定錯誤（`bad_json`、`too_large`）送出後關閉連線；業務錯誤（`quote_invalid`、
  `invalid_question`）只回錯誤訊息，連線保留。理由是前者代表對端實作有問題，後者只是使用者打錯字。
- **身分**：連線時給一組 `client_id` 與預設名稱（`訪客-xxxx`），送出 `join` 才改成自訂名稱；
  重複名稱自動變成 `小明#2`，避免廣播時分不清是誰。
- **廣播**：`chat`、`quote`、加入／離開的 `system` 會送給所有連線（含發送者），因此客戶端不需要
  自己補一筆本地訊息。

### 6.1 連線狀態

![狀態機](images/diagrams/state.svg)

*圖 6-2：單一連線的狀態變化。*

| 狀態 | 進入條件 | 可接受的訊息 |
| --- | --- | --- |
| `connected` | TCP 建立、已送 `welcome` | `join`、`chat`、`ask`、`quote`、`command`、`ping` |
| `named` | 收到 `join` | 同上 |
| `closed` | `leave`、對端關閉、協定錯誤 | — |

離開時伺服器會廣播「X 離開討論室」，並把該連線從名單移除；若名稱已被別人使用，其他人可用
原名稱重新加入。

---

## 7. 資料儲存

![資料庫關聯](images/diagrams/er.svg)

*圖 7-1：三張表。`qa.question_key` 是正規化後的唯一鍵，用來做精確比對。*

| 表 | 欄位 | 說明 |
| --- | --- | --- |
| `qa` | `id`、`question`、`question_key`、`answer`、`category`、`query_count`、`created_at` | 知識庫；`query_count` 記錄被命中次數，供 `top` 指令使用 |
| `quotes` | `id`、`created_at`、`client`、`spec_json`、`total`、`quote_json` | 報價紀錄；同時存規格與完整報價單，方便日後重算 |
| `chat` | `id`、`created_at`、`client`、`text` | 討論紀錄 |

設計取捨：

- **短連線**：每次操作開一次連線、用完即關（`with Database(...) as db`），避免多執行緒共用連線。
- **WAL + `busy_timeout=5000`**：允許同時讀寫，寫入衝突時最多等 5 秒而不是立刻失敗。
- **`question_key`**：去掉尾部問號、句號與所有空白並轉小寫，讓「多少錢？」「多少錢」視為同一題。
- **模糊比對**：精確命中失敗時，用 `difflib.SequenceMatcher` 對正規化後的 key 算相似度，
  互相包含的句子再加分，取前 3 名（門檻 0.45）回傳「建議」，而不是硬猜答案。
- **參數化查詢**：所有 SQL 都用 `?` 佔位，字串不進 SQL 語法。

目前示範資料：34 題知識庫、2 張報價、3 筆聊天。

---

## 8. 使用者介面

### 8.1 webui2 桌面模式

```python
from webui import webui

def _make_window(webui, title, page, size, position, bridge):
    window = webui.Window()
    window.set_size(*size)
    window.set_minimum_size(880, 600)
    window.set_position(*position)
    window.set_root_folder(str(UI_DIR))
    window.bind("api", on_api)
    window.show(f"pages/{page}")
    return window

window_a = _make_window(webui, "伺服器主控台", "server.html", (1200, 840), (40, 40), bridge)
window_b = _make_window(webui, "討論室", "chat.html", (1120, 800), (120, 120), bridge)
try:
    webui.wait()
finally:
    bridge.shutdown()
```

兩個視窗刻意錯開 80 px，避免完全重疊（webui2 沒有螢幕尺寸 API，所以位置是固定的）。
兩個視窗共用一個 `Bridge`。客戶端視窗用頁內連結（`chat.html` ↔ `quote.html`）切換頁面；
連線狀態存在 Python 的 `RoomClient` 裡，所以切到報價試算再切回討論室，訊息不會消失也不用重連。

頁面與 webui2 之間的溝通只有一個入口：

```js
// static/bridge.js
const API = {
  async call(cmd, payload = {}) {
    const raw = await window.webui.call("api", JSON.stringify({ cmd, payload }));
    return JSON.parse(raw);
  },
};
```

`app.css` 定義顏色、間距與元件樣式，三個頁面共用，沒有引入任何前端框架或 CDN。

### 8.2 三個頁面

**主控台（`server.html`）**：啟動／停止伺服器、連線狀態、統計（連線數、查詢數、報價數）、
知識庫新增與刪除、報價紀錄、聊天紀錄、即時日誌。日誌來自伺服器的環形緩衝（400 行），
主控台每次取最新 120 筆重畫，並在原本就貼近底部時自動捲到最新一筆。

**討論室（`chat.html`）**：連線表單（主機、Port、暱稱）、訊息流、線上名單、我的身分、快速提問與指令按鈕。
訊息依種類呈現：一般對話在左、自己的在右、系統訊息置中、知識庫回答有標籤、報價單以卡片呈現
（方案、總額、項目數）。右上角的「報價試算」連到試算頁，送出後的報價單會出現在這裡。

**報價試算（`quote.html`）**：方案、網站類型、風格、內容製作、加購、數量欄位（主機年數、網域、
額外區域、語系、修改次數）、進階選項（源代碼、敏感內容）。任一欄位變動就打一次 `quote.preview`
即時重算，並顯示警告。按「送出到討論室」會呼叫 `quote.submit`，由伺服器正式計算、寫入資料庫並廣播。

### 8.3 瀏覽器預覽

`preview.py` 用標準庫 `ThreadingHTTPServer` 提供同一組頁面（`/pages/`、`/static/`）與 `POST /api`，
因此可以用一般瀏覽器除錯、用無頭瀏覽器截圖，且不需要安裝 webui2：

```bash
python -m quotesys preview --demo --port 8080
```

`--demo` 會在資料庫不存在時寫入示範資料。這條路徑與桌面模式的差異只有「訊息怎麼送到頁面」，
其餘（頁面、Bridge、核心）完全相同。

---

## 9. 測試

![測試分布](images/charts/tests.svg)

*圖 9-1：222 個測試的分布。*

| 測試檔 | 案例 | 涵蓋重點 |
| --- | --- | --- |
| `test_engine.py` | 80 | 每個方案的基礎價、每種折扣、贈送主機、源代碼、敏感內容、單獨服務、範圍驗證、錯誤一次回報、兩個完整案例的總額 |
| `test_database.py` | 36 | 建表、重複問題、查詢命中與次數累加、模糊建議、刪除、報價與聊天寫入、統計、併發寫入 |
| `test_server.py` | 40 | 啟動／停止、重複啟動、連線歡迎訊息、改名與重名、聊天驗證、廣播給多人、指令輸出、報價錯誤、日誌緩衝、斷線清理 |
| `test_bridge.py` | 33 | 23 個 UI 指令、未知指令、參數錯誤、伺服器未啟動時的行為、報價預覽與送出、訊息增量抓取 |
| `test_protocol.py` | 20 | 編碼、解碼、切割、合併、空行、超長訊息、非法 UTF-8、非法 JSON |
| `test_client.py` | 13 | 連線、接收、多執行緒送出、斷線後重連、關閉時的清理 |

測試策略：

1. **領域層用表格驅動**：同一條規則（例如「電商只能標準／進階」）用多組輸入驗證，出錯時訊息直接指出哪一組。
2. **傳輸層用真實 socket**：伺服器測試會真的開在 `127.0.0.1:0`（由系統配埠），避免 mock 掩蓋真實問題。
3. **整合測試走完整路徑**：`test_bridge.py` 從 Bridge 指令一路打到 socket 與資料庫，確認三層串起來是對的。
4. **時間與數量都可重現**：示範資料固定，報價總額是常數，效能測試的數量寫在 `tools/benchmark.py`。

```bash
python -m unittest discover -s tests
# Ran 222 tests in 28.652s — OK
```

---

## 10. 效能

![效能](images/charts/perf.svg)

*圖 10-1：三項量測結果。*

| 項目 | 設定 | 結果 |
| --- | --- | --- |
| 循序查詢 | 500 次 `ask` | 5.18 ms／次（約 193 次／秒） |
| 併發查詢 | 20 個客戶端 × 50 次 | 5.33 秒完成 1,000 次（約 188 次／秒） |
| 報價計算 | 200 次 `quote` | 6.85 ms／次 |

解讀：

- 單次查詢的主要成本是 TCP 往返與 SQLite 寫入（`query_count` 累加），不是計算。
- 併發 20 個客戶端時吞吐量幾乎不變，表示每連線一個執行緒的模型在這個規模下足夠；
  真正的瓶頸會先出現在 SQLite 寫入鎖，而不是 GIL。
- 報價本身是純算術，6.85 ms 主要花在網路與資料庫寫入；若只算 `build_quote()`，時間在微秒級。

量測方式（`tools/benchmark.py`）：伺服器開在本機隨機埠、資料庫用暫存檔、每個客戶端先 `join`
再開始計時，量測期間不印日誌。數字會隨機器不同，重點是相對關係。

---

## 11. 程式規模

![程式規模](images/charts/loc.svg)

*圖 11-1：各層行數（不含空行與註解）。*

| 分類 | 行數 |
| --- | --- |
| 領域層 | 756 |
| 傳輸層 | 709 |
| 介面層（Python） | 497 |
| 介面層（HTML/CSS/JS） | 1,167 |
| 命令列 | 331 |
| 儲存層 | 230 |
| 工具（demo／benchmark／metrics） | 379 |
| 測試 | 1,482 |
| **合計** | **5,551** |

測試行數接近正式程式碼的一半，主要集中在領域與傳輸兩層；介面層以手動驗證與截圖為主。

---

## 12. 已知限制

| 限制 | 影響 | 可能做法 |
| --- | --- | --- |
| 沒有帳號與權限 | 任何連線者都能看到全部訊息 | 加入 token 或簡單密碼，並在 `join` 階段驗證 |
| 訊息只存在記憶體與資料庫，沒有重送機制 | 斷線期間的廣播會遺失 | 客戶端用 `since` 補抓資料庫紀錄 |
| 報價不含稅、不含第三方費用 | 與官網「起價」精神一致，但客戶可能誤解 | 在報價單加上「未稅」與費用說明欄 |
| 單一伺服器行程 | 無法水平擴充 | 目前規模不需要；真要擴充需把廣播改成外部匯流排 |
| SQLite 寫入序列化 | 高寫入量時會等待 | 已用 WAL 與 5 秒 timeout 緩解 |
| webui2 需本機安裝 | 無法直接當網站提供 | 另有 `preview` 模式，但正式對外仍需反向代理與驗證 |

---

## 13. 結論

這個系統把「報價」這件事拆成三個獨立的問題：價格怎麼算（領域層）、訊息怎麼送（傳輸層）、
人怎麼操作（介面層）。分開之後，每一層都可以單獨驗證：222 個測試裡有 80 個只測金額規則，
傳輸層用真實 socket 測邊界情況，介面層則靠同一組頁面在 webui2 與瀏覽器上跑同一份程式碼。

以 webui2 取代 Flask 之後，桌面模式不需要啟動瀏覽器與額外的 Web 伺服器，三個頁面就在兩個原生視窗裡；
同時保留 `preview` 這條純標準庫的路徑，讓除錯與截圖不依賴桌面環境。價目與規則集中在
`domain/catalog.py`，日後官網調價只需要改一個檔案，並用測試確認總額變化符合預期。

---

## 附錄 A：環境與重現

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests        # 222 tests
python -m quotesys desktop                  # 桌面模式
python -m quotesys preview --demo           # 瀏覽器預覽
python -m tools.demo                        # 重建示範資料與 CLI 輸出
python -m tools.benchmark                   # 效能
python -m tools.metrics                     # 產生 tools/metrics.json
node tools/charts.js                        # 8 張統計圖
node tools/diagrams.js                      # 8 張架構圖
```

## 附錄 B：檔案清單

```
quotesys/
  __main__.py          命令列入口（desktop / preview / server / client）
  config.py            路徑與預設值
  cli.py               命令列伺服器與互動客戶端
  domain/              catalog.py models.py engine.py errors.py
  storage/             database.py
  transport/           protocol.py server.py client.py
  ui/                  bridge.py desktop.py preview.py
    pages/             server.html chat.html quote.html
    static/            app.css bridge.js server.js chat.js quote.js
tests/                 test_engine.py test_database.py test_server.py
                       test_bridge.py test_protocol.py test_client.py
tools/                 demo.py benchmark.py metrics.py + diagrams.js charts.js
docs/                  REPORT.md PROTOCOL.md images/
```
