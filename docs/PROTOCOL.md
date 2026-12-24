# 通訊協定規格（NDJSON/1.0）

伺服器與客戶端之間只用 TCP + NDJSON：一行一個 JSON 物件、UTF-8 編碼、單筆上限 64 KiB。
TCP 沒有訊息邊界，因此用換行 `\n` 當分隔；`MessageReader` 會處理「一個封包塞多筆」與
「一筆被切成多個封包」兩種情況。

```
{"type":"chat","text":"大家好"}\n
{"type":"quote","spec":{"base":"std",...}}\n
```

## 連線流程

```mermaid
sequenceDiagram
    participant C as 客戶端
    participant S as 伺服器
    C->>S: TCP 連線
    S-->>C: welcome（client_id、指令清單）
    C->>S: join（name）
    S-->>C: joined（實際名稱，重複時自動加 #2）
    S-->>其他連線: system（「X 加入討論室」）
    C->>S: chat / ask / quote / command / ping
    C->>S: leave（或直接關閉）
```

伺服器會為每個連線保留一個預設名稱（`訪客-xxxx`），送出 `join` 之後才改成客戶端指定的名稱；
若名稱重複會依序變成 `小明#2`、`小明#3`。

## 客戶端 → 伺服器

| type | 欄位 | 說明 |
| --- | --- | --- |
| `join` | `name: str` | 設定名稱（最長 24 字、只保留可列印字元） |
| `chat` | `text: str` | 討論訊息，1–1000 字；以 `!` 開頭會被當成指令 |
| `ask` | `question: str` | 查詢知識庫，1–500 字 |
| `quote` | `spec: object` | 需求規格，由伺服器計算並廣播 |
| `command` | `name: str` | `help`／`list`／`stats`／`top`／`who`／`history` |
| `ping` | — | 連線測試 |
| `leave` | — | 主動離線（伺服器會廣播離開訊息） |

## 伺服器 → 客戶端

| type | 主要欄位 | 說明 |
| --- | --- | --- |
| `welcome` | `client_id`, `name`, `server`, `protocol`, `commands`, `message` | 連線後第一則 |
| `joined` | `name`, `previous_name` | 改名結果 |
| `chat` | `from`, `text`, `ts` | 廣播的討論訊息 |
| `system` | `text`, `ts`（指令回覆另含 `command`） | 系統訊息、指令輸出 |
| `answer` | `from`, `question`, `answer`, `status`, `suggestions`, `ts` | 廣播的提問與知識庫回覆；`from` 是發問者，`status` 為 `success` 或 `not_found` |
| `quote` | `from`, `quote_id`, `quote` | 完整報價單（結構見下） |
| `pong` | `ts` | 回應 `ping` |
| `error` | `code`, `message`, `problems[]` | 錯誤，`code` 固定值如下 |

### 錯誤代碼

| code | 觸發情境 |
| --- | --- |
| `bad_json` | JSON 格式錯誤或頂層不是物件 |
| `bad_encoding` | 不是合法的 UTF-8 |
| `empty` | 空訊息 |
| `too_large` | 單筆超過 64 KiB |
| `incomplete` | 連線在訊息結束前關閉 |
| `unknown_type` | 未知的 `type` |
| `invalid_name` | 名稱空白或型別錯誤 |
| `invalid_chat` | 訊息空白或超過 1000 字 |
| `invalid_question` | 問題空白或超過 500 字 |
| `invalid_spec` | `spec` 不是物件 |
| `quote_invalid` | 規格不合法，`problems` 列出所有可修正項目 |

協定層錯誤（`bad_json`、`too_large` 等）送出後即關閉連線；業務層錯誤只回傳訊息，連線保留。

## 報價單結構（`quote` 訊息的 `quote` 欄位）

