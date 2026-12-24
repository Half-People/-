# 網頁報價協作系統

多人同時連線的網站報價系統：客戶端在同一個討論室談需求，伺服器依
[halphastech.com](https://halphastech.com/quote) 的公開價目即時算出 TWD 報價單並廣播，
資料寫入 SQLite；桌面介面以 [webui2](https://github.com/webui-dev/python-webui) 實作，
提供三個本地頁面（伺服器主控台、討論室、報價試算）。

## 特色

- **分層架構**：`ui → transport → domain / storage`，領域層是純計算，可直接單元測試。
- **金額只在伺服器算**：客戶端只送需求規格（spec），報價由 `domain.engine` 統一產生。
- **即時廣播**：任何人的發言與報價單都會同步到所有連線。
- **三個本地頁面**：webui2 開三個視窗（主控台＋兩個獨立客戶端，啟動時自動啟動伺服器並連線），客戶端可在討論室與報價試算間切換，換頁不斷線。
- **方便的知識庫提問**：討論室主輸入框可切換「討論／提問」模式，知識庫題目自動完成、側欄快速提問清單一點即問，模糊比對的建議也能直接點選；提問與回答會同步廣播給所有客戶端並標出發問者。
- **零前端框架**：HTML + CSS + 原生 JS，`webui2` 與一般瀏覽器共用同一組頁面與同一支 API。
- **230 個自動化測試**：`python -m unittest discover -s tests`，約 34 秒跑完。

## 安裝

```bash
python -m pip install -r requirements.txt   # 只有 webui2
```

### Windows 一鍵啟動（不需任何環境）

直接雙擊專案根目錄的 `start.bat`。第一次執行會在 `.runtime\` 內準備可攜版 Python 3.12.10、
pip 與 webui2（約下載 14 MB、解壓後 35 MB，只需要網路與寫入權限，不用管理員），之後雙擊約 1 秒就開好視窗。
`.runtime\` 已加入 `.gitignore`；把含 `.runtime\` 的整個資料夾複製到另一臺電腦即可離線執行。

- 找不到 WebView2 Runtime 或桌面模式啟動失敗時，會自動改用瀏覽器預覽（`http://127.0.0.1:5080`）。
- 也能帶參數執行其他子命令：`start.bat preview --demo`、`start.bat server`、`start.bat client`。

## 啟動

```bash
python -m quotesys desktop          # webui2 三個視窗（主控台＋兩個客戶端）
python -m quotesys preview --demo   # 一般瀏覽器預覽，附示範資料
python -m quotesys server -p 1060   # 純命令列 TCP 伺服器
python -m quotesys client           # 純命令列客戶端
```

`desktop` 開啟後會自動啟動伺服器，並讓「客戶 A」「客戶 B」兩個客戶端視窗自動連線；也可以在主控台按「停止／啟動」、在客戶端改暱稱後重新連線。
討論室右側的知識庫清單點一下就能提問，或把主輸入框切到「提問」模式直接輸入（有自動完成與可點的模糊建議）；
報價試算頁按「送出到討論室」，報價單會出現在所有客戶端的訊息流與主控台的報價紀錄。

## 目錄結構

```
quotesys/
  config.py            路徑與預設值
  domain/              價目目錄、模型、報價引擎（純計算）
  storage/             SQLite 存取（qa / quotes / chat）
  transport/           NDJSON 協定、TCP 伺服器、客戶端核心
  ui/                  webui2 視窗、HTTP 預覽、頁面與前端資源
  cli.py               命令列入口
tests/                 230 個 unittest 案例
tools/                 demo、benchmark、metrics、SVG 圖表產生器
docs/                  報告、協定規格、截圖與圖表
```

## 測試與量測

```bash
python -m unittest discover -s tests      # 230 tests
python -m tools.demo                      # 重建示範資料
python -m tools.benchmark                 # 效能
python -m tools.metrics && node tools/charts.js && node tools/diagrams.js
```

## 文件

- [docs/REPORT.md](docs/REPORT.md)：完整報告（架構、價目規則、測試、效能、圖表）
- [docs/PROTOCOL.md](docs/PROTOCOL.md)：NDJSON 協定與訊息型別
