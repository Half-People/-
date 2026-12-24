// 畫軟體結構圖（分層、模組、類別、時序、流程、狀態、ER、部署）。
// 零依賴，SVG 直接組字串，跑法：node tools/diagrams.js
// 輸出：docs/images/diagrams/*.svg

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "docs", "images", "diagrams");

const INK = "#1f2937";
const MUTED = "#64748b";
const LINE = "#94a3b8";
const FONT = "'Segoe UI','Microsoft JhengHei','Noto Sans TC',sans-serif";

const C = {
  ui: { fill: "#eef4ff", stroke: "#3b5bdb" },
  transport: { fill: "#ecfdf5", stroke: "#0f766e" },
  domain: { fill: "#fff7ed", stroke: "#c2410c" },
  storage: { fill: "#f5f3ff", stroke: "#6d28d9" },
  neutral: { fill: "#f8fafc", stroke: "#94a3b8" },
  dark: { fill: "#102a4f", stroke: "#102a4f" },
};

fs.mkdirSync(OUT, { recursive: true });

const esc = (text) =>
  String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function text(x, y, content, opts = {}) {
  const size = opts.size || 12;
  const anchor = opts.anchor || "start";
  const weight = opts.weight || 400;
  const fill = opts.fill || INK;
  const halo = opts.halo ? ` stroke="#ffffff" stroke-width="4" paint-order="stroke"` : "";
  return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}" font-family="${FONT}"${halo}>${esc(content)}</text>`;
}

function frame(width, height, title, subtitle, body) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
<defs>
  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M 0 0 L 10 5 L 0 10 z" fill="${LINE}"/>
  </marker>
</defs>
<rect width="${width}" height="${height}" fill="#ffffff"/>
${text(28, 38, title, { size: 17, weight: 700 })}
${text(28, 60, subtitle, { size: 12, fill: MUTED })}
${body}
</svg>
`;
}

function save(name, content) {
  fs.writeFileSync(path.join(OUT, name), content, "utf8");
  console.log("寫出 docs/images/diagrams/" + name);
}

function box({ x, y, w, h, title, lines = [], tone = C.neutral, titleSize = 13, lineSize = 11.5, radius = 10 }) {
  const items = lines
    .map((line, index) => text(x + 14, y + 42 + index * 16, line, { size: lineSize, fill: MUTED }))
    .join("");
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${radius}" fill="${tone.fill}" stroke="${tone.stroke}" stroke-width="1.4"/>
${text(x + 14, y + 23, title, { size: titleSize, weight: 600 })}${items}`;
}

