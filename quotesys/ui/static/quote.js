/* 報價試算：所有金額都由 Python 的 domain.engine 計算，前端只送 spec。 */
const state = { catalog: null, quote: null, plan: "std", connected: false };

function priceLabel(item) {
  if (!item.price) return "免費";
  return money(item.price) + (item.note ? `・${item.note}` : "");
}

function buildPlans() {
  const box = $("plans");
  box.innerHTML = state.catalog.plans
    .map(
      (plan) => `<label>
        <input type="radio" name="plan" value="${plan.code}" ${plan.code === state.plan ? "checked" : ""}>
        <span><strong>${esc(plan.name)}</strong> · ${money(plan.price)}</span>
      </label>`
    )
    .join("");
  box.querySelectorAll("input[name=plan]").forEach((input) =>
    input.addEventListener("change", () => {
      state.plan = input.value;
      const plan = state.catalog.plans.find((item) => item.code === state.plan);
      $("host_years").value = plan.min_host_years;
      applyPlanMode();
      preview();
    })
  );
  applyPlanMode();
}

function applyPlanMode() {
  const plan = state.catalog.plans.find((item) => item.code === state.plan);
  const solo = !!plan.solo;
  $("detail-card").querySelectorAll("input, select").forEach((input) => {
    if (input.name === "plan") return;
    input.disabled = solo;
    if (solo && input.type === "checkbox") input.checked = false;
  });
  $("btn-submit").disabled = solo;
  $("detail-card").style.opacity = solo ? .55 : 1;
}

function buildTypes() {
  $("types").innerHTML = state.catalog.site_types
    .map(
      (item) => `<label>
        <input type="checkbox" value="${item.code}" ${item.code === "personal" ? "checked" : ""}>
        <span>${esc(item.name)}</span>
        <span class="hint" style="margin-left:auto">${esc(priceLabel(item))}</span>
      </label>`
    )
    .join("");
}

function buildOptions() {
  $("options").innerHTML = state.catalog.addons
    .map(
      (item) => `<label>
        <input type="checkbox" value="${item.code}">
        <span>${esc(item.name)}</span>
        <span class="hint" style="margin-left:auto">${esc(priceLabel(item))}</span>
      </label>`
    )
    .join("");
}

function buildSelects() {
  $("style").innerHTML = state.catalog.styles
    .map((item) => `<option value="${item.code}">${esc(item.name)}${item.price ? "（+" + money(item.price) + "）" : ""}</option>`)
    .join("");
  $("style").value = "tech";
  $("content").innerHTML = state.catalog.content_levels
    .map((item) => `<option value="${item.code}">${esc(item.name)}${item.price ? "（起 " + money(item.price) + "）" : ""}</option>`)
    .join("");
}

function checkedValues(selector) {
  return [...document.querySelectorAll(selector)]
    .filter((input) => input.checked)
    .map((input) => input.value);
}

function buildSpec() {
  const spec = { base: state.plan };
  const plan = state.catalog.plans.find((item) => item.code === state.plan);
  if (plan.solo) return spec;
  return {
    ...spec,
    types: checkedValues("#types input"),
    style: $("style").value,
    content: $("content").value,
    options: checkedValues("#options input"),
    extra_areas: Number($("extra_areas").value) || 0,
    languages: Number($("languages").value) || 1,
    host_years: Number($("host_years").value) || 0,
    domain_years: Number($("domain_years").value) || 0,
    extra_pre_changes: Number($("extra_pre_changes").value) || 0,
    extra_post_changes: Number($("extra_post_changes").value) || 0,
    source_code: $("source_code").checked,
    sensitive: $("sensitive").checked,
  };
}

