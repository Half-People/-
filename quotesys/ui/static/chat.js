/* 討論室：訊息快取在 Python 端，前端只負責從 lastSeq 之後拉新訊息。 */
const state = {
  lastSeq: 0,
  connected: false,
  me: "訪客",
  rendered: 0,
  mode: "chat",
  questions: [],
  prefilled: false,
};

function applyClient(client) {
  state.connected = !!client.connected;
  state.me = client.name || "訪客";
  if (!state.prefilled) {
    state.prefilled = true;
    if (client.host) $("host").value = client.host;
    if (client.port) $("port").value = client.port;
    if (client.name && !$("name").value) $("name").value = client.name;
  }
  $("state").className = "badge " + (state.connected ? "on" : "off");
  $("state-text").textContent = state.connected ? "已連線" : "未連線";
  $("btn-connect").disabled = state.connected;
  $("btn-disconnect").disabled = !state.connected;
  ["input", "btn-send"].forEach((id) => ($(id).disabled = !state.connected));
  $("me-name").textContent = state.me;
  $("me-id").textContent = client.client_id || "—";
  $("me-server").textContent = client.server_name || "—";
  $("room").textContent = client.server_name ? `${client.server_name}・${client.host}:${client.port}` : "—";
  if (state.connected) document.title = `討論室｜${state.me}`;
}

function bubble(html, cls = "", who = "") {
  const wrap = document.createElement("div");
  wrap.className = "msg " + cls;
  wrap.innerHTML = (who ? `<div class="who">${esc(who)}</div>` : "") + `<div class="body">${html}</div>`;
  return wrap;
}

function quoteCard(message) {
  const quote = message.quote || {};
  const rows = (quote.items || [])
    .map(
      (item) =>
        `<tr><td>${esc(item.name)}</td><td class="num">${money(item.amount)}</td></tr>`
    )
    .join("");
  return `<div class="quote-sheet">
      <div class="head">
        <strong>報價單 #${quote.quote_id ?? "-"}</strong>
        <div class="hint">${esc(message.from || "")}・${esc(quote.base?.name || "")}</div>
      </div>
      <div class="body">
        <table><tbody>${rows}</tbody></table>
        <div class="row" style="justify-content:space-between;margin-top:8px">
          <span class="hint">一次性 ${money(quote.one_time_total)}・首期 ${money(quote.first_period_total)}</span>
        </div>
      </div>
    </div>`;
}

function renderMessage(message) {
  const box = $("messages");
  if (state.rendered === 0) box.innerHTML = "";
  state.rendered += 1;
  const type = message.type;
  if (type === "welcome") {
    box.appendChild(bubble(`已連線到「${esc(message.server)}」<br>${esc(message.message)}`, "meta"));
  } else if (type === "joined") {
    box.appendChild(bubble(`你的名稱是「${esc(message.name)}」`, "meta"));
  } else if (type === "chat") {
    const mine = message.from === state.me;
    box.appendChild(bubble(esc(message.text), mine ? "mine" : "", `${esc(message.from)}・${hhmm(message.ts)}`));
  } else if (type === "system") {
    box.appendChild(bubble(esc(message.text), "sys"));
  } else if (type === "answer") {
    const who = message.from ? `${message.from}・${message.question}` : message.question;
    if (message.status === "success") {
      box.appendChild(bubble(`<strong>回答</strong><br>${esc(message.answer)}`, "sys", esc(who)));
    } else {
      const tips = (message.suggestions || [])
        .map((tip) => `<button type="button" class="qa-item" data-question="${esc(tip)}">${esc(tip)}</button>`)
        .join("");
      box.appendChild(
        bubble(`${esc(message.message)}${tips ? `<div class="suggest">${tips}</div>` : ""}`, "sys", esc(who))
      );
    }
  } else if (type === "quote") {
    box.appendChild(bubble(quoteCard(message), "mine"));
  } else if (type === "error") {
    const problems = (message.problems || []).map((p) => `・${esc(p)}`).join("<br>");
    box.appendChild(bubble(`${esc(message.message)}${problems ? "<br>" + problems : ""}`, "err"));
  } else if (type === "disconnected") {
    box.appendChild(bubble(esc(message.message || "已離線"), "meta"));
  } else if (type === "pong") {
    box.appendChild(bubble("pong", "meta"));
  }
  box.scrollTop = box.scrollHeight;
}

