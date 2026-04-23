// ===================== Utilidades =====================
function fmt(v, suffix = "", decimals = 2) {
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "number") return v.toFixed(decimals) + suffix;
  return v;
}

function escapeHtml(s) {
  if (s == null) return "";
  return String(s).replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
}

// ===================== Borrar transacciones =====================
document.querySelectorAll("[data-delete-tx]").forEach(btn => {
  btn.addEventListener("click", async () => {
    if (!confirm("¿Borrar esta transacción?")) return;
    const id = btn.getAttribute("data-delete-tx");
    const res = await fetch(`/api/transactions/${id}`, { method: "DELETE" });
    if (res.ok) location.reload();
    else alert("Error al borrar");
  });
});

// ===================== Borrar watchlist =====================
document.querySelectorAll("[data-delete-watch]").forEach(btn => {
  btn.addEventListener("click", async () => {
    if (!confirm("¿Quitar de la watchlist?")) return;
    const id = btn.getAttribute("data-delete-watch");
    const res = await fetch(`/api/watchlist/${id}`, { method: "DELETE" });
    if (res.ok) location.reload();
  });
});

// ===================== Analyzer =====================
const analyzeBtn = document.getElementById("analyze-btn");
if (analyzeBtn) {
  const tickerInput = document.getElementById("ticker-input");
  const strategySelect = document.getElementById("strategy-select");
  const resultDiv = document.getElementById("analysis-result");
  const addWatchBtn = document.getElementById("add-watch-btn");

  async function runAnalysis() {
    const ticker = tickerInput.value.trim().toUpperCase();
    if (!ticker) return;
    resultDiv.innerHTML = `<p class="muted">Analizando ${ticker}...</p>`;
    try {
      const res = await fetch(`/api/analyze/${ticker}?strategy=${strategySelect.value}`);
      const data = await res.json();
      if (!data.ok) {
        resultDiv.innerHTML = `<div class="flash flash-error">${escapeHtml(data.error || "Error")}</div>`;
        return;
      }
      renderAnalysis(data);
    } catch (e) {
      resultDiv.innerHTML = `<div class="flash flash-error">Error: ${escapeHtml(e.message)}</div>`;
    }
  }

  analyzeBtn.addEventListener("click", runAnalysis);
  tickerInput.addEventListener("keydown", e => { if (e.key === "Enter") runAnalysis(); });

  if (addWatchBtn) {
    addWatchBtn.addEventListener("click", async () => {
      const ticker = tickerInput.value.trim().toUpperCase();
      if (!ticker) { alert("Introduce un ticker"); return; }
      const fd = new FormData();
      fd.append("ticker", ticker);
      const res = await fetch("/api/watchlist", { method: "POST", body: fd });
      const data = await res.json();
      if (data.ok) alert(`${ticker} añadido a la watchlist`);
      else alert(data.error || "Error");
    });
  }

  // Si hay un ticker en la URL, ejecutar análisis automático
  if (tickerInput.value) runAnalysis();

  function renderAnalysis(data) {
    const info = data.info;
    const evals = data.evaluations;
    const f = info.fundamental || {};
    const tec = info.technical || {};
    const g = info.growth || {};

    let html = `
    <div class="analysis-card">
      <div class="company-header">
        <div class="company-title">
          <h3>${escapeHtml(info.name)} <span class="muted">(${escapeHtml(info.ticker)})</span></h3>
          <div class="sub">${escapeHtml(info.sector || "")} · ${escapeHtml(info.industry || "")} · ${escapeHtml(info.country || "")}</div>
        </div>
        <div class="company-price">
          <div class="big">${fmt(info.current_price, " " + (info.currency || ""))}</div>
          <div class="muted">Cap: ${info.market_cap ? "$" + (info.market_cap/1e9).toFixed(2) + "B" : "—"}</div>
        </div>
      </div>

      <h4>Métricas fundamentales</h4>
      <div class="metrics-grid">
        ${metric("P/E", f.pe_ratio)}
        ${metric("P/E Forward", f.forward_pe)}
        ${metric("P/B", f.pb_ratio)}
        ${metric("P/S", f.ps_ratio)}
        ${metric("PEG", f.peg_ratio)}
        ${metric("ROE", f.roe, "%")}
        ${metric("ROA", f.roa, "%")}
        ${metric("Deuda/Patr.", f.debt_to_equity)}
        ${metric("Current Ratio", f.current_ratio)}
        ${metric("Margen neto", f.profit_margin, "%")}
        ${metric("Margen oper.", f.operating_margin, "%")}
        ${metric("Dividend yield", f.dividend_yield, "%")}
        ${metric("Payout ratio", f.payout_ratio, "%")}
        ${metric("EPS", f.eps)}
      </div>

      <h4>Métricas técnicas (1 año)</h4>
      <div class="metrics-grid">
        ${metric("SMA 50", tec.sma_50)}
        ${metric("SMA 200", tec.sma_200)}
        ${metric("RSI (14)", tec.rsi)}
        ${metric("Precio vs SMA50", tec.price_vs_sma50, "%")}
        ${metric("Precio vs SMA200", tec.price_vs_sma200, "%")}
        ${metric("Tendencia", tec.trend)}
        ${metric("Volatilidad", tec.volatility, "%")}
        ${metric("Máx 52sem", tec.high_52w)}
        ${metric("Mín 52sem", tec.low_52w)}
        ${metric("% desde máx", tec.pct_from_high, "%")}
      </div>

      <h4>Crecimiento</h4>
      <div class="metrics-grid">
        ${metric("Crec. ingresos", g.revenue_growth, "%")}
        ${metric("Crec. beneficios", g.earnings_growth, "%")}
        ${metric("Crec. trim.", g.earnings_quarterly_growth, "%")}
        ${metric("CAGR ingresos", g.revenue_cagr, "%")}
      </div>

      <div class="chart-wrap">
        <canvas id="priceChart" height="100"></canvas>
      </div>

      <h4 style="margin-top:1.5rem">Evaluación según estrategia${evals.length>1?"s":""}</h4>
      ${evals.map(renderEval).join("")}

      ${info.summary ? `<h4>Descripción</h4><p class="muted">${escapeHtml(info.summary)}...</p>` : ""}
    </div>`;

    resultDiv.innerHTML = html;

    // Chart
    if (info.history && info.history.dates.length) {
      const ctx = document.getElementById("priceChart");
      new Chart(ctx, {
        type: "line",
        data: {
          labels: info.history.dates,
          datasets: [{
            label: info.ticker + " - Precio de cierre",
            data: info.history.prices,
            borderColor: "#2563eb",
            backgroundColor: "rgba(37,99,235,0.08)",
            tension: 0.1, pointRadius: 0, fill: true,
          }],
        },
        options: {
          plugins: { legend: { display: true } },
          scales: { x: { ticks: { maxTicksLimit: 10 } } },
        },
      });
    }
  }

  function metric(label, value, suffix = "") {
    return `<div class="metric">
      <div class="metric-label">${escapeHtml(label)}</div>
      <div class="metric-value">${fmt(value, suffix)}</div>
    </div>`;
  }

  function renderEval(ev) {
    if (ev.error) return `<div class="eval-row">${escapeHtml(ev.error)}</div>`;
    return `
    <div class="eval-row">
      <div class="eval-header">
        <div>
          <strong>${escapeHtml(ev.strategy_name)}</strong>
          <div class="muted" style="font-size:0.85rem">${escapeHtml(ev.strategy_description)}</div>
        </div>
        <div style="display:flex;gap:0.5rem;align-items:center">
          <span class="muted">${ev.criteria_passed}/${ev.criteria_total} criterios</span>
          <span class="score-badge ${ev.color}">${ev.score}% · ${ev.recommendation}</span>
        </div>
      </div>
      <ul class="criteria-list">
        ${ev.details.map(d => `
          <li class="${d.passed ? 'pass' : 'fail'}">
            <span>${d.passed ? '✓' : '✗'} ${escapeHtml(d.label)}</span>
            <span class="val">valor: ${fmt(d.value)}</span>
          </li>`).join("")}
      </ul>
    </div>`;
  }
}

