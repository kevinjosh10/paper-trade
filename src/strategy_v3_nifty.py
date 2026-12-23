"""Strategy v3: Broader Nifty 30 Momentum Rotation — Monthly vs Quarterly (INR).

STRICTLY PAPER TRADING / BACKTEST ONLY — NO BROKER KEYS, NO LIVE ORDERS.
"""

from __future__ import annotations

import pandas as pd
import numpy as np

from costs import delivery_buy_cost, delivery_sell_cost
from paper_engine import download_data

NIFTY_30 = [
    "NIFTYBEES.NS",
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS",
    "SBIN.NS", "ITC.NS", "LT.NS", "BHARTIARTL.NS", "KOTAKBANK.NS",
    "AXISBANK.NS", "HINDUNILVR.NS", "BAJFINANCE.NS", "MARUTI.NS", "SUNPHARMA.NS",
    "TITAN.NS", "ASIANPAINT.NS", "M&M.NS", "NTPC.NS", "POWERGRID.NS",
    "ULTRACEMCO.NS", "WIPRO.NS", "HCLTECH.NS", "NESTLEIND.NS", "JSWSTEEL.NS",
    "TATASTEEL.NS", "ONGC.NS", "COALINDIA.NS", "ADANIENT.NS",
]


def backtest_rotation(
    close_df: pd.DataFrame,
    initial_capital: float = 50_000.0,
    top_k: int = 5,
    lookback_days: int = 126,
    trend_sma: int = 100,
    rebal_months: int = 1,
    slippage_pct: float = 0.001,
) -> dict:
    mom_df = close_df / close_df.shift(lookback_days) - 1.0
    sma_df = close_df.rolling(trend_sma).mean()
    dates = close_df.index

    rebal_dates = set()
    last_bucket = None
    for i, dt in enumerate(dates):
        bucket = (dt.year, (dt.month - 1) // rebal_months)
        if bucket != last_bucket:
            if i >= lookback_days:
                rebal_dates.add(dt)
            last_bucket = bucket

    cash = initial_capital
    positions: dict[str, dict] = {}
    trades = []
    eq_vals = []

    for dt in dates:
        if dt in rebal_dates:
            scores = []
            for sym in close_df.columns:
                if sym == "NIFTYBEES.NS":
                    continue
                m, c, s = mom_df.loc[dt, sym], close_df.loc[dt, sym], sma_df.loc[dt, sym]
                if pd.notna(m) and pd.notna(c) and pd.notna(s) and m > 0 and c > s:
                    scores.append((float(m), sym))
            scores.sort(reverse=True)
            targets = [sym for _, sym in scores[:top_k]]

            for sym in list(positions.keys()):
                if sym not in targets:
                    pos = positions.pop(sym)
                    px = float(close_df.loc[dt, sym])
                    sv = px * pos["qty"]
                    sc = delivery_sell_cost(sv, slippage_pct=slippage_pct)
                    gross = (px - pos["entry_price"]) * pos["qty"]
                    tot_cost = pos["entry_cost"] + sc["total"]
                    cash += sv - sc["total"]
                    trades.append({"gross": gross, "cost": tot_cost, "net": gross - tot_cost})

            total_eq = cash + sum(p["qty"] * float(close_df.loc[dt, s]) for s, p in positions.items())
            slot = total_eq / top_k

            for sym in targets:
                if sym in positions:
                    continue
                px = float(close_df.loc[dt, sym])
                if np.isnan(px) or px <= 0:
                    continue
                qty = int(min(cash, slot) // (px * 1.003))
                if qty <= 0:
                    continue
                bv = qty * px
                bc = delivery_buy_cost(bv, slippage_pct=slippage_pct)
                if bv + bc["total"] > cash:
                    continue
                cash -= bv + bc["total"]
                positions[sym] = {"qty": qty, "entry_price": px, "entry_cost": bc["total"]}

        mtm = cash + sum(p["qty"] * float(close_df.loc[dt, s]) for s, p in positions.items())
        eq_vals.append(mtm)

    eq = pd.Series(eq_vals, index=dates)
    final_eq = float(eq.iloc[-1])
    ret_pct = (final_eq - initial_capital) / initial_capital * 100
    max_dd = float(((eq - eq.cummax()) / eq.cummax()).min() * 100)
    wins = sum(1 for t in trades if t["net"] > 0)
    return {
        "final_eq": final_eq,
        "ret_pct": ret_pct,
        "max_dd": max_dd,
        "trades": len(trades),
        "win_rate": (wins / len(trades) * 100) if trades else 0.0,
        "gross": sum(t["gross"] for t in trades),
        "costs": sum(t["cost"] for t in trades),
        "net": sum(t["net"] for t in trades),
    }


if __name__ == "__main__":
    print(f"Downloading {len(NIFTY_30)} NSE tickers (5y, daily)...")
    data = download_data(NIFTY_30, "5y")
    close_df = pd.DataFrame({s: df["Close"] for s, df in data.items()}).dropna(how="all").ffill()
    b = close_df["NIFTYBEES.NS"].dropna()
    bench = (float(b.iloc[-1]) - float(b.iloc[0])) / float(b.iloc[0]) * 100

    print(f"\nPeriod: {close_df.index[0].strftime('%Y-%m-%d')} -> {close_df.index[-1].strftime('%Y-%m-%d')}")
    print(f"Tickers loaded: {len(close_df.columns)} | NIFTYBEES B&H: {bench:+.2f}%\n")
    print(f"{'Variant':26s} | {'Final Equity':>12s} | {'Return':>8s} | {'MaxDD':>7s} | {'Trades':>6s} | {'Win%':>6s} | {'Costs':>9s} | {'Net Closed':>10s}")
    print("-" * 105)
    for label, rm, tk in [
        ("Monthly   Top-5 (6M Mom)", 1, 5),
        ("Monthly   Top-3 (6M Mom)", 1, 3),
        ("Quarterly Top-5 (6M Mom)", 3, 5),
        ("Quarterly Top-3 (6M Mom)", 3, 3),
    ]:
        r = backtest_rotation(close_df, initial_capital=50_000.0, top_k=tk, rebal_months=rm)
        print(
            f"{label:26s} | Rs.{r['final_eq']:9,.0f} | {r['ret_pct']:+7.2f}% | {r['max_dd']:6.2f}% | "
            f"{r['trades']:6d} | {r['win_rate']:5.1f}% | Rs.{r['costs']:6,.0f} | Rs.{r['net']:7,.0f}"
        )