function band({ x, y, w, h, label, tone }) {
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="12" fill="${tone.fill}" stroke="${tone.stroke}" stroke-width="1.2" stroke-dasharray="5 4" opacity="0.55"/>
${text(x + 12, y + h - 10, label, { size: 11, fill: tone.stroke, weight: 600 })}`;
}

function wire(points, opts = {}) {
  const d = points.map((point, index) => `${index === 0 ? "M" : "L"} ${point[0]} ${point[1]}`).join(" ");
  const dash = opts.dash ? ` stroke-dasharray="${opts.dash}"` : "";
  const end = opts.arrow === false ? "" : ` marker-end="url(#arrow)"`;
  return `<path d="${d}" fill="none" stroke="${opts.color || LINE}" stroke-width="${opts.width || 1.4}"${dash}${end}/>`;
}

function tag(x, y, content, opts = {}) {
  const size = opts.size || 11;
  const width = [...String(content)].reduce((sum, ch) => sum + (ch.charCodeAt(0) > 0x2e80 ? size : size * 0.56), 0) + 10;
  return `<rect x="${x - width / 2}" y="${y - size - 4}" width="${width}" height="${size + 8}" rx="6" fill="#ffffff" stroke="${opts.stroke || "#e2e8f0"}" stroke-width="1"/>
${text(x, y, content, { size, anchor: "middle", fill: opts.fill || MUTED })}`;
}

// ---------------------------------------------------------------------------- 1. 分層架構
{
  const width = 900;
  const height = 560;
  let body = "";

  body += band({ x: 40, y: 84, w: 820, h: 96, label: "介面層（ui）", tone: C.ui });
  body += box({
    x: 60, y: 96, w: 240, h: 70, title: "desktop.py", tone: C.ui,
    lines: ["webui2 開三個視窗", "把 JS 呼叫接到 Bridge"],
  });
  body += box({
    x: 320, y: 96, w: 250, h: 70, title: "pages / static", tone: C.ui,
    lines: ["server.html、chat.html、quote.html", "app.css、bridge.js、各頁腳本"],
  });
  body += box({
    x: 590, y: 96, w: 250, h: 70, title: "preview.py / bridge.py", tone: C.ui,
    lines: ["標準庫 HTTP 預覽（截圖用）", "JSON 指令分派（可單元測試）"],
  });

  body += band({ x: 40, y: 196, w: 820, h: 92, label: "傳輸層（transport）", tone: C.transport });
  body += box({ x: 60, y: 208, w: 240, h: 66, title: "protocol.py", tone: C.transport, lines: ["NDJSON 編解碼", "MessageReader（黏包／半包）"] });
  body += box({ x: 320, y: 208, w: 250, h: 66, title: "server.py", tone: C.transport, lines: ["QuoteServer / ClientSession", "每連線一條執行緒、廣播"] });
  body += box({ x: 590, y: 208, w: 250, h: 66, title: "client.py", tone: C.transport, lines: ["RoomClient", "CLI 與 UI 共用"] });

  body += band({ x: 40, y: 304, w: 480, h: 92, label: "領域層（domain，純計算）", tone: C.domain });
  body += box({ x: 60, y: 316, w: 200, h: 66, title: "engine.py", tone: C.domain, lines: ["parse_request", "build_quote"] });
  body += box({ x: 280, y: 316, w: 220, h: 66, title: "catalog / models", tone: C.domain, lines: ["價目、折扣、dataclass"] });

  body += band({ x: 540, y: 304, w: 320, h: 92, label: "儲存層（storage）", tone: C.storage });
  body += box({ x: 560, y: 316, w: 280, h: 66, title: "database.py", tone: C.storage, lines: ["Database：qa / quotes / chat", "WAL、busy_timeout、統計"] });

  body += box({ x: 300, y: 424, w: 300, h: 54, title: "SQLite 檔案（data/qa.db）", tone: C.neutral });

  body += wire([[180, 166], [180, 208]], { color: C.ui.stroke });
  body += wire([[700, 166], [700, 208]], { color: C.ui.stroke });
  body += wire([[445, 274], [445, 316]], { color: C.domain.stroke });
  body += wire([[700, 274], [700, 316]], { color: C.storage.stroke });
  body += wire([[450, 382], [450, 424]], { color: C.storage.stroke });

  body += tag(180, 196, "呼叫指令", { stroke: C.ui.stroke, fill: C.ui.stroke });
  body += tag(760, 300, "SQL / 統計", { stroke: C.storage.stroke, fill: C.storage.stroke });
  body += tag(452, 306, "build_quote()", { stroke: C.domain.stroke, fill: C.domain.stroke });

  body += text(40, 508, "依賴方向只有一個：介面 → 傳輸 → 領域／儲存。領域層不 import socket、sqlite3 或 webui，", { size: 12, fill: MUTED });
  body += text(40, 528, "因此每一條金額規則都能用單元測試鎖住，換掉介面或儲存方式時不必動計算邏輯。", { size: 12, fill: MUTED });

  save("layers.svg", frame(width, height, "分層架構", "四層單向依賴：介面層 → 傳輸層 → 領域層／儲存層", body));
}

// ---------------------------------------------------------------------------- 2. 模組依賴
{
  const width = 900;
  const height = 540;
  let body = "";

  const nodes = {
    desktop: { x: 40, y: 96, w: 180, h: 62, title: "ui/desktop.py", lines: ["webui2 視窗"], tone: C.ui },
    preview: { x: 40, y: 186, w: 180, h: 62, title: "ui/preview.py", lines: ["HTTP 預覽"], tone: C.ui },
    pages: { x: 40, y: 276, w: 180, h: 62, title: "ui/pages + static", lines: ["三個頁面"], tone: C.ui },
    bridge: { x: 260, y: 140, w: 180, h: 62, title: "ui/bridge.py", lines: ["dispatch(cmd, payload)"], tone: C.ui },
    server: { x: 480, y: 96, w: 180, h: 62, title: "transport/server.py", lines: ["QuoteServer"], tone: C.transport },
    client: { x: 480, y: 186, w: 180, h: 62, title: "transport/client.py", lines: ["RoomClient"], tone: C.transport },
    protocol: { x: 480, y: 276, w: 180, h: 62, title: "transport/protocol.py", lines: ["NDJSON"], tone: C.transport },
    domain: { x: 700, y: 96, w: 160, h: 62, title: "domain/engine.py", lines: ["build_quote"], tone: C.domain },
    catalog: { x: 700, y: 186, w: 160, h: 62, title: "domain/catalog.py", lines: ["價目與折扣"], tone: C.domain },
    storage: { x: 700, y: 276, w: 160, h: 62, title: "storage/database.py", lines: ["SQLite"], tone: C.storage },
    cli: { x: 40, y: 380, w: 180, h: 62, title: "cli.py", lines: ["server / client 入口"], tone: C.neutral },
  };

  Object.values(nodes).forEach((node) => (body += box(node)));

  const link = (a, b, route, opts = {}) => {
    const from = nodes[a];
    const to = nodes[b];
    body += wire(route ? route(from, to) : [[from.x + from.w, from.y + from.h / 2], [to.x, to.y + to.h / 2]], opts);
  };

  link("desktop", "bridge", (f, t) => [[f.x + f.w, f.y + 20], [t.x, t.y + 14]]);
  link("preview", "bridge", (f, t) => [[f.x + f.w, f.y + 20], [t.x, t.y + 32]]);
  link("pages", "bridge", (f, t) => [[f.x + f.w, f.y + 20], [t.x, t.y + 50]]);
  link("bridge", "server", (f, t) => [[f.x + f.w, f.y + 16], [t.x, t.y + 20]]);
  link("bridge", "client", (f, t) => [[f.x + f.w, f.y + 46], [t.x, t.y + 20]]);
  link("server", "protocol", (f, t) => [[f.x + 20, f.y + f.h], [450, 158], [450, 300], [t.x, t.y + 24]], { color: C.transport.stroke });
  link("client", "protocol", (f, t) => [[f.x + 20, f.y + f.h], [t.x + 20, t.y]], { color: C.transport.stroke });
  link("server", "domain", (f, t) => [[f.x + f.w, f.y + 18], [t.x, t.y + 18]], { color: C.domain.stroke });
  link("catalog", "domain", (f, t) => [[t.x + 40, t.y + t.h], [f.x + 40, f.y]], { color: C.domain.stroke, dash: "4 3" });
  link("server", "storage", (f, t) => [[f.x + f.w, f.y + 50], [690, 140], [690, 306], [t.x, t.y + 30]], { color: C.storage.stroke });
  link("cli", "client", (f, t) => [[f.x + f.w, f.y + 34], [452, 414], [452, 228], [t.x, t.y + 24]], { color: C.neutral.stroke, dash: "4 3" });

  body += tag(222, 138, "JSON", { stroke: C.ui.stroke, fill: C.ui.stroke });
  body += tag(660, 92, "計算", { stroke: C.domain.stroke, fill: C.domain.stroke });
  body += tag(660, 350, "讀寫", { stroke: C.storage.stroke, fill: C.storage.stroke });

  body += box({ x: 260, y: 372, w: 600, h: 62, title: "tests/（222 個案例）", tone: C.neutral, lines: ["test_engine、test_database、test_protocol、test_server、test_client、test_bridge"] });
  body += text(40, 470, "bridge.py 另外直接呼叫 domain.build_quote() 做試算；伺服器收到 spec 後會再算一次，所以紀錄與畫面一定一致。", { size: 11.5, fill: MUTED });
  body += text(40, 490, "箭頭是 import 方向；虛線是執行期才發生的呼叫（CLI 透過 RoomClient 送 NDJSON）。", { size: 11.5, fill: MUTED });
  save("modules.svg", frame(width, height, "模組依賴圖", "箭頭代表 import 方向；虛線代表執行期才發生的呼叫", body));
}

// ---------------------------------------------------------------------------- 3. 類別圖
{
  const width = 930;
  const height = 700;
  let body = "";

  const cls = (x, y, w, name, stereotype, fields, methods, tone) => {
    const rows = [...fields, ...methods];
    const h = 34 + rows.length * 17 + 12;
    let svg = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${tone.fill}" stroke="${tone.stroke}" stroke-width="1.4"/>
${text(x + w / 2, y + 20, name, { size: 13, weight: 700, anchor: "middle" })}
${text(x + w / 2, y + 34, stereotype, { size: 10, anchor: "middle", fill: MUTED })}
<line x1="${x}" y1="${y + 42}" x2="${x + w}" y2="${y + 42}" stroke="${tone.stroke}" stroke-width="1" opacity="0.5"/>`;
    rows.forEach((row, index) => {
      const muted = row.startsWith("-") || row.startsWith("+");
      svg += text(x + 12, y + 58 + index * 17, row, { size: 11, fill: muted ? INK : MUTED });
    });
    return { svg, h };
  };

  const request = cls(40, 96, 250, "QuoteRequest", "dataclass（frozen）", [
    "- base: str",
    "- types: tuple[str, ...]",
    "- style / content: str",
    "- options: tuple[str, ...]",
    "- extra_areas / languages: int",
    "- host_years / domain_years: int",
    "- source_code / sensitive: bool",
    "+ to_dict() : dict",
  ], [], C.domain);

  const quote = cls(320, 96, 250, "Quote", "dataclass", [
    "- base: dict",
    "- items: list[QuoteLine]",
    "- recurring_items: list[QuoteLine]",
    "- period_months: int",
    "- warnings: list[str]",
    "+ one_time_total : int",
    "+ recurring_total : int",
    "+ first_period_total : int",
    "+ to_dict() : dict",
  ], [], C.domain);

  const lineCls = cls(600, 96, 260, "QuoteLine", "dataclass（frozen）", [
    "- name / detail: str",
    "- qty / unit_price: int",
    "- unit / note: str",
    "+ amount : int",
    "+ to_dict() : dict",
  ], [], C.domain);

  const engine = cls(40, 330, 250, "QuoteEngine", "module: domain.engine", [
    "+ parse_request(spec) : QuoteRequest",
    "+ build_quote(spec) : dict",
    "+ format_money(amount) : str",
    "- _addon_line / _quantity_line()",
  ], [], C.domain);

  const server = cls(320, 330, 280, "QuoteServer", "transport.server", [
    "- db: Database",
    "- _sessions: dict[str, ClientSession]",
    "- log_buffer: _LogBuffer",
    "+ start() : int",
    "+ stop()",
    "+ status() : dict",
    "+ recent_log(limit) : list",
    "- _dispatch(session, message)",
    "- _broadcast(payload, exclude)",
  ], [], C.transport);

  const database = cls(630, 330, 250, "Database", "storage.database", [
    "- path: Path",
    "+ get_answer(question)",
    "+ add_question(q, a, category)",
    "+ save_quote(client, spec, quote)",
    "+ recent_quotes(limit)",
    "+ log_chat / recent_chat",
    "+ stats() : dict",
  ], [], C.storage);

  const client = cls(320, 560, 280, "RoomClient", "transport.client", [
    "- sock / reader / running",
    "+ connect() : dict",
    "+ chat / ask / command / rename",
    "+ submit_quote(spec)",
    "- _read_loop() / _deliver()",
  ], [], C.transport);

  const bridge = cls(40, 540, 250, "Bridge", "ui.bridge", [
    "- db / server / client",
    "- messages: deque",
    "+ dispatch(cmd, payload) : dict",
    "+ shutdown()",
  ], [], C.ui);

  [request, quote, lineCls, engine, server, database, client, bridge].forEach((item) => (body += item.svg));

  body += wire([[290, 150], [320, 150]], { color: C.domain.stroke });
  body += wire([[570, 140], [600, 140]], { color: C.domain.stroke });
  body += tag(305, 130, "組出", { stroke: C.domain.stroke, fill: C.domain.stroke });
  body += tag(585, 132, "1..*", { stroke: C.domain.stroke, fill: C.domain.stroke });

  body += wire([[165, 330], [165, 280]], { color: C.domain.stroke, dash: "4 3" });
  body += wire([[460, 330], [460, 297]], { color: C.transport.stroke });
  body += wire([[755, 330], [755, 229]], { color: C.storage.stroke });
  body += wire([[165, 540], [165, 446]], { color: C.ui.stroke });
  body += wire([[460, 560], [460, 531]], { color: C.transport.stroke });
  body += wire([[290, 600], [320, 600]], { color: C.ui.stroke });
  body += tag(215, 532, "建立並持有", { stroke: C.ui.stroke, fill: C.ui.stroke });
  body += tag(500, 548, "聚合", { stroke: C.transport.stroke, fill: C.transport.stroke });

  save("classes.svg", frame(width, height, "核心類別圖", "領域模型的物件關係，以及伺服器／儲存／介面三個服務物件", body));
}

