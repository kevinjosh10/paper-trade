// NSE Virtual Paper-Trading Terminal — Frontend Logic
// STRICTLY VIRTUAL / PAPER TRADING ONLY (persisted in localStorage)

const STORAGE_KEY = "nse_paper_trade_account_v1";
const SLIPPAGE_PCT = 0.001;
const DP_CHARGE_INCL_GST = 15.34;
const MAX_ALLOC_PCT = 0.25;

let MARKET = null;
let STOCK_MAP = {};
let ACTIVE_SYMBOL = "NIFTYBEES.NS";
let ACTIVE_SIDE = "BUY";
let priceChart = null;
let backtestChart = null;
let ACCOUNT = null;

// Exact 2026 NSE Cash Equity Delivery Cost Model (matches src/costs.py)
function calcBuyCost(val) {
  const stt = 0.001 * val;
  const stamp = 0.00015 * val;
  const exch = 0.0000307 * val;
  const sebi = 0.000001 * val;
  const gst = 0.18 * (exch + sebi);
  const slippage = SLIPPAGE_PCT * val;
  return { stt, stamp, dp: 0, exchEtc: exch + sebi + gst, slippage, total: stt + stamp + exch + sebi + gst + slippage };
}

function calcSellCost(val) {
  const stt = 0.001 * val;
  const exch = 0.0000307 * val;
  const sebi = 0.000001 * val;
  const gst = 0.18 * (exch + sebi);
  const dp = val > 0 ? DP_CHARGE_INCL_GST : 0;
  const slippage = SLIPPAGE_PCT * val;
  return { stt, stamp: 0, dp, exchEtc: exch + sebi + gst, slippage, total: stt + exch + sebi + gst + dp + slippage };
}

function fmtINR(num, showSign = false) {
  const abs = Math.abs(num);
  const s = abs.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (showSign) return (num >= 0 ? "+" : "−") + "₹" + s;
  return (num < 0 ? "−" : "") + "₹" + s;
}

function fmtPct(num) {
  return (num >= 0 ? "+" : "") + num.toFixed(2) + "%";
}

function loadAccount() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch (e) {}
  return { initialCapital: 50000, cash: 50000, positions: {}, orders: [] };
}

function saveAccount() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(ACCOUNT));
}

function resetAccount(capital) {
  if (!confirm(`Reset virtual account to ${fmtINR(capital)}? All virtual positions and orders will be cleared.`)) return;
  ACCOUNT = { initialCapital: capital, cash: capital, positions: {}, orders: [] };
  saveAccount();
  renderAll();
  showFeedback(`Account reset to ${fmtINR(capital)}.`, "ok");
}

function getISTNow() {
  return new Date().toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour12: false,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function startClock() {
  const update = () => {
    const now = new Date();
    const ist = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));
    const hh = String(ist.getHours()).padStart(2, "0");
    const mm = String(ist.getMinutes()).padStart(2, "0");
    const ss = String(ist.getSeconds()).padStart(2, "0");
    document.getElementById("istClock").textContent = `${hh}:${mm}:${ss} IST`;
    const day = ist.getDay();
    const mins = ist.getHours() * 60 + ist.getMinutes();
    const isOpen = day >= 1 && day <= 5 && mins >= 555 && mins <= 930;
    const ms = document.getElementById("marketStatus");
    ms.textContent = isOpen ? "NSE Open (Simulated)" : "NSE Closed · EOD Data";
    ms.style.color = isOpen ? "var(--green)" : "var(--muted)";
  };
  update();
  setInterval(update, 1000);
}

function setupTabs() {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchTab(btn.dataset.tab);
    });
  });
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
  if (name === "backtest" && !backtestChart) renderBacktestChart();
}

function showFeedback(msg, kind) {
  const el = document.getElementById("ordFeedback");
  el.textContent = msg;
  el.className = `ord-feedback ${kind}`;
}

function clearFeedback() {
  document.getElementById("ordFeedback").className = "ord-feedback hidden";
}

