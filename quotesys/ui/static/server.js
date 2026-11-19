/* 伺服器主控台：輪詢 server.* 指令把狀態畫出來。 */
const state = { running: false, questions: [], quotes: [] };

function setState(status) {
  state.running = !!status.running;
  const badge = $("state");
  badge.className = "badge " + (state.running ? "on" : "off");
  $("state-text").textContent = state.running ? "執行中" : "已停止";
  $("btn-start").disabled = state.running;
  $("btn-stop").disabled = !state.running;
  if (status.port) $("port").value = status.port;

  const stats = status.stats || {};
  $("s-online").textContent = status.online ?? 0;
  $("s-questions").textContent = stats.question_count ?? 0;
  $("s-quotes").textContent = stats.quote_count ?? 0;
  $("s-chat").textContent = stats.chat_count ?? 0;

  $("e-address").textContent = `${status.host}:${status.port}`;
  $("e-started").textContent = status.started_at ? status.started_at.replace("T", " ") : "—";
  $("e-source").textContent = `${status.price_source}（${status.price_fetched_at}）`;
  $("e-db").textContent = status.db_path || "—";
  $("protocol").textContent = status.protocol || "NDJSON/1.0";

  const top = stats.top || [];
  $("e-top").textContent = top.length ? `${top[0].question}（${top[0].count} 次）` : "尚無查詢紀錄";

  $("sessions").innerHTML = status.sessions.length
    ? status.sessions.map((s) => `<tr><td>${esc(s.name)}</td><td class="mono">${esc(s.address)}</td><td>${esc(s.connected_at.replace("T", " "))}</td></tr>`).join("")
    : emptyRow(3, "目前沒有人連線");

  renderLog(status.recent);
}

async function renderLog() {
  const res = await API.call("server.log", { limit: 120 });
  if (!res.ok) return;
  const box = $("log");
  const atBottom = box.scrollTop + box.clientHeight >= box.scrollHeight - 24;
  box.innerHTML = res.lines
    .map((line) => {
      const cls = line.level === "WARNING" ? "warn" : line.level === "ERROR" ? "error" : "";
      return `<span class="${cls}">${esc(line.ts.slice(11, 19))}  ${esc(line.text)}</span>`;
    })
    .join("\n");
  if (atBottom) box.scrollTop = box.scrollHeight;
}

async function refreshStatus() {
  const res = await API.call("server.status");
  if (res.ok) setState(res.status);
}

async function loadQuestions() {
  const res = await API.call("server.questions");
  if (!res.ok) return;
  state.questions = res.questions;
  $("qa-list").innerHTML = res.questions.length
    ? res.questions
        .map(
          (q) => `<tr>
            <td>${esc(q.question)}<div class="hint">${esc(q.category)}</div></td>
            <td class="num">${q.query_count}</td>
            <td class="num"><button class="danger" data-del="${q.id}">刪除</button></td>
          </tr>`
        )
        .join("")
    : emptyRow(3);
  document.querySelectorAll("[data-del]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const res = await API.call("server.delete_question", { id: Number(btn.dataset.del) });
      if (res.ok) {
        toast("已刪除");
        loadQuestions();
      } else toast(res.error, true);
    })
  );
}

async function loadQuotes() {
  const res = await API.call("server.quotes", { limit: 25 });
  if (!res.ok) return;
  state.quotes = res.quotes;
  $("quote-list").innerHTML = res.quotes.length
    ? res.quotes
        .map(
          (q) => `<tr data-quote="${q.id}" style="cursor:pointer">
            <td class="num mono">#${q.id}</td><td>${esc(q.client)}</td>
            <td>${esc(q.created_at.replace("T", " ").slice(0, 16))}</td>
            <td class="num">${money(q.total)}</td>
          </tr>`
        )
        .join("")
    : emptyRow(4, "還沒有報價單");
  document.querySelectorAll("[data-quote]").forEach((row) =>
    row.addEventListener("click", () => showQuote(Number(row.dataset.quote)))
  );
  if (res.quotes.length) showQuote(res.quotes[0].id);
}