// ===================== Screener =====================
const screenerBtn = document.getElementById("screener-btn");
if (screenerBtn) {
  screenerBtn.addEventListener("click", async () => {
    const raw = document.getElementById("screener-tickers").value;
    const strategy = document.getElementById("screener-strategy").value;
    const tickers = raw.split(/[\s,;]+/).filter(Boolean);
    if (!tickers.length) return;
    await runScreener(tickers, strategy, "screener-results");
  });
}

// ===================== Watchlist evaluate =====================
const watchEvalBtn = document.getElementById("watchlist-evaluate");
if (watchEvalBtn) {
  watchEvalBtn.addEventListener("click", async () => {
    const tickers = window.__WATCHLIST_TICKERS__ || [];
    const strategy = document.getElementById("watchlist-strategy").value;
    await runScreener(tickers, strategy, "watchlist-results");
  });
}

async function runScreener(tickers, strategy, targetId) {
  const div = document.getElementById(targetId);
  div.innerHTML = `<p class="muted">Evaluando ${tickers.length} tickers...</p>`;
  try {
    const res = await fetch("/api/screener", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tickers, strategy }),
    });
    const data = await res.json();
    if (!data.ok) { div.innerHTML = `<div class="flash flash-error">Error</div>`; return; }
    div.innerHTML = `
      <table class="tbl">
        <thead><tr>
          <th>#</th><th>Ticker</th><th>Empresa</th><th>Sector</th>
          <th>Precio</th><th>Criterios</th><th>Score</th><th>Recomendación</th>
        </tr></thead>
        <tbody>
          ${data.results.map((r, i) => {
            if (r.error) return `<tr><td>${i+1}</td><td><strong>${escapeHtml(r.ticker)}</strong></td><td colspan="6" class="muted">error: ${escapeHtml(r.error)}</td></tr>`;
            return `<tr>
              <td>${i+1}</td>
              <td><a href="/analyzer?ticker=${encodeURIComponent(r.ticker)}"><strong>${escapeHtml(r.ticker)}</strong></a></td>
              <td>${escapeHtml(r.name || "")}</td>
              <td class="muted">${escapeHtml(r.sector || "")}</td>
              <td>${fmt(r.current_price)}</td>
              <td>${r.criteria_passed}/${r.criteria_total}</td>
              <td><span class="score-badge ${r.color}">${r.score}%</span></td>
              <td><strong>${escapeHtml(r.recommendation)}</strong></td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>`;
  } catch (e) {
    div.innerHTML = `<div class="flash flash-error">${escapeHtml(e.message)}</div>`;
  }
}