function computeEquity() {
  let holdingsMV = 0;
  let totalCostBasis = 0;
  for (const [sym, p] of Object.entries(ACCOUNT.positions)) {
    const ltp = STOCK_MAP[sym] ? STOCK_MAP[sym].ltp : p.avgPrice;
    holdingsMV += ltp * p.qty;
    totalCostBasis += p.avgPrice * p.qty;
  }
  const realizedPnl = ACCOUNT.orders.reduce((s, o) => s + (o.netPnl || 0), 0);
  const totalCosts = ACCOUNT.orders.reduce((s, o) => s + (o.costs || 0), 0);
  const totalEquity = ACCOUNT.cash + holdingsMV;
  const unreal = holdingsMV - totalCostBasis;
  return { holdingsMV, totalEquity, unreal, realizedPnl, totalCosts };
}

function renderTopbarAndKpis() {
  const sig = MARKET.signal;
  document.getElementById("dataTimestamp").textContent = `Data updated: ${MARKET.updated_ist} · yfinance EOD`;
  document.getElementById("topNifty").textContent = `₹${sig.nifty_ltp.toFixed(2)}`;
  const nChg = document.getElementById("topNiftyChg");
  nChg.textContent = fmtPct(sig.nifty_6m_pct) + " (6M)";
  nChg.className = `tick-chg mono ${sig.nifty_6m_pct >= 0 ? "pos" : "neg"}`;

  document.getElementById("topGold").textContent = `₹${sig.gold_ltp.toFixed(2)}`;
  const gChg = document.getElementById("topGoldChg");
  gChg.textContent = fmtPct(sig.gold_6m_pct) + " (6M)";
  gChg.className = `tick-chg mono ${sig.gold_6m_pct >= 0 ? "pos" : "neg"}`;

  const reg = document.getElementById("topRegime");
  reg.textContent = sig.regime;
  reg.className = `pill ${sig.regime === "RISK-ON" ? "pill-green" : "pill-red"}`;
  document.getElementById("topSignal").textContent = `HOLD ${sig.dual_winner.replace(".NS", "")}`;

  const { holdingsMV, totalEquity, unreal, realizedPnl, totalCosts } = computeEquity();
  const retPct = ((totalEquity - ACCOUNT.initialCapital) / ACCOUNT.initialCapital) * 100;

  document.getElementById("kpiEquity").textContent = fmtINR(totalEquity);
  const kRet = document.getElementById("kpiReturn");
  kRet.textContent = `${fmtPct(retPct)} vs ${fmtINR(ACCOUNT.initialCapital)}`;
  kRet.className = `kpi-sub mono ${retPct >= 0 ? "pos" : "neg"}`;

  document.getElementById("kpiCash").textContent = fmtINR(ACCOUNT.cash);
  document.getElementById("kpiCashPct").textContent = `${((ACCOUNT.cash / totalEquity) * 100).toFixed(1)}% cash buffer`;

  document.getElementById("kpiHoldings").textContent = fmtINR(holdingsMV);
  const kUn = document.getElementById("kpiUnreal");
  kUn.textContent = `Unrealized: ${fmtINR(unreal, true)}`;
  kUn.className = `kpi-sub mono ${unreal >= 0 ? "pos" : "neg"}`;

  const kReal = document.getElementById("kpiRealized");
  kReal.textContent = fmtINR(realizedPnl, true);
  kReal.className = `kpi-value mono ${realizedPnl >= 0 ? "pos" : "neg"}`;
  document.getElementById("kpiCosts").textContent = `Taxes/DP/Slip: ${fmtINR(totalCosts)}`;

  document.getElementById("posCount").textContent = Object.keys(ACCOUNT.positions).length;
}