// ---------------------------------------------------------------------------- 4. 時序圖
{
  const width = 960;
  const height = 620;
  const lanes = [
    { x: 80, label: "客戶端頁面", sub: "chat.html / quote.html" },
    { x: 230, label: "Bridge", sub: "ui/bridge.py" },
    { x: 380, label: "RoomClient", sub: "transport/client.py" },
    { x: 540, label: "QuoteServer", sub: "transport/server.py" },
    { x: 700, label: "engine", sub: "domain/engine.py" },
    { x: 860, label: "Database", sub: "storage/database.py" },
  ];
  let body = "";
  const top = 100;
  const bottom = 560;

  lanes.forEach((lane) => {
    body += `<rect x="${lane.x - 66}" y="78" width="132" height="44" rx="8" fill="#f8fafc" stroke="${LINE}" stroke-width="1.2"/>`;
    body += text(lane.x, 96, lane.label, { size: 12, weight: 600, anchor: "middle" });
    body += text(lane.x, 112, lane.sub, { size: 9.5, anchor: "middle", fill: MUTED });
    body += `<line x1="${lane.x}" y1="122" x2="${lane.x}" y2="${bottom}" stroke="${LINE}" stroke-width="1" stroke-dasharray="4 4"/>`;
  });

  const steps = [
    { from: 0, to: 1, y: 150, label: "dispatch('quote.preview', spec)" },
    { from: 1, to: 4, y: 186, label: "build_quote(spec)（試算不落地）" },
    { from: 4, to: 1, y: 218, label: "quote dict（含 warnings）", back: true },
    { from: 0, to: 1, y: 286, label: "dispatch('quote.submit', spec)" },
    { from: 1, to: 2, y: 318, label: "RoomClient.submit_quote(spec)" },
    { from: 2, to: 3, y: 350, label: "NDJSON：{type:'quote', spec}" },
    { from: 3, to: 4, y: 382, label: "build_quote(spec)（伺服器重算）" },
    { from: 3, to: 5, y: 414, label: "save_quote(client, spec, quote)" },
    { from: 3, to: 3, y: 452, label: "broadcast({type:'quote', quote_id})", self: true },
  ];

  steps.forEach((step) => {
    if (step.self) {
      const x = lanes[step.from].x;
      body += wire([[x, step.y], [x + 54, step.y], [x + 54, step.y + 22], [x + 4, step.y + 22]], { color: C.transport.stroke });
      body += text(x + 62, step.y + 4, step.label, { size: 10.5, fill: MUTED });
      return;
    }
    const x1 = lanes[step.from].x;
    const x2 = lanes[step.to].x;
    body += wire([[x1, step.y], [x2, step.y]], { color: C.transport.stroke });
    body += text((x1 + x2) / 2, step.y - 7, step.label, { size: 10.5, anchor: "middle", fill: MUTED, halo: true });
  });

  body += `<rect x="${lanes[5].x - 10}" y="420" width="20" height="24" fill="${C.storage.stroke}" opacity="0.75"/>`;
  body += text(40, 596, "前端只送 spec、不碰金額；預覽與正式送出都走同一支 build_quote()，所以畫面與紀錄不會不一致。", { size: 11.5, fill: MUTED });

  save("sequence.svg", frame(width, height, "報價時序圖", "從頁面按下「送出」到 SQLite 落地與廣播的完整流程", body));
}