async function poll() {
  const res = await API.call("client.messages", { since: state.lastSeq });
  if (!res.ok) return;
  (res.messages || []).forEach(renderMessage);
  state.lastSeq = res.last_seq ?? state.lastSeq;
  applyClient(res.client || {});
  if (res.client && res.client.connected) refreshRoster();
}

async function refreshRoster() {
  const res = await API.call("server.status");
  if (!res.ok) return;
  const sessions = res.status.sessions || [];
  $("roster").innerHTML = sessions.length
    ? sessions.map((s) => `<div class="chip ${s.name === state.me ? "on" : ""}" style="margin-bottom:6px">${esc(s.name)}</div>`).join("")
    : `<p class="hint">—</p>`;
}

async function loadQuestions() {
  const res = await API.call("server.questions");
  if (!res.ok) return;
  state.questions = res.questions || [];
  $("qa-options").innerHTML = state.questions
    .map((q) => `<option value="${esc(q.question)}"></option>`)
    .join("");
  $("qa-count").textContent = state.questions.length;
  renderQuick();
}

function renderQuick() {
  const keyword = ($("qa-filter").value || "").trim().toLowerCase();
  const rows = state.questions.filter(
    (q) => !keyword || `${q.question} ${q.answer} ${q.category || ""}`.toLowerCase().includes(keyword)
  );
  const shown = rows.slice(0, 15);
  $("qa-quick").innerHTML = shown.length
    ? shown
        .map((q) => `<button type="button" class="qa-item" data-question="${esc(q.question)}" title="${esc(q.category || "")}">${esc(q.question)}</button>`)
        .join("") + (rows.length > shown.length ? `<p class="hint">還有 ${rows.length - shown.length} 題，可用上方輸入框篩選。</p>` : "")
    : `<p class="hint">找不到符合的問題</p>`;
}

function setMode(mode) {
  state.mode = mode === "ask" ? "ask" : "chat";
  document.querySelectorAll("#modes .mode").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === state.mode);
  });
  const input = $("input");
  if (state.mode === "ask") {
    input.placeholder = "輸入問題，或從右側知識庫清單點選；Enter 送出";
    input.setAttribute("list", "qa-options");
    $("btn-send").textContent = "查詢";
    loadQuestions();
  } else {
    input.placeholder = "輸入訊息，Enter 送出；!stats、!who、!history 可查系統狀態";
    input.removeAttribute("list");
    $("btn-send").textContent = "送出";
  }
}

async function connect() {
  const res = await API.call("client.connect", {
    host: $("host").value.trim(),
    port: Number($("port").value) || 1060,
    name: $("name").value.trim() || "訪客",
  });
  if (!res.ok) {
    toast(res.error, true);
    return;
  }
  toast(res.message);
  await poll();
  loadQuestions();
}

async function disconnect() {
  const res = await API.call("client.disconnect");
  toast(res.ok ? res.message : res.error, !res.ok);
  await poll();
  $("roster").innerHTML = `<p class="hint">—</p>`;
}

async function send() {
  const text = $("input").value.trim();
  if (!text) return;
  const res = await API.call("client.send", { text });
  if (res.ok) $("input").value = "";
  else toast(res.error, true);
  await poll();
}

async function ask(question, clearInput = true) {
  const text = (question ?? $("input").value).trim();
  if (!text) return;
  const res = await API.call("client.ask", { question: text });
  if (res.ok && clearInput) $("input").value = "";
  else if (!res.ok) toast(res.error, true);
  await poll();
}

function submit() {
  return state.mode === "ask" ? ask() : send();
}

async function command(name) {
  const res = await API.call("client.command", { name });
  if (!res.ok) toast(res.error, true);
  await poll();
}

$("btn-connect").addEventListener("click", connect);
$("btn-disconnect").addEventListener("click", disconnect);
$("btn-send").addEventListener("click", submit);
$("input").addEventListener("keydown", (event) => {
  if (event.key === "Enter") submit();
});
$("qa-filter").addEventListener("input", renderQuick);
document.querySelectorAll("#modes .mode").forEach((btn) =>
  btn.addEventListener("click", () => setMode(btn.dataset.mode))
);
document.querySelectorAll("[data-cmd]").forEach((btn) =>
  btn.addEventListener("click", () => command(btn.dataset.cmd))
);
/* 側欄知識庫與回答建議共用同一套點擊處理。 */
["messages", "qa-quick"].forEach((id) =>
  $(id).addEventListener("click", (event) => {
    const item = event.target.closest("[data-question]");
    if (item) ask(item.dataset.question, false);
  })
);

setMode("chat");
loadQuestions();
poll();
setInterval(poll, 800);