function renderWatchlist() {
  const q = document.getElementById("watchSearch").value.trim().toUpperCase();
  const container = document.getElementById("watchlist");
  container.innerHTML = "";
  const sorted = [...MARKET.stocks].sort((a, b) => (b.is_etf - a.is_etf) || (b.score - a.score));
  sorted
    .filter((s) => !q || s.symbol.includes(q) || s.sector.toUpperCase().includes(q))
    .forEach((s) => {
      const div = document.createElement("div");
      div.className = `watch-item ${s.symbol === ACTIVE_SYMBOL ? "active" : ""}`;
      div.innerHTML = `
        <div>
          <div class="watch-name">${s.name} ${s.is_etf ? '<span class="pill pill-sm pill-accent">ETF</span>' : s.qualified ? '<span class="pill pill-sm pill-green">Q</span>' : ""}</div>
          <div class="watch-sec">${s.sector}</div>
        </div>
        <div class="watch-right mono">
          <div class="watch-px">₹${s.ltp.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</div>
          <div class="watch-chg ${s.day_chg_pct >= 0 ? "pos" : "neg"}">${fmtPct(s.day_chg_pct)}</div>
        </div>`;
      div.addEventListener("click", () => selectSymbol(s.symbol));
      container.appendChild(div);
    });
}

function selectSymbol(sym) {
  if (!STOCK_MAP[sym]) return;
  ACTIVE_SYMBOL = sym;
  clearFeedback();
  renderWatchlist();
  renderChartAndTicket();
}

function renderChartAndTicket() {
  const s = STOCK_MAP[ACTIVE_SYMBOL];
  document.getElementById("chartSymbol").textContent = s.symbol;
  document.getElementById("chartSector").textContent = s.sector;
  const badge = document.getElementById("chartQualBadge");
  if (s.is_etf) {
    badge.textContent = "ETF";
    badge.className = "pill pill-sm pill-accent";
  } else if (s.qualified) {
    badge.textContent = "MOM QUALIFIED";
    badge.className = "pill pill-sm pill-green";
  } else {
    badge.textContent = "WAIT";
    badge.className = "pill pill-sm pill-amber";
  }

  document.getElementById("chartPrice").textContent = fmtINR(s.ltp);
  const dChg = document.getElementById("chartDayChg");
  dChg.textContent = `${fmtPct(s.day_chg_pct)} today`;
  dChg.className = `price-chg mono ${s.day_chg_pct >= 0 ? "pos" : "neg"}`;

  const setStat = (id, val, colorize = false) => {
    const el = document.getElementById(id);
    if (val === null || val === undefined) {
      el.textContent = "—";
      el.className = "stat-v mono";
      return;
    }
    el.textContent = typeof val === "number" ? fmtPct(val) : val;
    el.className = `stat-v mono ${colorize ? (val >= 0 ? "pos" : "neg") : ""}`;
  };
  setStat("st1m", s.ret_1m_pct, true);
  setStat("st3m", s.ret_3m_pct, true);
  setStat("st6m", s.ret_6m_pct, true);
  setStat("stRsi", s.rsi14 !== null ? String(s.rsi14) : "—");
  setStat("stVol", s.ann_vol_pct !== null ? `${s.ann_vol_pct}%` : "—");
  setStat("stScore", s.score.toFixed(2), true);

  // Price chart
  const ctx = document.getElementById("priceChart").getContext("2d");
  if (priceChart) priceChart.destroy();
  const isUp = s.history[s.history.length - 1].c >= s.history[0].c;
  const lineCol = isUp ? "#10b981" : "#ef4444";
  priceChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: s.history.map((h) => h.d),
      datasets: [
        {
          label: s.symbol,
          data: s.history.map((h) => h.c),
          borderColor: lineCol,
          backgroundColor: isUp ? "rgba(16,185,129,0.09)" : "rgba(239,68,68,0.09)",
          fill: true,
          borderWidth: 2,
          pointRadius: 0,
          tension: 0.15,
        },
        {
          label: "SMA(100)",
          data: s.history.map((h) => h.s),
          borderColor: "#f59e0b",
          borderWidth: 1.5,
          borderDash: [5, 4],
          pointRadius: 0,
          tension: 0.15,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#8b98b2", font: { size: 11 } } },
        tooltip: {
          backgroundColor: "#0f1420",
          borderColor: "#232c3f",
          borderWidth: 1,
          callbacks: {
            label: (c) => `${c.dataset.label}: ₹${Number(c.raw).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`,
          },
        },
      },
      scales: {
        x: { ticks: { color: "#8b98b2", maxTicksLimit: 8, font: { size: 10 } }, grid: { color: "rgba(35,44,63,0.45)" } },
        y: { ticks: { color: "#8b98b2", callback: (v) => "₹" + v, font: { size: 10 } }, grid: { color: "rgba(35,44,63,0.45)" } },
      },
    },
  });

  // Ticket fields
  document.getElementById("ordSymbol").value = s.symbol;
  document.getElementById("ordPrice").value = `₹${s.ltp.toFixed(2)}`;
  document.getElementById("ordStop").placeholder = `e.g. ${(s.ltp * 0.93).toFixed(0)} (-7%)`;
  document.getElementById("ordOverride").checked = s.is_etf;
  updateCostPreview();
}

