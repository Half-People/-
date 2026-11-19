// 讀 tools/metrics.json，畫成 docs/images/charts/*.svg。
// 不用任何套件，SVG 直接手寫，跑法：node tools/charts.js

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "docs", "images", "charts");
const data = JSON.parse(fs.readFileSync(path.join(__dirname, "metrics.json"), "utf8"));

const INK = "#243043";
const MUTED = "#6b7280";
const GRID = "#e5e7eb";
const COLORS = ["#3b5bdb", "#f08c00", "#0ca678"];
const FONT = "'Segoe UI','Microsoft JhengHei','Noto Sans TC',sans-serif";

fs.mkdirSync(OUT, { recursive: true });

const esc = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const money = (n) => "NT$ " + Number(n).toLocaleString("en-US");

function textWidth(text, size) {
  let total = 0;
  for (const ch of String(text)) total += ch.charCodeAt(0) > 0x2e80 ? size : size * 0.56;
  return total;
}

function text(x, y, content, opts = {}) {
  const size = opts.size || 12;
  const anchor = opts.anchor || "start";
  const weight = opts.weight || 400;
  const fill = opts.fill || INK;
  return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}" font-family="${FONT}">${esc(content)}</text>`;
}

function frame(width, height, title, subtitle, body) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
<rect width="${width}" height="${height}" fill="#ffffff"/>
${text(28, 38, title, { size: 17, weight: 700 })}
${text(28, 60, subtitle, { size: 12, fill: MUTED })}
${body}
</svg>
`;
}

function save(name, content) {
  fs.writeFileSync(path.join(OUT, name), content, "utf8");
  console.log("寫出 docs/images/charts/" + name);
}

// 橫向長條圖：label | bar | value
function horizontalBars({ title, subtitle, rows, color = COLORS[0], unit = "", width = 760, left = 190 }) {
  const rowH = 34;
  const top = 82;
  const height = top + rows.length * rowH + 26;
  const plotLeft = left;
  const plotWidth = width - left - 120;
  const max = Math.max(...rows.map((row) => row.value), 1);
  let body = "";
  rows.forEach((row, index) => {
    const y = top + index * rowH;
    const barWidth = Math.max(2, (row.value / max) * plotWidth);
    body += text(plotLeft - 12, y + 19, row.label, { anchor: "end", size: 12.5 });
    body += `<rect x="${plotLeft}" y="${y + 5}" width="${barWidth.toFixed(1)}" height="20" rx="4" fill="${color}" opacity="${0.92 - index * 0.03}"/>`;
    const label = row.text || Number(row.value).toLocaleString("en-US") + unit;
    body += text(plotLeft + barWidth + 8, y + 19, label, { size: 12, fill: MUTED });
  });
  return frame(width, height, title, subtitle, body);
}

// 分組長條圖：每個類別三個方案
function groupedBars({ title, subtitle, categories, series, width = 760, height = 360 }) {
  const left = 64;
  const right = 20;
  const top = 92;
  const bottom = 58;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const max = Math.max(...series.flatMap((s) => s.values), 1);
  const steps = 4;
  let body = "";

  for (let i = 0; i <= steps; i += 1) {
    const value = (max / steps) * i;
    const y = top + plotHeight - (value / max) * plotHeight;
    body += `<line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}" stroke="${GRID}" stroke-width="1"/>`;
    body += text(left - 8, y + 4, Math.round(value).toLocaleString("en-US"), { anchor: "end", size: 11, fill: MUTED });
  }

  const groupWidth = plotWidth / categories.length;
  const barWidth = Math.min(46, (groupWidth - 16) / series.length);
  categories.forEach((name, groupIndex) => {
    const baseX = left + groupIndex * groupWidth + groupWidth / 2 - (series.length * barWidth) / 2;
    series.forEach((serie, serieIndex) => {
      const value = serie.values[groupIndex];
      const barHeight = (value / max) * plotHeight;
      const x = baseX + serieIndex * barWidth;
      const y = top + plotHeight - barHeight;
      body += `<rect x="${x}" y="${y}" width="${barWidth - 4}" height="${barHeight}" rx="3" fill="${COLORS[serieIndex]}"/>`;
      body += text(x + (barWidth - 4) / 2, y - 5, value.toLocaleString("en-US"), { anchor: "middle", size: 10.5, fill: MUTED });
    });
    body += text(left + groupIndex * groupWidth + groupWidth / 2, top + plotHeight + 22, name, { anchor: "middle", size: 12 });
  });

  series.forEach((serie, index) => {
    const x = left + index * 120;
    body += `<rect x="${x}" y="70" width="10" height="10" rx="2" fill="${COLORS[index]}"/>`;
    body += text(x + 16, 79, serie.name, { size: 12, fill: MUTED });
  });

  return frame(width, height, title, subtitle, body);
}