// ---------------------------------------------------------------------------- 5. 計算流程
{
  const width = 920;
  const height = 640;
  let body = "";

  body += box({ x: 350, y: 82, w: 220, h: 52, title: "spec（JSON）", tone: C.neutral, lines: [] });
  body += box({ x: 330, y: 162, w: 260, h: 66, title: "parse_request()", tone: C.domain, lines: ["型別、範圍、未知代碼", "一次性收集所有問題"] });
  body += `<polygon points="460,258 600,300 460,342 320,300" fill="#fff7ed" stroke="${C.domain.stroke}" stroke-width="1.4"/>`;
  body += text(460, 296, "合法？", { size: 12, weight: 600, anchor: "middle" });
  body += box({ x: 70, y: 274, w: 190, h: 52, title: "raise QuoteError", tone: C.neutral, lines: ["problems: list[str]"] });
  body += box({ x: 330, y: 376, w: 260, h: 60, title: "solo 方案？", tone: C.domain, lines: ["UI/UX、重構、咨詢"] });
  body += box({ x: 640, y: 376, w: 220, h: 60, title: "單項報價", tone: C.domain, lines: ["只有一行、沒有經常性費用"] });
  body += box({ x: 60, y: 470, w: 190, h: 64, title: "逐項計價", tone: C.domain, lines: ["方案、類型、風格", "內容、加購、數量"] });
  body += box({ x: 280, y: 470, w: 180, h: 64, title: "套折扣", tone: C.domain, lines: ["std：95 折", "adv：75 折"] });
  body += box({ x: 490, y: 470, w: 180, h: 64, title: "經常性費用", tone: C.domain, lines: ["主機、維護、網域", "贈送年數扣抵"] });
  body += box({ x: 700, y: 470, w: 170, h: 64, title: "警告彙整", tone: C.domain, lines: ["估算／起價", "翻譯費、源代碼"] });
  body += box({ x: 350, y: 566, w: 250, h: 50, title: "Quote.to_dict()", tone: C.neutral });

  body += wire([[460, 134], [460, 162]], { color: C.domain.stroke });
  body += wire([[460, 228], [460, 258]], { color: C.domain.stroke });
  body += wire([[320, 300], [260, 300]], { color: "#b42318" });
  body += text(288, 292, "否", { size: 11, fill: "#b42318" });
  body += wire([[460, 342], [460, 376]], { color: C.domain.stroke });
  body += text(470, 366, "是", { size: 11, fill: MUTED });
  body += wire([[590, 402], [640, 402]], { color: C.domain.stroke });
  body += text(612, 394, "是", { size: 11, fill: MUTED });
  body += wire([[460, 436], [460, 452], [155, 452], [155, 470]], { color: C.domain.stroke });
  body += text(468, 448, "否", { size: 11, fill: MUTED });
  body += wire([[250, 502], [280, 502]], { color: C.domain.stroke });
  body += wire([[460, 502], [490, 502]], { color: C.domain.stroke });
  body += wire([[670, 502], [700, 502]], { color: C.domain.stroke });
  body += wire([[785, 534], [785, 556], [475, 556], [475, 566]], { color: C.domain.stroke });
  body += wire([[860, 406], [898, 406], [898, 600], [600, 600]], { color: C.domain.stroke, dash: "4 3" });

  body += text(40, 620, "數量型加購統一換算成「單價 × 數量」的 QuoteLine；折扣只在 catalog 標了 std / adv 的項目生效，", { size: 11.5, fill: MUTED });

  save("flow.svg", frame(width, height, "報價計算流程", "同一個 build_quote() 同時服務預覽、送出與測試", body));
}