function setSide(side) {
  ACTIVE_SIDE = side;
  document.getElementById("btnSideBuy").classList.toggle("active", side === "BUY");
  document.getElementById("btnSideSell").classList.toggle("active", side === "SELL");
  document.getElementById("stopGroup").classList.toggle("hidden", side === "SELL");
  document.getElementById("overrideRow").classList.toggle("hidden", side === "SELL");
  const btn = document.getElementById("btnPlaceOrder");
  btn.textContent = `Place Virtual ${side} Order`;
  btn.className = `btn-submit ${side === "BUY" ? "buy" : "sell"}`;
  clearFeedback();
  updateCostPreview();
}

function updateCostPreview() {
  const s = STOCK_MAP[ACTIVE_SYMBOL];
  if (!s) return;
  const qty = Math.max(0, parseInt(document.getElementById("ordQty").value || "0", 10));
  const val = qty * s.ltp;
  const c = ACTIVE_SIDE === "BUY" ? calcBuyCost(val) : calcSellCost(val);
  document.getElementById("pvVal").textContent = fmtINR(val);
  document.getElementById("pvStt").textContent = fmtINR(c.stt);
  document.getElementById("pvStampLbl").textContent = ACTIVE_SIDE === "BUY" ? "Stamp Duty (0.015%)" : "DP Charge (incl. GST)";
  document.getElementById("pvStampDp").textContent = fmtINR(ACTIVE_SIDE === "BUY" ? c.stamp : c.dp);
  document.getElementById("pvExch").textContent = fmtINR(c.exchEtc);
  document.getElementById("pvSlip").textContent = fmtINR(c.slippage);
  const pct = val > 0 ? (c.total / val) * 100 : 0;
  document.getElementById("pvTotalCost").textContent = `${fmtINR(c.total)} (${pct.toFixed(2)}%)`;
  document.getElementById("pvNetLbl").textContent = ACTIVE_SIDE === "BUY" ? "Total Cash Needed" : "Net Proceeds Received";
  document.getElementById("pvNetVal").textContent = fmtINR(ACTIVE_SIDE === "BUY" ? val + c.total : Math.max(0, val - c.total));
}

