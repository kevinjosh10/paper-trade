"""Generate daily NSE paper-trading signal report (Dual-ETF + Risk-Adj Momentum).

STRICTLY READ-ONLY ANALYSIS — NO BROKER KEYS, NO LIVE ORDERS.
Writes summary to data/latest_signal.md and prints to stdout.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from paper_engine import download_data
from strategy_v5_final import UNIVERSE_V5

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent
OUT_MD = ROOT / "data" / "latest_signal.md"


def main() -> None:
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    print(f"Downloading {len(UNIVERSE_V5)} NSE tickers (1y, daily)...")
    data = download_data(UNIVERSE_V5, "1y")
    close_df = pd.DataFrame({s: df["Close"] for s, df in data.items()}).dropna(how="all").ffill()

    nifty = close_df["NIFTYBEES.NS"].dropna()
    gold = close_df["GOLDBEES.NS"].dropna()

    n_ltp = float(nifty.iloc[-1])
    g_ltp = float(gold.iloc[-1])
    n_mom = (n_ltp / float(nifty.iloc[-127]) - 1.0) * 100
    g_mom = (g_ltp / float(gold.iloc[-127]) - 1.0) * 100
    n_sma200 = float(nifty.rolling(200).mean().iloc[-1])
    regime = "RISK-ON" if n_ltp > n_sma200 else "RISK-OFF"
    dual_winner = "NIFTYBEES.NS" if n_mom >= g_mom else "GOLDBEES.NS"

    # Risk-adjusted 6M momentum leaders (exclude ETFs)
    ret_df = close_df.pct_change()
    mom_df = close_df / close_df.shift(126) - 1.0
    vol_df = ret_df.rolling(126).std() * np.sqrt(252)
    sma100_df = close_df.rolling(100).mean()

    leaders = []
    for sym in close_df.columns:
        if sym in ("NIFTYBEES.NS", "GOLDBEES.NS"):
            continue
        c = close_df[sym].iloc[-1]
        m = mom_df[sym].iloc[-1]
        v = vol_df[sym].iloc[-1]
        s = sma100_df[sym].iloc[-1]
        if pd.notna(c) and pd.notna(m) and pd.notna(v) and pd.notna(s) and v > 0 and m > 0 and c > s:
            leaders.append((float(m / v), sym, float(c), float(m * 100), float(v * 100)))
    leaders.sort(reverse=True)
    top5 = leaders[:5]

    lines = [
        "# Daily NSE Paper-Trading Signal",
        "",
        f"**Updated:** {now_ist}  ",
        "**Mode:** Paper Trading Only (zero live orders, zero broker keys)",
        "",
        "## 1. Dual-ETF Signal (`NIFTYBEES` vs `GOLDBEES`)",
        "",
        "| ETF | Latest Close (₹) | 6M Return |",
        "|---|---:|---:|",
        f"| `NIFTYBEES.NS` | ₹{n_ltp:,.2f} | {n_mom:+.2f}% |",
        f"| `GOLDBEES.NS` | ₹{g_ltp:,.2f} | {g_mom:+.2f}% |",
        "",
        f"* **Active Dual-ETF Signal:** **HOLD `{dual_winner}`**",
        f"* **Nifty 50 Regime (`NIFTYBEES` vs `SMA200` ₹{n_sma200:,.2f}):** **`{regime}`**",
        "",
        "## 2. Top 5 Risk-Adjusted 6M Momentum Leaders (Nifty 30)",
        "",
        "*Filter: 6M Return > 0% and Close > SMA(100). Ranked by 6M Return ÷ Annualized Volatility.*",
        "",
    ]

    if top5:
        lines.append("| Rank | Symbol | Close (₹) | 6M Return | Ann. Vol | Score |")
        lines.append("|---:|---|---:|---:|---:|---:|")
        for idx, (score, sym, px, m_pct, v_pct) in enumerate(top5, 1):
            lines.append(f"| {idx} | `{sym}` | ₹{px:,.2f} | {m_pct:+.2f}% | {v_pct:.1f}% | {score:.2f} |")
    else:
        lines.append("No stocks currently meet the positive momentum + SMA(100) filter.")

    lines.append("")
    md = "\n".join(lines)

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8")
    print(md)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(md + "\n")


if __name__ == "__main__":
    main()