// ---------------------------------------------------------------------------- 6. 連線狀態機
{
  const width = 860;
  const height = 420;
  let body = "";

  const dot = (x, y, label, tone) => {
    body += `<circle cx="${x}" cy="${y}" r="42" fill="${tone.fill}" stroke="${tone.stroke}" stroke-width="1.6"/>`;
    body += text(x, y + 4, label, { size: 12, anchor: "middle", weight: 600 });
  };

  dot(120, 180, "未連線", C.neutral);
  dot(340, 180, "連線中", { fill: "#fff7ed", stroke: "#c2410c" });
  dot(560, 180, "已連線", { fill: "#ecfdf5", stroke: "#0f766e" });
  dot(760, 300, "已離線", { fill: "#fef2f2", stroke: "#b42318" });

  body += wire([[162, 180], [296, 180]], { color: C.transport.stroke });
  body += text(229, 172, "connect()", { size: 11, anchor: "middle", fill: MUTED, halo: true });
  body += wire([[382, 180], [516, 180]], { color: C.transport.stroke });
  body += text(449, 172, "welcome", { size: 11, anchor: "middle", fill: MUTED, halo: true });
  body += wire([[520, 196], [340, 292], [150, 292], [124, 222]], { color: "#b42318", dash: "4 3" });
  body += text(320, 288, "OSError（連不上）", { size: 11, fill: "#b42318", halo: true });
  body += wire([[560, 222], [740, 270]], { color: "#b42318" });
  body += text(660, 236, "close() / EOF / 協定錯誤", { size: 11, fill: "#b42318", halo: true });
  body += wire([[800, 300], [800, 340], [340, 340], [340, 214]], { color: C.transport.stroke, dash: "4 3" });
  body += text(560, 334, "重新連線（按「連線」）", { size: 11, fill: MUTED, halo: true });

  body += text(40, 386, "狀態全部存放在 RoomClient；頁面換頁或關掉瀏覽器都不影響連線，只有按下「離線」才會送 leave。", { size: 11.5, fill: MUTED });

  save("state.svg", frame(width, height, "連線狀態機", "RoomClient 的生命週期與觸發事件", body));
}