function placeOrder() {
  const s = STOCK_MAP[ACTIVE_SYMBOL];
  const qty = parseInt(document.getElementById("ordQty").value || "0", 10);
  if (!Number.isFinite(qty) || qty <= 0) return showFeedback("Quantity must be at least 1 share.", "err");

  const ts = getISTNow();
  const val = qty * s.ltp;

  if (ACTIVE_SIDE === "BUY") {
    const c = calcBuyCost(val);
    const totalOutlay = val + c.total;
    const override = document.getElementById("ordOverride").checked;
    if (!override && val > ACCOUNT.initialCapital * MAX_ALLOC_PCT) {
      return showFeedback(
        `Risk Guard: ${fmtINR(val)} exceeds 25% single-stock cap (${fmtINR(ACCOUNT.initialCapital * MAX_ALLOC_PCT)}). Lower qty or tick override for broad ETFs.`,
        "err"
      );
    }
    if (totalOutlay > ACCOUNT.cash) {
      return showFeedback(`Insufficient cash: need ${fmtINR(totalOutlay)}, have ${fmtINR(ACCOUNT.cash)}.`, "err");
    }
    const stopVal = parseFloat(document.getElementById("ordStop").value);
    const stopPrice = Number.isFinite(stopVal) && stopVal > 0 ? stopVal : null;
    const existing = ACCOUNT.positions[s.symbol];
    if (existing) {
      const newQty = existing.qty + qty;
      existing.avgPrice = (existing.qty * existing.avgPrice + qty * s.ltp) / newQty;
      existing.qty = newQty;
      existing.entryCost += c.total;
      if (stopPrice !== null) existing.stopPrice = stopPrice;
    } else {
      ACCOUNT.positions[s.symbol] = { qty, avgPrice: s.ltp, entryCost: c.total, stopPrice };
    }
    ACCOUNT.cash -= totalOutlay;
    ACCOUNT.orders.unshift({
      ts, side: "BUY", symbol: s.symbol, qty, price: s.ltp, value: val, costs: c.total, netPnl: null,
      note: stopPrice ? `SL ₹${stopPrice.toFixed(2)}` : "CNC Delivery",
    });
    saveAccount();
    renderAll();
    showFeedback(`Virtual BUY filled: ${qty} × ${s.name} @ ₹${s.ltp.toFixed(2)} (costs ${fmtINR(c.total)})`, "ok");
  } else {
    const pos = ACCOUNT.positions[s.symbol];
    if (!pos || pos.qty < qty) {
      return showFeedback(`Cannot sell ${qty} shares of ${s.name} — holding ${pos ? pos.qty : 0}.`, "err");
    }
    const c = calcSellCost(val);
    const allocEntryCost = pos.entryCost * (qty / pos.qty);
    const gross = (s.ltp - pos.avgPrice) * qty;
    const netPnl = gross - (allocEntryCost + c.total);
    ACCOUNT.cash += val - c.total;
    if (qty === pos.qty) {
      delete ACCOUNT.positions[s.symbol];
    } else {
      pos.qty -= qty;
      pos.entryCost -= allocEntryCost;
    }
    ACCOUNT.orders.unshift({
      ts, side: "SELL", symbol: s.symbol, qty, price: s.ltp, value: val, costs: c.total, netPnl,
      note: `Gross ${fmtINR(gross, true)} · DP ₹15.34`,
    });
    saveAccount();
    renderAll();
    showFeedback(`Virtual SELL filled: ${qty} × ${s.name} @ ₹${s.ltp.toFixed(2)} · Net P&L ${fmtINR(netPnl, true)}`, netPnl >= 0 ? "ok" : "err");
  }
}