```json
{
  "quote_id": 1,
  "currency": "TWD",
  "created_at": "2026-11-19T10:36:48+08:00",
  "base": {"code": "std", "name": "標準版", "price": 15000, "desc": "..."},
  "items": [
    {"name": "標準版", "detail": "base", "qty": 1, "unit": "", "unit_price": 15000, "amount": 15000, "note": "..."}
  ],
  "recurring_items": [
    {"name": "主機代理", "detail": "host", "qty": 1, "unit": " 年", "unit_price": 1000, "amount": 1000, "note": "方案含 1 年"}
  ],
  "one_time_total": 46550,
  "recurring_total": 31200,
  "first_period_total": 77750,
  "period_months": 24,
  "warnings": ["此為估算起價，實際金額依需求、內容與工期調整。"],
  "spec": {"base": "std", "types": ["corporate"], "...": "..."}
}
```

- `items`：一次性費用（方案、類型、風格、內容、加購、源代碼、敏感內容）。
- `recurring_items`：首期經常性費用（主機、維護、網域），`period_months` 是維護期間。
- `first_period_total = one_time_total + recurring_total`。
- 金額一律為整數 TWD。

## 需求規格（`spec`）

| 欄位 | 型別 | 預設 | 範圍／說明 |
| --- | --- | --- | --- |
| `base` | str | 必填 | `basic`、`std`、`adv`、`uiux`、`refactor`、`consult` |
| `types` | str 或 str[] | — | 網站類型，非單獨服務時至少一項 |
| `style` | str | `minimal` | 七種風格 |
| `content` | str | `self` | `self`、`light`、`heavy` |
| `options` | str[] | `[]` | 加購項目 |
| `extra_areas` | int | 0 | 0–100 |
| `languages` | int | 1 | 1–20（>1 才收多語系費） |
| `host_years` | int | 方案下限 | 0–10 |
| `domain_years` | int | 0 | 0–10 |
| `extra_pre_changes` | int | 0 | 0–100 |
| `extra_post_changes` | int | 0 | 0–100 |
| `source_code` | bool | false | 僅標準版／進階版 |
| `sensitive` | bool | false | 主機與維護加倍 |

驗證失敗時 `problems` 會一次列出所有問題，例如：

```json
{"type":"error","code":"quote_invalid","message":"報價條件有誤，請修正後再送出。",
 "problems":["電商／購物網站僅適用標準版或進階版","「金流串接」僅適用標準版或進階版"]}
```

## 桌面介面的指令（上層 API）

webui2 的頁面不直接講 NDJSON，而是呼叫 `Bridge.dispatch(cmd, payload)`；兩者關係是
「UI → Bridge → RoomClient／QuoteServer → NDJSON」。UI 指令固定回傳 `{"ok": bool, ...}`：

| 指令 | payload | 回傳 |
| --- | --- | --- |
| `server.status` | — | `status`（running、port、sessions、stats） |
| `server.start` / `server.stop` | `port` / — | `status` |
| `server.log` | `limit` | `lines[]` |
| `server.questions` / `add_question` / `delete_question` | — / `question, answer, category` / `id` | `questions[]` |
| `server.quotes` / `server.quote` | `limit` / `id` | `quotes[]` / `quote` |
| `server.chat` | `limit` | `chat[]` |
| `client.status` | — | `client`（連線狀態、名稱、位址） |
| `client.connect` / `client.disconnect` | `host, port, name` / — | `client` |
| `client.send` / `client.ask` / `client.command` / `client.rename` | `text` / `question` / `name` / `name` | `ok`（失敗附 `error`） |
| `client.messages` | `since` | `messages[]`（每則帶遞增 `seq`）、`last_seq` |
| `client.clear` | — | `ok`（清空本地訊息；`seq` 不重置） |
| `quote.catalog` | — | 價目快照 |
| `quote.preview` / `quote.submit` | `spec` | `quote` / `ok` |
| `quote.history` | `limit` | `quotes[]` |

`client.messages` 用 `seq` 做增量抓取，前端每 0.8 秒輪詢一次即可，不需要 WebSocket。