// ---------------------------------------------------------------------------- 7. ER
{
  const width = 900;
  const height = 470;
  let body = "";

  const table = (x, y, w, name, columns) => {
    const h = 40 + columns.length * 20 + 8;
    let svg = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${C.storage.fill}" stroke="${C.storage.stroke}" stroke-width="1.4"/>`;
    svg += `<rect x="${x}" y="${y}" width="${w}" height="30" rx="8" fill="${C.storage.stroke}" opacity="0.12"/>`;
    svg += text(x + 12, y + 20, name, { size: 13, weight: 700 });
    columns.forEach((column, index) => {
      svg += text(x + 12, y + 48 + index * 20, column, { size: 11, fill: MUTED });
    });
    return svg;
  };

  body += table(50, 100, 240, "qa", [
    "id INTEGER PK",
    "question TEXT",
    "question_key TEXT UNIQUE",
    "answer TEXT",
    "category TEXT",
    "query_count INTEGER",
    "created_at TEXT",
  ]);
  body += table(330, 100, 240, "quotes", [
    "id INTEGER PK",
    "created_at TEXT",
    "client TEXT",
    "spec_json TEXT",
    "total INTEGER",
    "quote_json TEXT",
  ]);
  body += table(610, 100, 240, "chat", [
    "id INTEGER PK",
    "created_at TEXT",
    "client TEXT",
    "text TEXT",
  ]);

  body += box({ x: 50, y: 330, w: 360, h: 70, title: "關聯方式", tone: C.neutral, lines: ["報價與討論以「客戶名稱 + 時間」關聯", "不建外鍵，寫入時就已含廣播者名稱"] });
  body += text(50, 430, "三張表都只由 Database 存取；WAL 模式讓 TCP 伺服器與 UI 可以同時讀寫同一個檔案。", { size: 11.5, fill: MUTED });

  save("er.svg", frame(width, height, "資料庫結構（ER）", "SQLite 三張表：問答知識庫、報價紀錄、討論紀錄", body));
}