// 堆疊長條：看每張報價的組成
function stackedBars({ title, subtitle, rows, segments, width = 760 }) {
  const top = 92;
  const rowH = 64;
  const left = 110;
  const plotWidth = width - left - 130;
  const height = top + rows.length * rowH + 30;
  const max = Math.max(...rows.map((row) => row.total), 1);
  let body = "";

  segments.forEach((segment, index) => {
    body += `<rect x="${left + index * 150}" y="70" width="10" height="10" rx="2" fill="${COLORS[index]}"/>`;
    body += text(left + index * 150 + 16, 79, segment, { size: 12, fill: MUTED });
  });

  rows.forEach((row, rowIndex) => {
    const y = top + rowIndex * rowH;
    body += text(left - 12, y + 24, row.label, { anchor: "end", size: 12.5 });
    let x = left;
    row.parts.forEach((part, partIndex) => {
      const partWidth = (part / max) * plotWidth;
      body += `<rect x="${x.toFixed(1)}" y="${y + 6}" width="${partWidth.toFixed(1)}" height="30" fill="${COLORS[partIndex]}" opacity="0.92"/>`;
      if (partWidth > 70) {
        body += text(x + partWidth / 2, y + 26, money(part), { anchor: "middle", size: 11, fill: "#ffffff" });
      }
      x += partWidth;
    });
    body += text(x + 10, y + 26, money(row.total), { size: 12, weight: 600, fill: MUTED });
  });

  return frame(width, height, title, subtitle, body);
}

// ---- 1. 方案基本價 ----
save(
  "plans.svg",
  horizontalBars({
    title: "各方案的基本價",
    subtitle: "官網 2026-11 的價格，單獨服務（UI/UX、重構、咨詢）不含切版",
    rows: data.plans.map((plan) => ({ label: plan.name, value: plan.price, text: money(plan.price) })),
  })
);

// ---- 2. 同一批加購在三種方案下的價格 ----
save(
  "discounts.svg",
  groupedBars({
    title: "加購項目在三種方案下的價格",
    subtitle: "標準版多數 95 折、進階版多數 75 折；基礎版沒有折扣",
    categories: ["SEO", "商品管理", "表單", "廣告投放", "多語系"],
    series: [
      { name: "基礎版", values: data.discounts.map((row) => row.basic) },
      { name: "標準版", values: data.discounts.map((row) => row.std) },
      { name: "進階版", values: data.discounts.map((row) => row.adv) },
    ],
  })
);

// ---- 3/4. 兩張示範報價的組成 ----
function quoteChart(file, quoteId, title, subtitle) {
  const quote = data.quotes[quoteId];
  const rows = quote.items
    .filter((item) => item.qty > 0)
    .map((item) => ({
      label: item.name,
      value: item.amount,
      text: money(item.amount),
    }));
  save(file, horizontalBars({ title, subtitle, rows, left: 230 }));
}

quoteChart("quote1.svg", "1", "報價單 #1：標準版企業官網", "一次性費用 " + money(data.quotes["1"].one_time_total) + "，經常性 " + money(data.quotes["1"].recurring_total));
quoteChart("quote2.svg", "2", "報價單 #2：進階版電商", "一次性費用 " + money(data.quotes["2"].one_time_total) + "，經常性 " + money(data.quotes["2"].recurring_total));

// ---- 5. 兩張報價的首期組成 ----
save(
  "compare.svg",
  stackedBars({
    title: "兩張報價的首期金額組成",
    subtitle: "首期 = 一次性 + 第一期的經常性費用（主機、維護、網域）",
    segments: ["一次性", "經常性"],
    rows: ["1", "2"].map((id) => ({
      label: "#" + id + " " + data.quotes[id].base.name,
      total: data.quotes[id].first_period_total,
      parts: [data.quotes[id].one_time_total, data.quotes[id].recurring_total],
    })),
  })
);

// ---- 6. 測試案例分布 ----
const testRows = Object.entries(data.tests).map(([name, count]) => ({
  label: name.replace("test_", "") + " 測試",
  value: count,
  text: count + " 個",
}));
const testTotal = Object.values(data.tests).reduce((sum, n) => sum + n, 0);
save(
  "tests.svg",
  horizontalBars({
    title: "測試案例分布",
    subtitle: `總共 ${testTotal} 個案例，全部用 unittest，不需要另外裝套件`,
    rows: testRows,
    color: COLORS[2],
    unit: "",
    left: 180,
  })
);

// ---- 7. 效能 ----
const perf = data.perf;
save(
  "perf.svg",
  horizontalBars({
    title: "本機效能（每次請求平均）",
    subtitle: `循序 ${perf.sequential.count} 次查詢、${perf.concurrent.clients} 條連線各 ${perf.concurrent.per_client} 次、報價 ${perf.quote.count} 次`,
    rows: [
      { label: "查詢（循序）", value: perf.sequential.ms_each, text: perf.sequential.ms_each + " ms" },
      { label: "報價（含寫入）", value: perf.quote.ms_each, text: perf.quote.ms_each + " ms" },
      { label: "查詢（20 條連線平均）", value: Math.round((1000 / perf.concurrent.per_second) * 100) / 100, text: Math.round((1000 / perf.concurrent.per_second) * 100) / 100 + " ms" },
    ],
    color: COLORS[1],
    left: 200,
  })
);

// ---- 8. 程式行數 ----
const locRows = Object.entries(data.loc)
  .sort((a, b) => b[1] - a[1])
  .map(([name, lines]) => ({ label: name, value: lines, text: lines + " 行" }));
save(
  "loc.svg",
  horizontalBars({
    title: "各檔案行數",
    subtitle: "tests 與 tools 是整個資料夾加起來；沒有算 __pycache__",
    rows: locRows,
    color: COLORS[0],
    left: 190,
  })
);
