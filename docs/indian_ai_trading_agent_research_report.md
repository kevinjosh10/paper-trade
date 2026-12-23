# Open-Source AI Trading Agents for Indian Markets (NSE/BSE, INR) — Evidence-Driven Research Report

**Research Date:** 23 December 2026  
**Target Market:** Indian Financial Markets — NSE & BSE Cash Equities / Indian ETFs (INR ₹; F&O excluded by default)  
**Environment Verified:** Windows PowerShell, Python `3.14.2`, `uv 0.5.9`, `git 2.53.0`, Node `v24.13.0`, `gh 2.96.0` (authenticated), `Agent Reach v1.5.0` pre-installed locally  

---

> [!IMPORTANT]
> **Key Headline Finding (Read Before Investing a Single Rupee)**
> **No open-source AI/LLM trading agent has independently verified, audited, long-term live profitability in Indian markets (or any equity market).** Live real-money LLM benchmarks (such as Alpha Arena Seasons 1 & 1.5 and 2026 multi-arena tracking across 44 models / 2,527 trades) show sub-coin-flip profitability (~42–43% profitable model-seasons), severe overtrading, and high rank instability.  
> **The safest, most capable practical open-source stack for India today is [`marketcalls/openalgo`](https://github.com/marketcalls/openalgo) (`v2.0.4.4`, AGPL-3.0) paired with human-in-the-loop approval and deterministic quantitative strategy code**, NOT an unconstrained autonomous LLM placing live orders.

---

## Phase 1 Verification — Agent Reach (`assafelovic/agent-reach`)

### Critical Repository Disambiguation

The URL requested in the prompt — `https://github.com/assafelovic/agent-reach` — **returns HTTP 404 Not Found** (verified directly via `curl.exe -sI -L` and the GitHub REST API on 23 December 2026).

It appears to conflate two separate, active open-source repositories:

| Repository | Stars | Forks | Open Issues | Last Push | License | What It Actually Is |
|---|---|---|---|---|---|---|
| [`Panniantong/Agent-Reach`](https://github.com/Panniantong/Agent-Reach) | 123,048 | 11,188 | 245 | 2026-12-22 | MIT | **Agent Reach** (`v1.6.3`) — CLI & agent skill suite giving local AI agents read/search access across 14 channels (GitHub, YouTube, Web, V2EX, Bilibili, optional Reddit, Xueqiu, etc.). |
| [`assafelovic/gpt-researcher`](https://github.com/assafelovic/gpt-researcher) | 31,294 | 4,363 | 139 | 2026-12-19 | Apache-2.0 | **GPT Researcher** — autonomous deep-research agent by Assaf Elovic supporting MCP & multi-LLM report synthesis. |

### Local Installation & Actual Verification Results

* **Already installed locally:** Running `agent-reach version` confirmed **`Agent Reach v1.5.0`** is already installed on this machine. We did **not** silently overwrite it with `v1.6.3` to avoid altering your local configuration without approval.
* **Security warning from upstream docs:** `Panniantong/Agent-Reach` explicitly warns that the **`agent-reach` package on PyPI is an unrelated third-party project** — never install via `pip install agent-reach`. Official upgrades must use `uv tool install https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip`.
* **Live `agent-reach doctor` output (`v1.5.0`):** `5/15` channels available immediately:
  * **Working (no login):** YouTube (info/subtitles; audio transcription needs `ffmpeg`/`ffprobe` + Groq/OpenAI key), V2EX, RSS/Atom, arbitrary web reading via Jina Reader (`https://r.jina.ai/URL`), Bilibili search API.
  * **Installed / flagged `[!]` by doctor:** GitHub (`gh` CLI is actually authenticated and fully functional — verified via live `gh api` calls, though doctor skips `gh auth status` to avoid writing `device-id`) and Exa semantic search (configured in `mcporter`, untested).
  * **Not enabled (optional, login required):** Reddit, Twitter/X, Facebook, Instagram, Xiaohongshu, Xiaoyuzhou, Xueqiu, LinkedIn.
* **Reddit access reality (tested directly, not assumed):**
  * Anonymous JSON endpoint (`https://www.reddit.com/r/algotrading/hot.json?limit=2`) returned **`HTTP/1.1 403 Blocked`**.
  * Jina Reader against `https://old.reddit.com/r/IndiaAlgoTrading/` returned **`403 Forbidden — whoa there, pardner! Your request has been blocked due to a network policy`**.
  * In `Agent Reach v1.6.3` source (`agent_reach/channels/reddit.py`), the Reddit channel is marked **`level = "optional"`**, uses `opencli` + `node` + Chrome/CloakBrowser managed sessions, requires **explicit user login** to `reddit.com` (read-only, secondary account recommended), enforces concurrency/rate throttling (max 2 parallel per platform, 4 total, minimum 10s gap between searches on the same platform), and explicitly refuses to log in on the user's behalf.
  * **Research workaround actually used:** Because we did not hijack or reuse your personal Chrome cookies/Reddit login, Reddit findings below were gathered via web search index retrieval (`search_web`) with canonical `https://www.reddit.com/r/...` URLs resolved directly from search redirects.

### Exact Upgrade Command (If You Want `v1.6.3` Later)

```powershell
# Do NOT run `pip install agent-reach` (unrelated PyPI package!)
uv tool install --force https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip
agent-reach setup
# Optional: enable Reddit (requires Node + browser + your own manual login in a secondary account)
agent-reach add reddit
agent-reach login reddit
```

---

## 1. Executive Summary

After auditing **25+ open-source repositories** directly via the GitHub API, reading primary READMEs/source code/release notes, reviewing Indian broker documentation under **SEBI's mandatory April 2026 retail algo framework**, checking Reddit developer post-mortems, and analyzing live-capital LLM benchmarks:

1. **No open-source AI trading agent is proven profitable for autonomous real-money trading in India.** Most high-star "AI trading" repos (`TauricResearch/TradingAgents`, `virattt/ai-hedge-fund`, `FinRobot`) are **research-only US-centric tools that cannot place trades on NSE/BSE**.
2. **Best Primary Platform for India:** **[`marketcalls/openalgo`](https://github.com/marketcalls/openalgo)** (`v2.0.4.4`, released 20 December 2026, AGPL-3.0). It has **40 broker plugin directories** (Zerodha, Dhan Live + Sandbox, Fyers, Upstox, Angel One, Shoonya, Flattrade, Kotak Neo, Groww, etc.), a built-in **Agno + LiteLLM AI Agent (`/agent`)** with mandatory human approval per order, **API Analyzer Mode** (₹1 Crore isolated sandbox), **Action Center** (Semi-Auto approval queue), **Python Strategy Host (`/python`)**, DuckDB historical storage, MCP server, Telegram alerts, and real Indian delivery-cost backtesting.
3. **Best Companion Risk-Guarded Agent Layer (Optional):** **[`marketcalls/TradingAgent`](https://github.com/marketcalls/TradingAgent)** (MIT, Python 3.14) adds a `/charts` analyst and a deterministic **4-layer `RiskGuard`** (`data/KILL`, duplicate-order guard 10s, 20% fat-finger limit collar, `REQUIRE_ANALYZER_MODE=true`). *(Caveat: its affordability check fails open if the margin/funds endpoint hiccups — patch that to fail closed before live use!)*
4. **Best Strategy Architecture:** **Hybrid — Deterministic Quantitative Rules for entries/exits/risk + LLM solely for research, news/filing summarization, regime filtering, and human-readable trade rationale.** Never let an LLM directly decide position size, stop-losses, or fire live orders unreviewed.
5. **Best Starting Capital Reality:** At **₹5,000–₹10,000**, fixed **DP charges (~₹15.34 incl. GST on delivery sells)** and statutory taxes eat **0.38%–1.76% per round-trip** before slippage. Paper-trade first; **₹25,000–₹1,00,000** is the minimum realistic range for NSE cash equity / ETF swing automation once costs and static-IP/VPS overhead are considered.

---

## 2. Top 12 GitHub Projects Evaluated (Ranked for Indian Deployment)

All metrics below were fetched directly from the **GitHub REST API on 23 December 2026** and verified against repository READMEs and directory listings.

| Rank | Repository | Stars | Forks | Open Issues | Last Push | License | AI / LLM? | Executes Orders? | India / NSE / BSE / INR? | Verdict |
|---:|---|---:|---:|---:|---|---|---|---|---|---|
| **1** | [`marketcalls/openalgo`](https://github.com/marketcalls/openalgo) | 3,198 | 1,545 | 488 | 2026-12-23 | AGPL-3.0 | **Yes** (Agno + LiteLLM `/agent` + MCP) | **Yes** (live + ₹1 Cr Analyzer Mode) | **Native** (40 broker plugins in `/broker`, IST, INR, NSE/BSE/NFO) | **#1 Primary Recommendation** |
| **2** | [`marketcalls/TradingAgent`](https://github.com/marketcalls/TradingAgent) | 28 | 10 | 0 | 2026-12-15 | MIT | **Yes** (Agno + LiteLLM + 14 chart tools) | **Yes** (via OpenAlgo; human approval + RiskGuard) | **Native** (inherits OpenAlgo, INR notional checks) | **Best Companion Agent/Risk UI** (young repo; audit before live) |
| **3** | [`QuantConnect/Lean`](https://github.com/QuantConnect/Lean) + [`Lean.Brokerages.Zerodha`](https://github.com/QuantConnect/Lean.Brokerages.Zerodha) | 23,138 (+27) | 5,554 | 394 (+4) | 2026-12-22 | Apache-2.0 | No native LLM (ML libs via Python) | **Yes** (official Zerodha plugin) | **Yes** (NSE/BSE via Kite Connect plugin, MIS/NRML) | **Best Institutional Backtest Engine** for Zerodha users; steeper C#/Docker curve |
| **4** | [`hopit-ai/india-trade-cli`](https://github.com/hopit-ai/india-trade-cli) | 144 | 54 | 76 | 2026-09-03 | MIT | **Yes** (7-agent debate: Gemini/Claude/OpenAI/Ollama) | **Yes** (Fyers + Zerodha tested; Angel/Upstox untested) | **Native** (NSE/BSE/NFO, INR, VIX sizing, OS keychain) | **Promising Secondary Research CLI**; too many open issues (76) for solo live execution |
| **5** | [`nautechsystems/nautilus_trader`](https://github.com/nautechsystems/nautilus_trader) | 32,608 | 4,535 | 136 | 2026-12-23 | LGPL-3.0 | No (fast Rust core suitable for RL/ES training) | **Yes** (IBKR, crypto, Betfair; **no Indian broker**) | **Custom adapter needed** (or IBKR India) | **Gold-Standard Engine**, strong security (OpenSSF/Sigstore/cargo-vet), but no NSE retail broker plugins |
| **6** | [`microsoft/qlib`](https://github.com/microsoft/qlib) (+ [`RD-Agent`](https://github.com/microsoft/RD-Agent)) | 51,324 (+15,876) | 8,107 | 556 | 2026-12-09 | MIT | **Yes** (ML/DL/RL; LLM factor mining via RD-Agent) | No (research/backtest/online serving only) | **Custom data dump needed** (NSE OHLCV → Qlib format) | **Best Quant ML/Factor R&D Lab** to feed signals into OpenAlgo |
| **7** | [`TauricResearch/TradingAgents`](https://github.com/TauricResearch/TradingAgents) | 127,103 | 24,229 | 183 | 2026-12-22 | Apache-2.0 | **Yes** (multi-agent TypeScript CLI `v1.0.3`) | **No** (*"does not place trades"*) | **Poor** (Tauric API key required for filings/news; US-centric) | **Hyped Research CLI Only** — not a live Indian trading bot |
| **8** | [`AI4Finance-Foundation/FinRobot`](https://github.com/AI4Finance-Foundation/FinRobot) | 8,640 | 1,465 | 91 | 2026-12-15 | Apache-2.0 | **Yes** (V2 PydanticAI desktop + 32 deterministic ops) | **No** (equity research / DCF / IC memos) | **Weak** (FMP, Finnhub, SEC EDGAR, yfinance) | **Great Architecture Philosophy** (*"code computes, LLM narrates"*), US-centric data |
| **9** | [`AI4Finance-Foundation/FinRL`](https://github.com/AI4Finance-Foundation/FinRL) / [`FinRL-Trading`](https://github.com/AI4Finance-Foundation/FinRL-Trading) | 17,374 / 4,051 | 3,696 | 330 | 2026-12-15 / 2026-09-18 | MIT / Apache-2.0 | **Yes** (DRL: PPO/SAC/TD3/A2C; FinRL-X adds modular risk) | Alpaca only (no Indian broker) | **Custom adapter needed** | **Academic DRL Toolkit** — heavy overfitting risk; not turnkey for India |
| **10** | [`virattt/ai-hedge-fund`](https://github.com/virattt/ai-hedge-fund) | 65,243 | 11,439 | 196 | 2026-12-08 | MIT | **Yes** (investor-persona LLM agents, `v2.7.2`) | **No** (paper ledger only; *"educational purposes only"*) | **No** (Financial Datasets API / USDC x402) | **Educational Demo Only** — explicitly warns against real trading |
| **11** | [`freqtrade/freqtrade`](https://github.com/freqtrade/freqtrade) | 58,217 | 11,989 | 24 | 2026-12-23 | GPL-3.0 | Optional ML (`FreqAI`) | **Yes** (Crypto via CCXT only) | **No** (no NSE/BSE, no Indian equity brokers) | **Best Crypto Bot**, wrong asset class for NSE/BSE |
| **12** | [`jesse-ai/jesse`](https://github.com/jesse-ai/jesse) | 8,937 | 1,306 | 7 | 2026-12-18 | MIT | No native LLM | **Yes** (Crypto + US Alpaca) | **No** (no NSE/BSE brokers) | **Clean Python Bot**, wrong market |

**Notable Exclusions / Disqualified Projects Checked:**
* **[`mementum/backtrader`](https://github.com/mementum/backtrader)** (23,965⭐, GPL-3.0) — **Stale / unmaintained** (last push **2024-08-19**). Do not start new production builds on it.
* **[`ZhuLinsen/daily_stock_analysis`](https://github.com/ZhuLinsen/daily_stock_analysis)** (78,571⭐, MIT, `v3.37.0`) — Daily analysis dashboard focused on A-shares/HK/US/JP/KR/TW/ASX using AkShare/Tushare; **no NSE/BSE broker execution**.
* **[`NoFxAiOS/nofx`](https://github.com/NoFxAiOS/nofx)** (13,465⭐, AGPL-3.0, Go) — Crypto perpetuals only (Binance, Hyperliquid, OKX, Bitget); no Indian stock support.
* **[`vnpy/vnpy`](https://github.com/vnpy/vnpy)** (46,840⭐, MIT, `v4.6.0`) — Strong institutional event-driven platform, primarily Chinese futures/CTP ecosystem; no native Indian broker adapters.
* **[`ValueCell-ai/valuecell`](https://github.com/ValueCell-ai/valuecell)** (11,081⭐, Apache-2.0) — Last pushed `2026-03-09`; slowed activity, no Indian broker integration.
* **[`personalaiengines/artha-terminal`](https://github.com/personalaiengines/artha-terminal)** (1⭐) — Brand-new Upstox dashboard; too immature for production trading.
* **Vectorized research libs worth knowing:** [`polakowo/vectorbt`](https://github.com/polakowo/vectorbt) (10,266⭐, pushed 2026-12-22) and [`kernc/backtesting.py`](https://github.com/kernc/backtesting.py) (9,460⭐, pushed 2026-08-05) are excellent for fast offline NSE backtesting (no live execution).

### OpenAlgo Security & Maintenance Audit (Primary Source)

From inspecting `marketcalls/openalgo` releases (`openalgo_releases.json`), `pyproject.toml`, and `docs/audit/2026-11-06-documentation-gap-audit.md`:
* **Positive security hygiene:** Uses **Argon2** password hashing, **Fernet** symmetric encryption with per-install random `FERNET_SALT` and `API_KEY_PEPPER` (auto-rotated on first run), **TOTP 2FA**, CSRF/CORS/CSP headers, rate limiting, `FLASK_DEBUG=True` hard-refused on non-loopback hosts, and explicitly pinned `certifi==2026.10.19` for `GHSA-6q48-6c7w-9gw2`.
* **Historical security rough edges (important transparency):**
  * `v2.0.4.1` (2026-12-07) explicitly *"removes OpenAlgo API keys that had been committed to the repository"*.
  * `v2.0.4.0` (2026-12-02) fixed 77 React Doctor errors, 433 bugs, 3 security findings, and 7 Dependabot advisories in React Router and `ws`.
  * `v2.0.4.4` (2026-12-20) cleared 3 dev-tool frontend advisories and hardened broker-key configuration.
* **Active open issues to monitor:** 488 open issues (including recent latency report `#2871` — *"More than 4 second delay in OpenAlgo itself"*, and MTM calculation bug `#2464`). Always verify fills and MTM directly against your broker's official terminal/contract note!
* **License note:** `AGPL-3.0` — fine for personal self-hosted trading; if you modify and host it as a commercial SaaS for others, you must disclose source code.

---

## 3. Reddit Research Findings (Developers & Traders)

*Method note: Direct anonymous JSON/Jina reads to Reddit returned `403 Blocked` (see Phase 1). Findings below synthesize indexed discussions from verified canonical Reddit URLs resolved from search results.*

### Key Community Takeaways

1. **LLM Directional Bots Fail After Friction & Slippage**
   * [r/Trading — *"Negative results: my AI trading bot has no edge"*](https://www.reddit.com/r/Trading/comments/1u8cunp/negative_results_my_ai_trading_bot_has_no_edge/): Developers testing LLMs (Llama via Cerebras, Gemini) for directional trade signals reported that modest gross edges (~+0.035R/trade) vanished completely once fees and realistic slippage were applied. Many pivoted away from directional AI to structural/mechanical edges.
   * [r/algotrading — *"I built a fill quality tracker and discovered..."*](https://www.reddit.com/r/algotrading/comments/1rvk302/i_built_a_fill_quality_tracker_and_discovered/): Slippage hurts **far more than flat brokerage**, surging specifically during volatile moments when AI/momentum bots fire orders. Assuming mid-price fills invalidates backtests.
2. **Frameworks Don't Give You Free Alpha**
   * [r/algotrading — *"Has AI actually helped your algo trading workflow?"*](https://www.reddit.com/r/algotrading/comments/1sn0yyg/has_ai_actually_helped_your_algo_trading_workflow/): Consensus is that AI helps with coding, research synthesis, and scaffolding — **not** turnkey profitability.
   * [r/algotrading — *"Is there a bias in FinRL?"*](https://www.reddit.com/r/algotrading/comments/1ddk0l9/is_there_a_bias_in_finrl/): Users highlight that FinRL requires deep custom reward engineering, incurs heavy compute/API overhead, and easily overfits without out-of-sample discipline.
   * [r/algotrading — *"Similar to Freqtrade for non-crypto markets?"*](https://www.reddit.com/r/algotrading/comments/1vv840w/similar_to_freqtrade_for_non_crypto_markets/): NautilusTrader and LEAN win praise for event-driven reliability and realistic cost modeling, while Backtrader is warned against due to stagnation.
   * [r/algotrading — *"How profitable can algotrading be?"*](https://www.reddit.com/r/algotrading/comments/1yo4fet/how_profitable_can_algotrading_be/) and [*"Does anyone have a profitable bot for over at least 1 year?"*](https://www.reddit.com/r/algotrading/comments/uetuji/does_anyone_have_a_profitable_bot_for_over_at/): Strong survivorship bias; few retail traders sustain profitability >1 year because regimes shift and hidden costs compound.
3. **Indian Algo Trading Realities (Brokers, OpenAlgo, Static IP, Guardrails)**
   * [r/IndiaAlgoTrading — *"Brokers for algo"*](https://www.reddit.com/r/IndiaAlgoTrading/comments/1fgl21k/brokers_for_algo/): Zerodha praised for docs/stability (now ₹500/mo for market data, ₹0 Personal execution); Dhan/Fyers/Upstox/Angel One favored for free API tiers; zero-brokerage brokers like Shoonya/Flattrade trade cost for thinner docs.
   * [r/IndiaAlgoTrading — *"SEBI order and static IP for algo trades"*](https://www.reddit.com/r/IndiaAlgoTrading/comments/1mdd4io/sebi_order_and_static_ip_for_algo_trades/): Dynamic home broadband breaks orders; brokers enforce a 1-week lock-in on IP changes. Traders use cheap cloud VPS (₹350–₹600/mo), Oracle Cloud Always Free, or ISP static IPs (₹250–₹1,000/mo).
   * [r/IndiaAlgoTrading — *"How I accidentally built an open-source algo..."*](https://www.reddit.com/r/IndiaAlgoTrading/comments/1r4unf4/how_i_accidentally_built_an_opensource_algo/) & [*"OpenAlgo"*](https://www.reddit.com/r/IndiaAlgoTrading/comments/1mrkhzc/openalgo/): Praised as a practical self-hosted bridge for validating Indian strategies across brokers; caveats include daily morning broker token expiry (~03:00 IST), mode confusion (Live vs Analyze vs Semi-Auto), port 5000 conflicts, and community-only support.
   * [r/IndiaAlgoTrading — *"My first algo trading attempt"*](https://www.reddit.com/r/IndiaAlgoTrading/comments/1yj340b/my_first_algo_trading_attempt/): Real-world builders emphasize hardcoded daily loss caps, flatten-all kill switches, order-rate caps, broker-side SL orders (not script-only SL), and periodic state reconciliation with the broker.
   * [r/IndiaAlgoTrading — *"One year trading account verified performance"*](https://www.reddit.com/r/IndiaAlgoTrading/comments/1v0yyg5/one_year_trading_account_verified_performance/): Rare thread with a verified Sensibull/broker tracking link — community demands third-party verification links rather than screenshots, and points out that multi-system diversification & gap-open risk management matter more than any single indicator.

---

## 4. Verification of Profitability Evidence

Evidence is strictly categorized from strongest (**A**) to weakest (**G**):

| Category | Evidence Found | Time Period / Market | Capital / Return / DD | Fees & Slippage? | Independently Verifiable? |
|---|---|---|---|---|---|
| **A. Independently verified live trading (open-source AI repo)** | **NONE found** for any open-source AI/LLM trading repository on NSE/BSE or US equities. | — | — | — | **No** |
| **B. Broker statements / audited records (open-source AI repo)** | **NONE found** for FinRobot, FinRL, TradingAgents, ai-hedge-fund, OpenAlgo, or Qlib. *(One individual Reddit user on `r/IndiaAlgoTrading` linked a 1-yr Sensibull account, not tied to an open-source AI repo.)* | 1 year (Reddit user claim, discretionary/custom multi-system) | User-linked Sensibull profile | Yes (broker-settled) | Only as individual custom setup, **not reproducible from any repo** |
| **C. Public live real-money LLM dashboards** | **[Alpha Arena Season 1](https://www.alchmai.com/blog/llm-trading-arenas-2026-results-44-models-2527-trades-what-they-prove)** (Nof1, crypto perps on Hyperliquid) | Oct–Nov 2025 | $10,000/model: Qwen 3 Max **+22.31%**, DeepSeek V3.1 **+4.89%**, Claude Sonnet 4.5 **−30.81%**; 2/6 profitable | Exchange fees/funding live | Partially (public dashboard snapshot) |
| **C. Public live real-money LLM dashboards** | **Alpha Arena Season 1.5** (US Equities, 8 models × 4 = 32 entries) | Nov–Dec 2025 | Aggregate portfolio lost ~**33%**; only **6/32** entries profitable; Grok 4.20 led (+12.11%) | Live market fills | Partially (public leaderboard summary) |
| **C. Aggregate 2026 LLM Arena tracking** | **Alchmai 2026 review** (*44 models, 2,527 trades*) | 2025–2026 | Only **42–43%** of model-seasons profitable; severe rank instability | Mixed across arenas | Secondary synthesis of public arenas |
| **D. Paper trading results** | None independently audited for any candidate repo. | — | — | — | No |
| **E. Historical backtests** | **[TradingAgents paper (`arXiv:2412.20138v6`)](https://arxiv.org/html/2412.20138v6)** | June–Nov 2024 (US: AAPL, AMZN, GOOGL) | Paper reports ~30.5% annualized on AAPL (short bull/recovery window) | **No realistic microstructure/slippage audit**; high LLM **look-ahead/data-contamination risk** | **Not live**, short single-regime window |
| **E. Historical backtests** | FinRL, FinRL-X (`arXiv:2603.21330`), Qlib, RD-Agent-Quant (`arXiv:2505.15155`) | Various historical US/CN equity windows | Paper-reported Sharpe/IC lifts over baselines | Simplified transaction-cost assumptions | **Not live**, academic benchmarks only |
| **F. Developer claims without verification** | Various small GitHub repos & YouTube videos claiming "automated profit" with NSE bots | Unverified | Unverified | Usually omitted | **No** |
| **G. Reddit user testimonials** | Majority report **zero/negative net edge** after slippage & taxes for directional LLM bots | 2025–2026 | Mostly negative / breakeven | Explicitly cited as killer | Anecdotal |

> **Honest Verdict on Profitability:** Zero open-source AI trading agents have credible, audited, multi-regime live profitability. Treat every AI repo strictly as **research, tooling, and execution infrastructure** — never as a "money printer."

---

## 5. Indian Broker & Regulatory Comparison (2026)

### Mandatory SEBI Retail Algo Framework (Enforced 1 April 2026)

Derived from SEBI's 4 February 2025 circular (*"Safer participation of Retail investors in Algorithmic trading"*) and NSE/BSE implementation standards, fully mandatory since **1 April 2026**:

1. **Static IP Whitelisting (Mandatory):** Every API order placement, modification, or cancellation must come from a registered **primary (and optional secondary) Static IPv4/IPv6** tied to your API key. Requests from dynamic IPs are rejected. IP changes are typically locked to **once per calendar week**.
2. **10 Orders Per Second (OPS) Threshold:** Self-built retail algos below **10 OPS per exchange segment** do not require individual exchange strategy registration (tagged with generic Algo ID `99999`); **above 10 OPS** requires formal exchange registration through your broker.
3. **Daily 2FA / OAuth Session Expiry:** Persistent multi-day API tokens are prohibited — you must complete fresh daily 2FA login every trading day.
4. **Market Price Protection (MPP):** Plain API market orders face conversion to MPP / price-collar protection at most brokers to curb runaway scripts.
5. **Third-Party Vendor Algos:** External vendor black-box software cannot be hosted on retail static IPs; it must be exchange-empanelled and hosted on broker infrastructure. Self-coded open-source code you run strictly for your own account qualifies under the "tech-savvy retail investor" category. *(Verify current rules directly with your broker's compliance desk — this report is not legal advice.)*

### Official Broker API Matrix

| Feature | **Zerodha Kite Connect** | **Upstox API** | **Angel One SmartAPI** | **DhanHQ API** | **FYERS API v3** |
|---|---|---|---|---|---|
| **Official Python SDK** | [`zerodha/pykiteconnect`](https://github.com/zerodha/pykiteconnect) (`v5.2.2`, 2026-09-15, MIT) | [`upstox/upstox-python`](https://github.com/upstox/upstox-python) (`v2.33.0`, 2026-12-21, MIT) | [`angel-one/smartapi-python`](https://github.com/angel-one/smartapi-python) (**last push 2025-05-27**, **no license**) | [`dhan-oss/DhanHQ-py`](https://github.com/dhan-oss/DhanHQ-py) (`v2.3.0`, 2026-10-08, MIT) | `fyers-apiv3` (PyPI, active docs) |
| **Base API Fee** | **Personal:** ₹0 (execution/portfolio only)<br>**Connect:** **₹500/mo** (waived if ≥₹2,000 monthly brokerage via Developer Credits) | **₹0** | **₹0** | **₹0** (Trading APIs) | **₹0** (Standard)<br>**Prime:** **₹499/mo** or **₹4,990/yr** (+18% GST) |
| **Historical + Live Data Fee** | Bundled in **Connect ₹500/mo** *(old separate ₹2,000/mo add-on removed)* | **₹0** (private use) | **₹0** | **₹499/mo + GST** for pro Data APIs (basic quotes free) | **₹0** Standard (5yr daily / 1yr intraday); Prime extends to NSE from 1998 + 2yr expired F&O w/ Greeks |
| **Equity Delivery Brokerage** | ₹0 | ₹0 or up to ₹20 (plan-dependent) | ₹0 | ₹0 | ₹0 |
| **Equity Intraday Brokerage** | `min(₹20, 0.03%)` / order | Up to ₹20 / order | Flat ₹20 / order | `min(₹20, 0.03%)` / order | Flat ₹20 / order (₹15 on Prime) |
| **Demat AMC** | ₹300 + GST/yr (BSDA rules vary) | ₹0 / promo-dependent | Free yr 1, then tariff | ₹0 lifetime (standard retail) | ₹0 (standard) |
| **Order Rate Limits** | Standard retail ≤10 OPS | ~10 req/s, 500/min, 2,000/30min | ~9–10 req/s, 500/min | 10 req/s (7,000/day) | 10 req/s (200/min Std; 500/min Prime) |
| **Data Rate Limits** | Included on Connect | High REST (~25 req/s endpoints) | Hist: 3 req/s, 120/min, 5,000/hr | 5 req/s (100k/day); Option chain 1 req/3s | Std: 5/s, 50/min, 5,000/day; Prime: 10/s, 500/min, 500k/day |
| **WebSocket Support** | Yes (Connect plan) | Yes | Yes | Yes (up to 20–200 level depth on Pro) | Yes (100 symbols Std; 5,000 Prime) |
| **Sandbox / Paper Mode** | Use OpenAlgo Analyzer | Official Developer Sandbox | None native (DIY / OpenAlgo) | **Yes — Native Dhan Sandbox** | Use OpenAlgo Analyzer |
| **Static IP Required?** | **Yes** (orders) | **Yes** (orders) | **Yes** (orders) | **Yes** (orders) | **Yes** (Algo App type) |
| **OpenAlgo Native Plugin?** | **Yes** (`zerodha`) | **Yes** (`upstox`) | **Yes** (`angel`) | **Yes** (`dhan`, `dhan_sandbox`) | **Yes** (`fyers`) |

> **Best Zero-Monthly-API-Fee Combo for India:**
> * **Single-broker simplest path:** **Dhan (Live + Sandbox)** for ₹0 API execution + ₹0 OpenAlgo Analyzer paper testing (or **FYERS Standard** for ₹0 data + execution), OR
> * **Dual-broker classic combo:** **FYERS Standard (₹0 live quotes/historical/WebSocket)** + **Zerodha Personal (₹0 execution, `min(₹20, 0.03%)` intraday brokerage, best stability/docs)**.

---

## 6. Best Overall Recommendation

**Primary Repository:** **[`marketcalls/openalgo`](https://github.com/marketcalls/openalgo) (`v2.0.4.4`, AGPL-3.0)**

Why it beats every other candidate specifically for **India + INR + real execution**:
1. Only actively maintained open-source trading platform built **first-class for NSE/BSE/NFO, IST scheduling, INR portfolio/delivery costs, and 40 broker plugins** (including Zerodha, Dhan Live + Sandbox, Fyers, Upstox, Angel One, Shoonya).
2. Ships **all three layers in one self-hosted stack**: unified REST/WebSocket broker engine, **built-in human-approved AI Agent (`/agent` via Agno + LiteLLM)**, and **₹1 Crore isolated Analyzer Mode** for realistic paper trading.
3. Explicitly enforces **human approval on every AI-initiated order**, plus **Semi-Auto Action Center**, Argon2 + Fernet + TOTP security, and DuckDB historical storage (`Historify`).
4. Runs on tiny hardware (**2 GB RAM, 1 vCPU, 1 GB disk, Python 3.12+**), fitting on a cheap Indian-region VPS with a static IP.

**Optional Companion Integrations (Modular Add-Ons — Not Mandatory on Day 1):**
* **Offline Strategy R&D:** `vectorbt` or `microsoft/qlib` (for NSE daily swing factor testing, exporting plain rules/signals into OpenAlgo `/python`).
* **Dedicated Chart Analyst / Extra RiskGuard:** `marketcalls/TradingAgent` (after patching `MAX_ORDER_PCT_OF_FUNDS` to **fail closed** instead of fail open on funds/margin API errors!).

---

## 7. Recommended Technical Architecture (Single vs. Multi-Agent)

**Should you build a multi-agent LLM swarm or a simpler hybrid architecture?**  
**Use a deterministic single-pipeline core + at most one scoped LLM Research/Co-Pilot agent.** Multi-agent bull/bear debates (like TradingAgents or `india-trade-cli`) cost 8–11 LLM calls per ticker, add minutes of latency, hallucinate consensus, and showed zero live-money advantage over deterministic rules in Alpha Arena / 2026 benchmarks.

```mermaid
flowchart TD
    subgraph DATA["1. Market Data Layer (IST / INR)"]
        BWS["Broker WebSocket + REST (FYERS Free / Dhan / Kite Connect)"]
        HIST["DuckDB Historify (NSE EOD & Intraday OHLCV)"]
        NEWS["Exchange Filings / NSE Corporate Actions / News"]
    end

    subgraph BRAIN["2. Decoupled Decision Layer"]
        QUANT["Deterministic Quant Strategy Engine (OpenAlgo /python)<br/>Momentum / Mean-Reversion / Volatility Sizing"]
        AI["Scoped AI Research Agent (OpenAlgo /agent via LiteLLM)<br/>Summaries, News Sentiment, Earnings Flags — NO Direct Orders"]
    end

    subgraph RISK["3. Hard Risk Gate (Deterministic Code Only)"]
        RG["Kill Switch (data/KILL) | Max Daily Loss ₹ | Max Exposure %<br/>Duplicate Order Block (10s) | Price Collar | Allowlist (EQ/ETF Only)"]
        HITL["Human Approval Gate (Action Center Semi-Auto / Telegram)<br/>EXPLICIT APPROVAL REQUIRED FOR LIVE ORDERS"]
    end

    subgraph EXEC["4. Execution & Monitoring (Static IP VPS)"]
        MODE{"Mode Switch"}
        PAPER["API Analyzer Mode (₹1 Cr Sandbox DB)"]
        LIVE["Live Broker Adapter (Zerodha / Dhan / Fyers)<br/>Broker-Side SL Orders + 10 OPS Cap"]
        MON["Portfolio Monitor + SQLite Audit Log + Telegram Alerts + Reconciler"]
    end

    BWS --> HIST
    BWS --> QUANT
    HIST --> QUANT
    NEWS --> AI
    BWS --> AI
    AI -. "Advisory Regime Tag / Briefing" .-> QUANT
    QUANT --> RG
    AI -. "Order Proposal Only" .-> HITL
    RG --> HITL
    HITL --> MODE
    MODE -- "Default" --> PAPER
    MODE -- "Explicit Live Enable" --> LIVE
    PAPER --> MON
    LIVE --> MON
```

**Design principle borrowed from FinRobot V2:** *"Numbers are code-calculated. Narratives are LLM-assisted. Every live order is human-approved and risk-gated by deterministic Python."*

---

## 8. INR Budget & Cost Analysis (NSE Cash Equities)

### Statutory NSE Cost Formula Verified (2026)

* **Equity Delivery (₹0 brokerage brokers — Zerodha, Dhan, Angel One, Fyers):** STT `0.1%` buy + `0.1%` sell (`0.2%` RT) + Stamp Duty `0.015%` buy + NSE Exchange Txn `~0.00307%` both legs + SEBI `₹10/crore` (`0.0001%`) both legs + `18% GST` on (Exchange + SEBI) + **DP Charge `~₹13 + 18% GST = ₹15.34` per scrip on sell**.
* **Equity Intraday (Zerodha/Dhan `min(₹20, 0.03%)` per leg):** Brokerage both legs + STT `0.025%` sell only + Stamp Duty `0.003%` buy only + Exchange `~0.00307%` both legs + SEBI + `18% GST` on (Brokerage + Exchange + SEBI); **₹0 DP charge**. *(Note: Angel One/Upstox/Fyers flat ₹20/order brokers charge ~₹47.20 RT on small trades — prohibitive below ₹50K!)*

### Computed Round-Trip Cost Table (Before Slippage)

| Position Size (₹) | Delivery Round-Trip Cost | Delivery % Hurdle | Intraday RT (`min(₹20, 0.03%)`) | Intraday % Hurdle | Intraday RT (Flat ₹20/order) |
|---:|---:|---:|---:|---:|---:|
| **₹1,000** | ₹17.56 | **1.76%** | ₹1.06 | 0.11% | **₹47.20 (4.72%)** |
| **₹2,500** | ₹20.90 | **0.84%** | ₹2.66 | 0.11% | **₹47.20 (1.89%)** |
| **₹5,000** | ₹26.46 | **0.53%** | ₹5.31 | 0.11% | **₹47.20 (0.94%)** |
| **₹10,000** | ₹37.59 | **0.38%** | ₹10.63 | 0.11% | **₹47.20 (0.47%)** |
| **₹25,000** | ₹70.96 | **0.28%** | ₹26.57 | 0.11% | **₹47.20 (0.19%)** |
| **₹50,000** | ₹126.58 | **0.25%** | ₹53.14 | 0.11% | **₹47.20 (0.09%)** |
| **₹1,00,000** | ₹237.82 | **0.24%** | ₹82.68 | 0.08% | **₹47.20 (0.05%)** |

### Practical Deployment Tiers

| Total Capital | Practical Strategies | Position Sizing (No Leverage) | Diversification | Est. Monthly Infra Cost* | Max Daily Loss Cap (1–1.5%) | Suitability Verdict |
|---|---|---|---|---|---|---|
| **₹5,000** | **Paper trading only**, or 1–2 liquid ETFs (`NIFTYBEES`) held weeks/months | Max ₹2,500/pos (even 1 trade hits 0.84% DP drag) | Very poor (1–2 names) | ₹0 local / ₹350–₹600 VPS (= **7–12%/mo drag!**) | ₹75/day | **Not viable for paid VPS or active trading.** Paper-trade + save capital. |
| **₹10,000** | Monthly/weekly ETF or 2-stock swing (cash delivery only) | ₹5,000/pos (0.53% cost hurdle before slippage) | Poor (max 2 positions) | ₹0 (Free tier VPS / local) to ₹500 (= **5%/mo!**) | ₹150/day | **Learning / micro-live test only.** Keep API & LLM costs ₹0 (Ollama/free tier). |
| **₹25,000** | Slow swing (holding 1–6 weeks) on liquid Nifty 50 / Nifty Next 50 stocks & ETFs | 2–3 positions @ ₹8K–₹12K (≤40% single stock) | Low–Moderate (3 names) | ₹0–₹500/mo (2%/mo max if paid VPS) | ₹350/day | **Minimum viable live swing test bed** *only* with free APIs + free/local LLM. |
| **₹50,000** | Swing momentum / mean-reversion EOD strategies; low-turnover ETF rotation | 4–5 positions @ ₹10K–₹12.5K (≤25% each) | Moderate (4–5 names) | ₹0–₹500/mo (~1%/mo) | ₹750/day | **Practical entry point** for careful live validation in cash equities. |
| **₹1,00,000** | Multi-stock Nifty 100 swing + optional liquid intraday tests (`min(₹20,0.03%)` broker) | 5–8 positions @ ₹12.5K–₹20K (≤20% each; 1–1.5% capital risk/trade via stop-loss) | Good (5–8 names) | ₹350–₹1,000/mo (~0.35–1%/mo) | ₹1,500/day | **Solid retail automation tier** — absorbs DP/tax/infra overhead cleanly. |

*\*Assumes free broker APIs (FYERS Standard / Dhan Trading) and local Ollama or free-tier Gemini Flash. Add ₹500/mo if subscribing to Kite Connect or ₹589/mo incl. GST if using Dhan Pro Data / FYERS Prime.*

### Non-Negotiable Risk Controls (Hardcoded, Never LLM-Controlled)
* No leverage / MTF / F&O enabled by default (NSE `EQ` + liquid ETFs allowlist only).
* No martingale, no doubling after losses, no uncontrolled averaging down.
* Hard per-trade risk ≤ **1%–1.5% of total INR capital** using broker-side `SL` / `GTT` orders (survives bot crash/Wi-Fi loss).
* Hard **daily loss kill switch** (`data/KILL` + auto-halt after max daily drawdown or consecutive losses).
* Hard **duplicate-order suppression** (≥10s cooldown on identical symbol/side/qty) and **limit-price fat-finger collar** (reject orders >5% away from LTP for cash equities; tighten from TradingAgent's 20% default).
* Full JSONL/SQLite audit logs + daily broker position/contract-note reconciliation.

---

## 9. Installation & Deployment Guide (Verified Against Official Repo)

> [!CAUTION]
> **Live order execution is NOT enabled below.** Keep OpenAlgo in **Analyzer Mode** and `REQUIRE_ANALYZER_MODE=true` throughout setup and paper trading. Never commit `.env` or paste broker secrets/TOTP keys into chats.

### Step 1 — Prerequisites
* **OS:** Linux VPS (Ubuntu 22.04/24.04 with **static IPv4** for live orders) or local Windows/macOS for **paper trading / dev**.
* **Hardware:** Minimum **2 GB RAM** (or 0.5 GB + 2 GB swap), 1 vCPU, 1 GB disk (`openalgo` README). For local Ollama LLM add 8–16 GB RAM.
* **Software:** Python `>=3.12` (`pyproject.toml` verified), `uv`, `git`. *(Your machine already has Python `3.14.2`, `uv 0.5.9`, `git 2.53.0`, Node `v24.13.0`.)*

### Step 2 — Install OpenAlgo (`marketcalls/openalgo`)

Exact commands from the official README:

```bash
# Clone the official repository
git clone --filter=blob:none https://github.com/marketcalls/openalgo.git
cd openalgo

# Install uv if not already present (skip on this PC — uv 0.5.9 already installed)
# pip install uv

# Launch OpenAlgo (first run auto-creates .env with fresh random APP_KEY, API_KEY_PEPPER, FERNET_SALT)
uv run app.py
```

Open **`http://127.0.0.1:5000`** in your browser.
* Create your admin account (Argon2 password + **enable TOTP 2FA**).
* Keep `FLASK_DEBUG='False'` and `FLASK_HOST_IP='127.0.0.1'` (or place behind an HTTPS reverse proxy like Caddy/Nginx on a VPS).
* **Critical:** Always preserve `.env` alongside `db/` — losing `API_KEY_PEPPER` or `FERNET_SALT` invalidates encrypted broker tokens!

### Step 3 — Configure Broker (Sandbox / Paper First)
1. In the OpenAlgo web UI, open **Broker Configuration** (do NOT put secrets in git).
2. Start with **`dhan_sandbox`** (or configure **FYERS Standard** / **Zerodha Personal** with **Analyzer Mode ON** — unmistakable distinct Analyzer UI theme).
3. Register your VPS/static IPv4 in your broker developer portal **only when preparing for live testing** (remember the 1-week IP lock-in rule!).
4. Check `http://127.0.0.1:5000/health/status` (note from OpenAlgo's Nov 2026 audit: `/health` returns HTML, `/health/status` returns JSON status).

### Step 4 — Configure AI Model (Optional Co-Pilot)
Inside OpenAlgo `/agent` settings (keys are encrypted in OpenAlgo's SQLite DB, not written to plaintext config files):
* **Lowest cost / local:** **Ollama** (e.g., Qwen/Llama local model on `http://127.0.0.1:11434`, ₹0 API cost, private).
* **Best value cloud:** **Gemini 2.5 Flash / Lite** or **DeepSeek** via LiteLLM API key (set OpenAlgo's **monthly spend limit** added in `v2.0.4.1`!).
* Keep **every order tool behind manual Approval** and **Action Center = Semi-Auto Mode**.

### Step 5 — Optional Companion (`marketcalls/TradingAgent`)
*(Only if you want the separate `/charts` analyst UI + 4-layer `RiskGuard`.)*

```bash
git clone https://github.com/marketcalls/TradingAgent
cd TradingAgent
cp .env.example .env
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

Set in `.env` (keep `REQUIRE_ANALYZER_MODE=true` and `TRADING_ENABLED=false` initially!):
```env
OPENALGO_API_KEY=<from_openalgo_web_ui>
LITELLM_API_KEY=<empty_for_ollama_or_your_provider_key>
TRADING_ENABLED=false
REQUIRE_ANALYZER_MODE=true
MAX_ORDER_VALUE=10000
MAX_ORDER_QUANTITY=50
```

Run in two terminals:
```bash
# Terminal 1
cd backend && python -m uvicorn app.main:app --port 8088
# Terminal 2
cd frontend && npm run dev
```
Open `http://localhost:5173` (use `localhost`, not `127.0.0.1`, per official README). Stop instantly anytime with `touch data/KILL`.

**Patch before live use:** In `marketcalls/TradingAgent`, the README warns its affordability check *fails open* if margin/funds lookup errors — edit that check to **fail closed** (reject order on API failure).

### Step 6 — Logging, Monitoring & Troubleshooting
* **Databases created by OpenAlgo:** `db/openalgo.db`, `db/latency.db`, `db/logs.db`, `db/health.db`, `db/sandbox.db`, and `db/historify.duckdb`.
* **Alerts:** Connect the built-in **Telegram Bot** for order confirmations, daily P&L, and errors.
* **Common pitfalls:**
  * *Morning login failed:* Broker tokens expire daily (~03:00 IST); complete fresh daily 2FA login before 09:00 IST.
  * *Port 5000 conflict:* Change `FLASK_PORT` in `.env` and update `REDIRECT_URL` accordingly.
  * *Orders rejected on live:* Check static IPv4 (`curl api.ipify.org`) matches your broker developer console.

---

## 10. Testing & Validation Roadmap (Mandatory Gates Before Real Money)

A positive backtest is **never** sufficient proof. Require every gate below sequentially:

| Stage | Test / Check | Minimum Pass Criteria |
|---|---|---|
| **1. Historical Backtest** | Vectorized/event-driven NSE Nifty 100 / ETF backtest (≥5–10 years, survivorship-bias-free if possible) including **exact Indian STT, stamp duty, exchange, GST, DP ₹15.34** | Positive net expectancy after costs **and** 0.15%–0.25% assumed slippage per side; beats simple NIFTYBEES buy-and-hold on risk-adjusted basis (Calmar/Sharpe) |
| **2. Out-of-Sample & Walk-Forward** | Split data into rolling train/test windows across bull (2023–24), correction/sideways (2022/2025), and crash regimes (2020) | Out-of-sample profit factor ≥ `1.25`, max drawdown ≤ `15%`, parameters stable (not brittle knife-edge peaks) |
| **3. Failure & Fault-Injection Testing** | Simulate: duplicate signals (<10s), disconnected WebSocket, HTTP 429 rate limits, invalid symbol (e.g. post-demerger rename), funds API timeout, `data/KILL` file | Zero duplicate orders sent; clean reconnection; funds API timeout **rejects** order (fail closed); kill switch halts all orders immediately |
| **4. Paper Trading (OpenAlgo Analyzer)** | Run uninterrupted for **60–90 trading days** (~3–4 months) on live market feeds, realistic fill model (never mid-price!) | Tracked paper fills match expected signals; zero unhandled exceptions; zero orphaned/unreconciled positions; net simulated PnL positive after real cost model |
| **5. Micro-Live Trial** | Single strategy, `EQ`/ETF cash only, **no leverage**, `₹5K–₹15K` risk budget, broker-side SL orders, **100% human approval** | ≥30 real trades where live slippage vs Analyzer matches within tolerance, daily contract notes reconcile to the paisa with OpenAlgo logs |

---

## 11. Operational, Financial, Technical & Regulatory Risks

* **Financial:** Strategy alpha decay, regime shifts (models trained in bull markets bleeding in choppy/bear markets), overnight gap-down jumping past stop-loss orders, DP/STT drag destroying high-turnover small accounts.
* **Technical:** OpenAlgo daily token expiry (~03:00 IST), documented occasional latency spikes (e.g., `#2871`) and MTM discrepancies (`#2464`), broker API outages/429 blocks (FYERS can block for the day after >3 per-minute breaches!), WebSocket tick-storm disconnects, Windows sleep/Wi-Fi drops if not on VPS.
* **AI-Specific:** LLM hallucinations of symbols/prices, prompt sensitivity, overtrading, silent failure of JSON/tool outputs, look-ahead contamination in backtests, recurring token costs erasing micro-account returns.
* **Security:** Past committed API keys in OpenAlgo history (`v2.0.4.1` fixed — rotate any old keys!), `FLASK_DEBUG=True` RCE risk if accidentally exposed, credential leakage via `.env` or third-party cloud LLM prompts, unauthenticated local ports. Keep everything bound to `127.0.0.1` or behind HTTPS + firewall + TOTP 2FA.
* **Regulatory (India / SEBI):** Mandatory static IP enforcement (since 1 April 2026), 10 OPS cap, daily 2FA, ban on hosting third-party black-box algos on retail static IPs, and tax treatment (speculative intraday business income vs STCG/LTCG for delivery; audit thresholds for turnover). Consult a SEBI-registered advisor / CA before scaling capital.

---

## 12. Final Verdict

| Question | Direct, Evidence-Based Answer |
|---|---|
| **Which GitHub repository should I use?** | **[`marketcalls/openalgo`](https://github.com/marketcalls/openalgo)** (`v2.0.4.4`, AGPL-3.0). Optionally add [`marketcalls/TradingAgent`](https://github.com/marketcalls/TradingAgent) (after patching fail-open funds checks) for extra `RiskGuard` + chart analyst tooling. |
| **Which Indian broker should I integrate?** | **Dhan (Live + Sandbox)** for ₹0 API + native sandbox testing, OR **FYERS Standard (₹0 data) + Zerodha Personal (₹0 execution, `min(₹20, 0.03%)` intraday)** for the best zero-monthly-API-fee dual-broker setup. |
| **Which AI model should power the agent?** | **Research/Co-Pilot only:** **Ollama (local, ₹0)** for privacy & zero cost, or **Gemini Flash / DeepSeek** via LiteLLM with a hard monthly spend cap. Do **not** let any LLM fire live orders autonomously. |
| **Which trading strategy should I initially test?** | **Low-turnover NSE Cash Equity / ETF Swing** (e.g., NIFTYBEES / Nifty 100 20–50 day trend/momentum or RSI(2) mean-reversion pullbacks, holding 1–6 weeks) to minimize DP charge (`₹15.34`/sell) and STT drag (`0.2%` RT). Keep F&O OFF. |
| **Estimated setup cost?** | **₹0** for software, open-source stack, and Analyzer/paper trading on your existing PC (broker account opening ₹0 on most discount brokers). |
| **Estimated monthly operating cost?** | **₹0/mo** (paper trading locally + free APIs + Ollama/free LLM tier). **₹350–₹600/mo** for a static-IP VPS (or ₹0 on Oracle Cloud Always Free) when going live; optional **+₹500/mo** if upgrading to Zerodha Connect or Dhan Pro Data / FYERS Prime. |
| **How much capital is required?** | **₹0** to validate in paper trading for 60–90 trading days. **₹25,000 minimum** (ideally **₹50,000–₹1,00,000**) for realistic live swing trading in INR cash equities where DP charges, taxes, and VPS costs don't overwhelm expected returns. |
| **What can be automated?** | Market data ingestion (DuckDB), technical indicator calculation, backtesting, news/filing summarization, trade signal scanning, risk-check validation, journaling/audit logs, broker-side SL/GTT monitoring, and Telegram alerts. |
| **What must remain under human approval?** | Daily 2FA broker login, switching from **Analyzer Mode → Live Mode**, **approving every live order** (Semi-Auto Action Center), modifying capital/risk limits or denylist/allowlist, removing `data/KILL`, and weekly reconciliation against official broker contract notes. |

---

## Primary Sources Cited

* **Agent Reach & Disambiguation:** [`Panniantong/Agent-Reach`](https://github.com/Panniantong/Agent-Reach) (`v1.6.3`), [`assafelovic/gpt-researcher`](https://github.com/assafelovic/gpt-researcher) (`assafelovic/agent-reach` verified HTTP 404).
* **GitHub Repositories:** [`marketcalls/openalgo`](https://github.com/marketcalls/openalgo), [`marketcalls/TradingAgent`](https://github.com/marketcalls/TradingAgent), [`QuantConnect/Lean`](https://github.com/QuantConnect/Lean), [`QuantConnect/Lean.Brokerages.Zerodha`](https://github.com/QuantConnect/Lean.Brokerages.Zerodha), [`hopit-ai/india-trade-cli`](https://github.com/hopit-ai/india-trade-cli), [`nautechsystems/nautilus_trader`](https://github.com/nautechsystems/nautilus_trader), [`microsoft/qlib`](https://github.com/microsoft/qlib), [`microsoft/RD-Agent`](https://github.com/microsoft/RD-Agent), [`TauricResearch/TradingAgents`](https://github.com/TauricResearch/TradingAgents), [`AI4Finance-Foundation/FinRobot`](https://github.com/AI4Finance-Foundation/FinRobot), [`AI4Finance-Foundation/FinRL`](https://github.com/AI4Finance-Foundation/FinRL), [`AI4Finance-Foundation/FinRL-Trading`](https://github.com/AI4Finance-Foundation/FinRL-Trading), [`virattt/ai-hedge-fund`](https://github.com/virattt/ai-hedge-fund), [`freqtrade/freqtrade`](https://github.com/freqtrade/freqtrade), [`jesse-ai/jesse`](https://github.com/jesse-ai/jesse), [`mementum/backtrader`](https://github.com/mementum/backtrader), [`ZhuLinsen/daily_stock_analysis`](https://github.com/ZhuLinsen/daily_stock_analysis), [`NoFxAiOS/nofx`](https://github.com/NoFxAiOS/nofx), [`vnpy/vnpy`](https://github.com/vnpy/vnpy), [`polakowo/vectorbt`](https://github.com/polakowo/vectorbt), [`kernc/backtesting.py`](https://github.com/kernc/backtesting.py).
* **Academic & Live Benchmark Evidence:** [TradingAgents `arXiv:2412.20138v6`](https://arxiv.org/html/2412.20138v6), [Alchmai 2026 Review of 44 LLM Trading Models / 2,527 Trades](https://www.alchmai.com/blog/llm-trading-arenas-2026-results-44-models-2527-trades-what-they-prove).
* **Reddit Discussions:** [LLM Bot Negative Results](https://www.reddit.com/r/Trading/comments/1u8cunp/negative_results_my_ai_trading_bot_has_no_edge/), [Fill Quality & Slippage](https://www.reddit.com/r/algotrading/comments/1rvk302/i_built_a_fill_quality_tracker_and_discovered/), [1-Yr Verified Indian Account](https://www.reddit.com/r/IndiaAlgoTrading/comments/1v0yyg5/one_year_trading_account_verified_performance/), [Non-Crypto Freqtrade Alternatives](https://www.reddit.com/r/algotrading/comments/1vv840w/similar_to_freqtrade_for_non_crypto_markets/), [OpenAlgo Origin](https://www.reddit.com/r/IndiaAlgoTrading/comments/1r4unf4/how_i_accidentally_built_an_opensource_algo/), [OpenAlgo Feedback](https://www.reddit.com/r/IndiaAlgoTrading/comments/1mrkhzc/openalgo/), [SEBI Static IP Rules](https://www.reddit.com/r/IndiaAlgoTrading/comments/1mdd4io/sebi_order_and_static_ip_for_algo_trades/), [Indian Broker Comparison](https://www.reddit.com/r/IndiaAlgoTrading/comments/1fgl21k/brokers_for_algo/), [First Algo Attempt & Guardrails](https://www.reddit.com/r/IndiaAlgoTrading/comments/1yj340b/my_first_algo_trading_attempt/), [Profitable Bot >1 Yr](https://www.reddit.com/r/algotrading/comments/uetuji/does_anyone_have_a_profitable_bot_for_over_at/), [AI in Algo Workflow](https://www.reddit.com/r/algotrading/comments/1sn0yyg/has_ai_actually_helped_your_algo_trading_workflow/), [FinRL Bias](https://www.reddit.com/r/algotrading/comments/1ddk0l9/is_there_a_bias_in_finrl/), [Algotrading Profitability Reality](https://www.reddit.com/r/algotrading/comments/1yo4fet/how_profitable_can_algotrading_be/).
* **Broker Official SDKs:** [`zerodha/pykiteconnect`](https://github.com/zerodha/pykiteconnect), [`upstox/upstox-python`](https://github.com/upstox/upstox-python), [`angel-one/smartapi-python`](https://github.com/angel-one/smartapi-python), [`dhan-oss/DhanHQ-py`](https://github.com/dhan-oss/DhanHQ-py).