async function showQuote(id) {
  const res = await API.call("server.quote", { id });
  if (!res.ok) {
    $("quote-detail").textContent = res.error;
    return;
  }
  const quote = res.quote;
  const oneTime = quote.items
    .map(
      (item) => `<tr><td>${esc(item.name)}${item.note ? `<div class="hint">${esc(item.note)}</div>` : ""}</td>
        <td class="num">${item.qty}</td><td class="num">${money(item.unit_price)}</td>
        <td class="num">${money(item.amount)}</td></tr>`
    )
    .join("");
  const recurring = quote.recurring_items
    .map(
      (item) => `<tr><td>${esc(item.name)}${item.note ? `<div class="hint">${esc(item.note)}</div>` : ""}</td>
        <td class="num">${item.qty}</td><td class="num">${money(item.amount)}</td></tr>`
    )
    .join("");
  $("quote-detail").innerHTML = `
    <div class="quote-sheet">
      <div class="head">
        <strong>報價單 #${quote.quote_id}</strong>
        <div class="hint">${esc(quote.client || "")}・${esc(String(quote.created_at).replace("T", " ").slice(0, 16))}・${esc(quote.base.name)}</div>
      </div>
      <div class="body">
        <table>
          <thead><tr><th>項目</th><th class="num">數量</th><th class="num">單價</th><th class="num">小計</th></tr></thead>
          <tbody>${oneTime}</tbody>
          <tfoot><tr><td colspan="3">一次性小計</td><td class="num">${money(quote.one_time_total)}</td></tr></tfoot>
        </table>
        <h2 style="margin-top:16px">經常性費用（首期）</h2>
        <table>
          <thead><tr><th>項目</th><th class="num">數量</th><th class="num">小計</th></tr></thead>
          <tbody>${recurring}</tbody>
          <tfoot><tr><td colspan="2">首期總額</td><td class="num total">${money(quote.first_period_total)}</td></tr></tfoot>
        </table>
        ${quote.warnings.map((w) => `<p class="hint">※ ${esc(w)}</p>`).join("")}
      </div>
    </div>`;
}

async function loadChat() {
  const res = await API.call("server.chat", { limit: 80 });
  if (!res.ok) return;
  $("chat-log").innerHTML = res.chat.length
    ? res.chat
        .map(
          (m) => `<div class="msg"><div class="who">${esc(m.client)}・${esc(String(m.created_at).replace("T", " ").slice(5, 16))}</div>
            <div class="body">${esc(m.text)}</div></div>`
        )
        .join("")
    : `<p class="hint">還沒有討論訊息。</p>`;
  const box = $("chat-log");
  box.scrollTop = box.scrollHeight;
}

function bindActions() {
  $("btn-start").addEventListener("click", async () => {
    const res = await API.call("server.start", { port: Number($("port").value) || 1060 });
    toast(res.ok ? res.message : res.error, !res.ok);
    if (res.ok) setState(res.status);
  });
  $("btn-stop").addEventListener("click", async () => {
    const res = await API.call("server.stop");
    toast(res.ok ? res.message : res.error, !res.ok);
    if (res.ok) setState(res.status);
  });
  $("btn-qa-add").addEventListener("click", async () => {
    const res = await API.call("server.add_question", {
      question: $("qa-question").value,
      answer: $("qa-answer").value,
      category: $("qa-category").value,
    });
    if (res.ok) {
      toast("已儲存");
      $("qa-question").value = "";
      $("qa-answer").value = "";
      loadQuestions();
      refreshStatus();
    } else toast(res.error, true);
  });
  $("btn-quotes-refresh").addEventListener("click", () => {
    loadQuotes();
    loadChat();
  });
}

initTabs((name) => {
  if (name === "qa") loadQuestions();
  if (name === "quotes") loadQuotes();
  if (name === "chat") loadChat();
});

bindActions();
refreshStatus().then(renderLog);
setInterval(refreshStatus, 1500);