function renderPortfolio() {
  const tbody = document.getElementById("positionsBody");
  const entries = Object.entries(ACCOUNT.positions);
  if (!entries.length) {
    tbody.innerHTML = '<tr><td colspan="8" class="empty-cell">No open positions yet. Place a virtual trade from the Terminal tab!</td></tr>';
  } else {
    tbody.innerHTML = entries.map(([sym, p]) => {
      const s = STOCK_MAP[sym];
      const ltp = s ? s.ltp : p.avgPrice;
      const mv = ltp * p.qty;
      const upnl = (ltp - p.avgPrice) * p.qty;
      const upct = ((ltp - p.avgPrice) / p.avgPrice) * 100;
      return `
        <tr>
          <td class="mono"><strong>${sym}</strong></td>
          <td class="mono">${p.qty}</td>
          <td class="mono">₹${p.avgPrice.toFixed(2)}</td>
          <td class="mono">₹${ltp.toFixed(2)}</td>
          <td class="mono">${fmtINR(mv)}</td>
          <td class="mono ${upnl >= 0 ? "pos" : "neg"}">${fmtINR(upnl, true)} (${fmtPct(upct)})</td>
          <td class="mono">${p.stopPrice ? "₹" + p.stopPrice.toFixed(2) : "—"}</td>
          <td><button class="btn-sell-sm" onclick="quickSell('${sym}', ${p.qty})">Sell All</button></td>
        </tr>`;
    }).join("");
  }

  const lbody = document.getElementById("ledgerBody");
  if (!ACCOUNT.orders.length) {
    lbody.innerHTML = '<tr><td colspan="9" class="empty-cell">No virtual trades executed yet.</td></tr>';
  } else {
    lbody.innerHTML = ACCOUNT.orders.map((o) => `
      <tr>
        <td class="mono">${o.ts}</td>
        <td><span class="pill pill-sm ${o.side === "BUY" ? "pill-green" : "pill-red"}">${o.side}</span></td>
        <td class="mono"><strong>${o.symbol}</strong></td>
        <td class="mono">${o.qty}</td>
        <td class="mono">₹${o.price.toFixed(2)}</td>
        <td class="mono">${fmtINR(o.value)}</td>
        <td class="mono">${fmtINR(o.costs)}</td>
        <td class="mono ${o.netPnl === null ? "" : o.netPnl >= 0 ? "pos" : "neg"}">${o.netPnl === null ? "—" : fmtINR(o.netPnl, true)}</td>
        <td>${o.note || ""}</td>
      </tr>`).join("");
  }
}

window.quickSell = function (sym, qty) {
  selectSymbol(sym);
  setSide("SELL");
  document.getElementById("ordQty").value = qty;
  updateCostPreview();
  switchTab("terminal");
};

window.quickBuy = function (sym) {
  selectSymbol(sym);
  setSide("BUY");
  switchTab("terminal");
};

function renderScreener() {
  const sig = MARKET.signal;
  document.getElementById("sigWinnerCard").textContent = `HOLD ${sig.dual_winner}`;
  document.getElementById("sigNifty6m").textContent = fmtPct(sig.nifty_6m_pct);
  document.getElementById("sigNifty6m").className = `mono ${sig.nifty_6m_pct >= 0 ? "pos" : "neg"}`;
  document.getElementById("sigGold6m").textContent = fmtPct(sig.gold_6m_pct);
  document.getElementById("sigGold6m").className = `mono ${sig.gold_6m_pct >= 0 ? "pos" : "neg"}`;

  const regCard = document.getElementById("sigRegimeCard");
  regCard.textContent = sig.regime;
  regCard.className = `sig-winner mono ${sig.regime === "RISK-ON" ? "pos" : "neg"}`;
  document.getElementById("sigNiftyLtp").textContent = `₹${sig.nifty_ltp.toFixed(2)}`;
  document.getElementById("sigSma200").textContent = `₹${sig.nifty_sma200.toFixed(2)}`;

  const qualOnly = document.getElementById("chkQualifiedOnly").checked;
  const rows = MARKET.stocks
    .filter((s) => !s.is_etf)
    .filter((s) => !qualOnly || s.qualified);

  document.getElementById("screenerBody").innerHTML = rows.map((s, i) => `
    <tr>
      <td class="mono">${i + 1}</td>
      <td class="mono"><strong>${s.symbol}</strong></td>
      <td>${s.sector}</td>
      <td class="mono">₹${s.ltp.toFixed(2)}</td>
      <td class="mono ${s.day_chg_pct >= 0 ? "pos" : "neg"}">${fmtPct(s.day_chg_pct)}</td>
      <td class="mono ${s.ret_1m_pct >= 0 ? "pos" : "neg"}">${fmtPct(s.ret_1m_pct)}</td>
      <td class="mono ${s.ret_6m_pct >= 0 ? "pos" : "neg"}">${fmtPct(s.ret_6m_pct)}</td>
      <td class="mono">${s.ann_vol_pct !== null ? s.ann_vol_pct + "%" : "—"}</td>
      <td class="mono">${s.rsi14 !== null ? s.rsi14 : "—"}</td>
      <td class="mono">₹${s.sma100.toFixed(2)}</td>
      <td class="mono ${s.score >= 0 ? "pos" : "neg"}"><strong>${s.score.toFixed(2)}</strong></td>
      <td><span class="pill pill-sm ${s.qualified ? "pill-green" : "pill-amber"}">${s.qualified ? "QUALIFIED" : "WAIT"}</span></td>
      <td><button class="btn-buy-sm" onclick="quickBuy('${s.symbol}')">Trade</button></td>
    </tr>`).join("");
}