// ---------------------------------------------------------------------------- 8. 部署與執行
{
  const width = 930;
  const height = 520;
  let body = "";

  body += `<rect x="30" y="86" width="470" height="300" rx="14" fill="#f8fafc" stroke="${LINE}" stroke-width="1.4" stroke-dasharray="6 4"/>`;
  body += text(50, 110, "桌面介面行程（python -m quotesys desktop）", { size: 12.5, weight: 600 });

  body += box({ x: 52, y: 130, w: 132, h: 96, title: "視窗 1：主控台", tone: C.ui, lines: ["啟動／停止伺服器", "線上名單、日誌", "問答與報價紀錄"] });
  body += box({ x: 198, y: 130, w: 132, h: 96, title: "視窗 2：客戶 A", tone: C.ui, lines: ["討論室／報價試算", "自己的 Bridge", "自己的 RoomClient"] });
  body += box({ x: 344, y: 130, w: 132, h: 96, title: "視窗 3：客戶 B", tone: C.ui, lines: ["討論室／報價試算", "自己的 Bridge", "自己的 RoomClient"] });
  body += box({ x: 52, y: 250, w: 424, h: 104, title: "QuoteServer + 共用資料庫（同一個 Python 行程）", tone: C.transport, lines: ["啟動時自動啟動伺服器，兩個客戶端 Bridge 附加其上", "Bridge.dispatch 處理前端指令；各自持有 RoomClient", "內嵌 TCP Server（每連線一條執行緒）與 SQLite"] });

  body += box({ x: 600, y: 130, w: 280, h: 96, title: "其他客戶端", tone: C.neutral, lines: ["python -m quotesys client", "或另一台電腦的桌面介面"] });
  body += box({ x: 600, y: 262, w: 280, h: 72, title: "SQLite：data/qa.db", tone: C.storage, lines: ["qa / quotes / chat", "WAL + busy_timeout 5000ms"] });
  body += box({ x: 600, y: 366, w: 280, h: 60, title: "server.log", tone: C.neutral, lines: ["logging.FileHandler（UTF-8）"] });

  body += wire([[562, 178], [600, 178]], { color: C.transport.stroke });
  body += text(580, 170, "TCP", { size: 11, anchor: "middle", fill: MUTED, halo: true });
  body += wire([[476, 300], [600, 300]], { color: C.storage.stroke });
  body += text(537, 292, "SQL", { size: 11, anchor: "middle", fill: MUTED, halo: true });
  body += wire([[476, 330], [560, 330], [560, 396], [600, 396]], { color: C.neutral.stroke });
  body += wire([[118, 226], [118, 250]], { color: C.ui.stroke });
  body += wire([[264, 226], [264, 250]], { color: C.ui.stroke });
  body += wire([[410, 226], [410, 250]], { color: C.ui.stroke });

  body += text(40, 430, "三個視窗共用一個行程：換頁（討論室 ↔ 報價試算）不會斷線；客戶 A 送出的訊息與報價會立刻出現在客戶 B 與主控台。", { size: 11.5, fill: MUTED });
  body += text(40, 450, "主控台 Bridge 擁有伺服器與資料庫，兩個客戶端 Bridge 共用它們、各自持有 RoomClient；也可用 preview 在瀏覽器開同一組頁面。", { size: 11.5, fill: MUTED });

  save("deployment.svg", frame(width, height, "執行時架構", "三個 webui2 視窗（主控台＋兩個客戶端）、一個內嵌 TCP 伺服器、一個 SQLite 檔", body));
}
