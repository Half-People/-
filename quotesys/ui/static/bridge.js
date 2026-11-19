/* 前端與 Python 的唯一通道。
   - webui2 視窗：呼叫 Python 綁定的 `api`。
   - 一般瀏覽器／預覽：POST /api（同一支 dispatch）。
   兩邊回傳格式相同，所以前端程式碼完全不用改。 */
const API = {
  async call(cmd, payload = {}) {
    const body = JSON.stringify({ cmd, payload });
    if (window.webui && typeof window.webui.call === "function") {
      const raw = await window.webui.call("api", body);
      return JSON.parse(raw);
    }
    const res = await fetch("/api", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
    });
    if (!res.ok) return { ok: false, error: `HTTP ${res.status}` };
    return res.json();
  },
};

function $(id) {
  return document.getElementById(id);
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[ch]);
}

function money(amount) {
  return "NT$ " + Number(amount || 0).toLocaleString("en-US");
}

function hhmm(ts) {
  return ts ? String(ts).slice(11, 16) : "";
}

function toast(message, bad = false) {
  let box = $("toast");
  if (!box) {
    box = document.createElement("div");
    box.id = "toast";
    document.body.appendChild(box);
  }
  const item = document.createElement("div");
  item.className = bad ? "bad" : "";
  item.textContent = message;
  box.appendChild(item);
  setTimeout(() => item.remove(), 3200);
}

/* 分頁切換：只切 DOM，不重新載入頁面。 */
function initTabs(onChange) {
  const buttons = [...document.querySelectorAll(".tabs button")];
  const show = (name) => {
    buttons.forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === name));
    document.querySelectorAll("[data-panel]").forEach((panel) => {
      panel.classList.toggle("hidden", panel.dataset.panel !== name);
    });
    if (onChange) onChange(name);
  };
  buttons.forEach((btn) => btn.addEventListener("click", () => show(btn.dataset.tab)));
  if (buttons.length) show(buttons[0].dataset.tab);
  return show;
}

/* 表格沒有資料時顯示一行提示。 */
function emptyRow(colspan, text = "目前沒有資料") {
  return `<tr><td colspan="${colspan}" class="hint">${esc(text)}</td></tr>`;
}