function renderBacktestTable() {
  document.getElementById("btPeriodText").textContent =
    `Period: ${MARKET.period_start} → ${MARKET.period_end} · Net of 2026 Indian taxes, ₹15.34 DP charge & 0.1% slippage per side`;

  document.getElementById("backtestTableBody").innerHTML = MARKET.backtest_summary.map((r) => `
    <tr>
      <td><strong>${r.name}</strong></td>
      <td class="mono">${fmtINR(r.final_equity)}</td>
      <td class="mono ${r.return_pct >= 0 ? "pos" : "neg"}"><strong>${fmtPct(r.return_pct)}</strong></td>
      <td class="mono neg">${r.max_dd_pct.toFixed(2)}%</td>
      <td class="mono">${r.trades}</td>
      <td class="mono">${r.win_rate_pct.toFixed(1)}%</td>
      <td class="mono">${fmtINR(r.costs_inr)}</td>
    </tr>`).join("");
}

function renderBacktestChart() {
  const c = MARKET.backtest_curves;
  const ctx = document.getElementById("backtestChart").getContext("2d");
  backtestChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: c.dates,
      datasets: [
        { label: "Dual-ETF (NIFTYBEES vs GOLDBEES)", data: c.dual_etf, borderColor: "#10b981", borderWidth: 2.2, pointRadius: 0, tension: 0.1 },
        { label: "NIFTYBEES Buy & Hold", data: c.nifty_bh, borderColor: "#60a5fa", borderWidth: 2, borderDash: [4, 4], pointRadius: 0, tension: 0.1 },
        { label: "Risk-Adj Mom + Liquid Cash (6%)", data: c.risk_adj_cash, borderColor: "#f59e0b", borderWidth: 2, pointRadius: 0, tension: 0.1 },
        { label: "Monthly Top-5 (Nifty 30)", data: c.monthly_top5, borderColor: "#a855f7", borderWidth: 1.6, pointRadius: 0, tension: 0.1 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#cbd5e1", font: { size: 11 } } },
        tooltip: {
          backgroundColor: "#0f1420",
          borderColor: "#232c3f",
          borderWidth: 1,
          callbacks: { label: (x) => `${x.dataset.label}: ₹${Number(x.raw).toLocaleString("en-IN")}` },
        },
      },
      scales: {
        x: { ticks: { color: "#8b98b2", maxTicksLimit: 10, font: { size: 10 } }, grid: { color: "rgba(35,44,63,0.4)" } },
        y: { ticks: { color: "#8b98b2", callback: (v) => "₹" + (v / 1000).toFixed(0) + "K", font: { size: 10 } }, grid: { color: "rgba(35,44,63,0.4)" } },
      },
    },
  });
}