function renderQuote(quote) {
  const items = quote.items
    .map(
      (item) => `<tr>
        <td>${esc(item.name)}${item.note ? `<div class="hint">${esc(item.note)}</div>` : ""}</td>
        <td class="num">${item.qty}${esc(item.unit || "")}</td>
        <td class="num">${money(item.unit_price)}</td>
        <td class="num">${money(item.amount)}</td>
      </tr>`
    )
    .join("");
  const recurring = quote.recurring_items
    .map(
      (item) => `<tr><td>${esc(item.name)}${item.note ? `<div class="hint">${esc(item.note)}</div>` : ""}</td>
        <td class="num">${item.qty}${esc(item.unit || "")}</td>
        <td class="num">${money(item.amount)}</td></tr>`
    )
    .join("");
  $("preview").innerHTML = `
    <div class="quote-sheet">
      <div class="head">
        <strong>${esc(quote.base.name)}</strong>
        <div class="hint">${esc(quote.currency)}・一次性 ${money(quote.one_time_total)}・首期 ${money(quote.first_period_total)}</div>
      </div>
      <div class="body">
        <table>
          <thead><tr><th>項目</th><th class="num">數量</th><th class="num">單價</th><th class="num">小計</th></tr></thead>
          <tbody>${items}</tbody>
          <tfoot><tr><td colspan="3">一次性小計</td><td class="num">${money(quote.one_time_total)}</td></tr></tfoot>
        </table>
        ${recurring ? `<h2 style="margin-top:16px">經常性費用（首期）</h2>
        <table><thead><tr><th>項目</th><th class="num">數量</th><th class="num">小計</th></tr></thead>
        <tbody>${recurring}</tbody>
        <tfoot><tr><td colspan="2">首期總額</td><td class="num total">${money(quote.first_period_total)}</td></tr></tfoot></table>` : ""}
        ${(quote.warnings || []).map((w) => `<p class="hint">※ ${esc(w)}</p>`).join("")}
      </div>
    </div>`;
}

async function preview() {
  const res = await API.call("quote.preview", { spec: buildSpec() });
  if (!res.ok) {
    $("preview").classList.remove("hint");
    $("preview").innerHTML = `<p class="hint">${esc((res.problems || [res.error]).join("・"))}</p>`;
    state.quote = null;
    return;
  }
  state.quote = res.quote;
  renderQuote(res.quote);
}

async function submit() {
  const res = await API.call("quote.submit", { spec: buildSpec() });
  if (res.ok) {
    toast(res.message);
    loadHistory();
  } else {
    toast((res.problems || [res.error]).join("・"), true);
  }
}

async function loadHistory() {
  const res = await API.call("quote.history", { limit: 6 });
  if (!res.ok) return;
  if (!res.quotes.length) {
    $("history").textContent = "還沒有報價單。";
    return;
  }
  $("history").innerHTML = res.quotes
    .map(
      (quote) => `<div class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line)">
        <div><strong>#${quote.quote_id}</strong> <span class="hint">${esc(quote.client || "")}</span>
          <div class="hint">${esc(String(quote.created_at).replace("T", " ").slice(0, 16))}</div></div>
        <div class="mono">${money(quote.first_period_total)}</div>
      </div>`
    )
    .join("");
}

async function refreshConn() {
  const res = await API.call("client.status");
  if (!res.ok) return;
  state.connected = !!res.client.connected;
  $("conn").className = "badge " + (state.connected ? "on" : "off");
  $("conn-text").textContent = state.connected ? `已連線：${res.client.name}` : "未連線";
  document.title = state.connected ? `報價試算｜${res.client.name}` : "報價試算｜網頁報價協作系統";
}

async function boot() {
  const res = await API.call("quote.catalog");
  if (!res.ok) {
    $("source").textContent = res.error;
    return;
  }
  state.catalog = res.catalog;
  $("source").textContent = `${res.catalog.source}（${res.catalog.fetched_at} 抓取，${res.catalog.currency}）`;
  buildPlans();
  buildTypes();
  buildOptions();
  buildSelects();
  await refreshConn();
  await preview();
  await loadHistory();
}

$("layout").addEventListener("input", () => {
  clearTimeout(state.timer);
  state.timer = setTimeout(preview, 220);
});
$("btn-submit").addEventListener("click", submit);

boot();
setInterval(refreshConn, 2000);
