# paper-trade

**Live Interactive Simulator:** **[https://kevinjosh10.github.io/paper-trade/](https://kevinjosh10.github.io/paper-trade/)**  
**NSE Virtual Paper-Trading Terminal & Cost-Aware Backtesting Suite (INR ₹)**

> **Strictly paper trading & research only.** Zero broker keys, zero live orders, zero real money risked. Every strategy is evaluated net of exact 2026 Indian statutory costs (STT, stamp duty, NSE exchange fees, SEBI fee, 18% GST, `₹15.34` DP charge per delivery sell, and `0.1%` slippage per side).

## Repository Structure

```text
paper-trade/
├── src/
│   ├── costs.py                 # Exact 2026 NSE delivery cost model (INR)
│   ├── sim_cli.py               # Interactive virtual paper-trading terminal (SQLite)
│   ├── paper_engine.py          # Strategy v1: SMA20/50 + RSI(14) swing backtest
│   ├── momentum_rotation.py     # Strategy v2: Monthly 6M momentum (9 blue-chips/ETFs)
│   ├── strategy_v3_nifty.py     # Strategy v3: Nifty 30 Monthly vs Quarterly comparison
│   ├── strategy_v4_regime.py    # Strategy v4: SMA200 regime + Risk-Adj + RSI(2) test
│   └── strategy_v5_final.py     # Strategy v5: Cash/Gold hedge & Dual-ETF rotation
├── data/
│   ├── trades.csv               # Logged closed trades from Strategy v1 backtest
│   └── trades_v2_momentum.csv   # Logged closed trades from Strategy v2 backtest
├── docs/
│   └── indian_ai_trading_agent_research_report.md   # Full 12-section research report
├── requirements.txt
└── .gitignore
```

## Quick Start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Initialize a ₹50,000 virtual account
python src/sim_cli.py init --capital 50000

# Check live Dual-ETF signal (NIFTYBEES.NS vs GOLDBEES.NS)
python src/sim_cli.py signal

# Get a live NSE quote
python src/sim_cli.py quote RELIANCE.NS

# Place virtual CNC delivery buy / sell (with 25% single-stock cap & exact Indian costs)
python src/sim_cli.py buy NIFTYBEES.NS 40 --stop 270
python src/sim_cli.py sell NIFTYBEES.NS 40

# View live portfolio MTM & trade history
python src/sim_cli.py portfolio
python src/sim_cli.py history
```

## Key 5-Year Backtest Results (₹50,000, `2021-12-23` → `2026-12-23`)

All returns below are **net of 2026 Indian statutory taxes, `₹15.34` DP charge per sell, and `0.1%` slippage per side**. Benchmark **`NIFTYBEES.NS` Buy & Hold: `+57.16%`**.

| Strategy | Final Equity | Return | Max DD | Trades | Win% | Total Costs |
|---|---:|---:|---:|---:|---:|---:|
| **Dual-ETF (`NIFTYBEES` vs `GOLDBEES`)** | **₹95,284** | **+90.57%** | −26.07% | 17 | 35.3% | ₹4,313 |
| **Risk-Adj Mom + Liquid Cash (6%)** | ₹72,160 | +44.32% | **−14.80%** | 77 | 44.2% | ₹5,065 |
| **Monthly Top-5 (6M Mom, Nifty 30)** | ₹69,424 | +38.85% | −31.20% | 98 | 45.9% | ₹7,141 |
| **Monthly Top-3 (6M Mom, 9 tickers)** | ₹67,505 | +35.01% | −19.78% | 45 | **48.9%** | ₹4,487 |
| **Strategy v1 (`SMA20/50 + RSI14`)** | ₹43,404 | −13.19% | −20.96% | 191 | 20.9% | ₹12,400 |
| **RSI(2)<10 Dip + SMA200** | ₹14,005 | −71.99% | −72.28% | 894 | 43.8% | ₹46,024 |

*Note: Past backtests do not guarantee future returns. Gold had an unusually strong 2024–2026 rally. Always paper-trade forward before risking real capital.*

## Research Report

See [`docs/indian_ai_trading_agent_research_report.md`](docs/indian_ai_trading_agent_research_report.md) for the full audit of open-source AI trading agents, Indian broker APIs, SEBI April 2026 static IP rules, and INR budget math.