function updateCalc(val) {
  document.getElementById("calcAmtLabel").textContent = fmtINR(val).replace(".00", "");
  const stt = 0.002 * val;
  const stamp = 0.00015 * val;
  const exch = 0.0000307 * (2 * val);
  const sebi = 0.000001 * (2 * val);
  const gst = 0.18 * (exch + sebi);
  const delRs = stt + stamp + exch + sebi + gst + DP_CHARGE_INCL_GST;
  const slip = 0.002 * val;
  document.getElementById("calcDelRs").textContent = fmtINR(delRs);
  document.getElementById("calcDelPct").textContent = `${((delRs / val) * 100).toFixed(2)}% breakeven hurdle`;
  document.getElementById("calcDpShare").textContent = `${((DP_CHARGE_INCL_GST / delRs) * 100).toFixed(0)}% of total cost`;
  document.getElementById("calcTotSlip").textContent = fmtINR(delRs + slip);
  document.getElementById("calcTotSlipPct").textContent = `${(((delRs + slip) / val) * 100).toFixed(2)}% total hurdle`;
}

function exportCsv() {
  if (!ACCOUNT.orders.length) return;
  const headers = ["timestamp", "side", "symbol", "qty", "price", "value", "costs", "net_pnl", "note"];
  const lines = [headers.join(",")];
  ACCOUNT.orders.forEach((o) => {
    lines.push([`"${o.ts}"`, o.side, o.symbol, o.qty, o.price, o.value.toFixed(2), o.costs.toFixed(2), o.netPnl === null ? "" : o.netPnl.toFixed(2), `"${(o.note || "").replace(/"/g, "'")}"`].join(","));
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "paper_trade_ledger.csv";
  a.click();
}

function renderAll() {
  renderTopbarAndKpis();
  renderWatchlist();
  renderChartAndTicket();
  renderPortfolio();
  renderScreener();
  renderBacktestTable();
}

async function init() {
  ACCOUNT = loadAccount();
  startClock();
  setupTabs();

  const res = await fetch("data/market_data.json");
  MARKET = await res.json();
  MARKET.stocks.forEach((s) => (STOCK_MAP[s.symbol] = s));
  if (!STOCK_MAP[ACTIVE_SYMBOL]) ACTIVE_SYMBOL = MARKET.stocks[0].symbol;

  document.getElementById("watchSearch").addEventListener("input", renderWatchlist);
  document.getElementById("btnSideBuy").addEventListener("click", () => setSide("BUY"));
  document.getElementById("btnSideSell").addEventListener("click", () => setSide("SELL"));
  document.getElementById("ordQty").addEventListener("input", updateCostPreview);
  document.getElementById("btnPlaceOrder").addEventListener("click", placeOrder);
  document.getElementById("chkQualifiedOnly").addEventListener("change", renderScreener);
  document.getElementById("btnReset25k").addEventListener("click", () => resetAccount(25000));
  document.getElementById("btnReset50k").addEventListener("click", () => resetAccount(50000));
  document.getElementById("btnReset100k").addEventListener("click", () => resetAccount(100000));
  document.getElementById("btnExportCsv").addEventListener("click", exportCsv);

  document.querySelectorAll(".quick-qty .q-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const s = STOCK_MAP[ACTIVE_SYMBOL];
      if (!s) return;
      if (ACTIVE_SIDE === "SELL") {
        const pos = ACCOUNT.positions[s.symbol];
        document.getElementById("ordQty").value = pos ? pos.qty : 0;
      } else {
        const pct = btn.dataset.pct === "max" ? 0.99 : parseFloat(btn.dataset.pct);
        const budget = btn.dataset.pct === "max" ? ACCOUNT.cash * 0.99 : Math.min(ACCOUNT.cash, ACCOUNT.initialCapital * pct);
        document.getElementById("ordQty").value = Math.max(0, Math.floor(budget / (s.ltp * 1.003)));
      }
      updateCostPreview();
    });
  });

  const slider = document.getElementById("calcSlider");
  slider.addEventListener("input", () => updateCalc(Number(slider.value)));
  document.querySelectorAll(".calc-pre").forEach((b) => {
    b.addEventListener("click", () => {
      slider.value = b.dataset.amt;
      updateCalc(Number(b.dataset.amt));
    });
  });
  updateCalc(5000);

  renderAll();
}

init().catch((err) => {
  console.error(err);
  document.getElementById("dataTimestamp").textContent = "Failed to load market_data.json — run build_site_data.py";
});
