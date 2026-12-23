"""Strategy v4: Regime-Filtered & Risk-Adjusted Momentum + RSI(2) Mean Reversion (INR).

STRICTLY PAPER TRADING / BACKTEST ONLY — NO BROKER KEYS, NO LIVE ORDERS.
Tests principled improvements (no overfitting) on the same 5-year Nifty 30 dataset
with exact 2026 NSE taxes, Rs. 15.34 DP charge, and 0.1% slippage per side.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from costs import delivery_buy_cost, delivery_sell_cost
from paper_engine import download_data
from strategy_v3_nifty import NIFTY_30


def calc_rsi(series: pd.Series, period: int = 2) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def backtest_regime_momentum(
    close_df: pd.DataFrame,
    initial_capital: float = 50_000.0,
    top_k: int = 5,
    lookback_days: int = 126,
    trend_sma: int = 100,
    regime_filter: bool = True,
    risk_adjusted: bool = False,
    slippage_pct: float = 0.001,
) -> dict:
    ret_df = close_df.pct_change()
    mom_df = close_df / close_df.shift(lookback_days) - 1.0
    vol_df = ret_df.rolling(lookback_days).std() * np.sqrt(252)
    score_df = (mom_df / vol_df.replace(0, np.nan)) if risk_adjusted else mom_df
    sma_df = close_df.rolling(trend_sma).mean()
    nifty = close_df["NIFTYBEES.NS"]
    nifty_sma200 = nifty.rolling(200).mean()

    dates = close_df.index
    rebal_dates = set()
    prev_ym = None
    for i, dt in enumerate(dates):
        ym = (dt.year, dt.month)
        if ym != prev_ym:
            if i >= max(lookback_days, 200):
                rebal_dates.add(dt)
            prev_ym = ym

    cash = initial_capital
    positions: dict[str, dict] = {}
    trades = []
    eq_vals = []

    for dt in dates:
        if dt in rebal_dates:
            risk_on = True
            if regime_filter:
                risk_on = pd.notna(nifty_sma200.loc[dt]) and nifty.loc[dt] > nifty_sma200.loc[dt]

            targets: list[str] = []
            if risk_on:
                scores = []
                for sym in close_df.columns:
                    if sym == "NIFTYBEES.NS":
                        continue
                    sc = score_df.loc[dt, sym]
                    m = mom_df.loc[dt, sym]
                    c = close_df.loc[dt, sym]
                    s = sma_df.loc[dt, sym]
                    if pd.notna(sc) and pd.notna(m) and pd.notna(c) and pd.notna(s) and m > 0 and c > s:
                        scores.append((float(sc), sym))
                scores.sort(reverse=True)
                targets = [sym for _, sym in scores[:top_k]]

            for sym in list(positions.keys()):
                if sym not in targets:
                    pos = positions.pop(sym)
                    px = float(close_df.loc[dt, sym])
                    sv = px * pos["qty"]
                    scost = delivery_sell_cost(sv, slippage_pct=slippage_pct)
                    gross = (px - pos["entry_price"]) * pos["qty"]
                    tot_cost = pos["entry_cost"] + scost["total"]
                    cash += sv - scost["total"]
                    trades.append({"gross": gross, "cost": tot_cost, "net": gross - tot_cost})

            if targets:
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
                    bcost = delivery_buy_cost(bv, slippage_pct=slippage_pct)
                    if bv + bcost["total"] > cash:
                        continue
                    cash -= bv + bcost["total"]
                    positions[sym] = {"qty": qty, "entry_price": px, "entry_cost": bcost["total"]}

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
        "costs": sum(t["cost"] for t in trades),
        "net": sum(t["net"] for t in trades),
    }


def backtest_rsi2_dip(
    close_df: pd.DataFrame,
    initial_capital: float = 50_000.0,
    max_positions: int = 4,
    slippage_pct: float = 0.001,
) -> dict:
    """High-win-rate mean-reversion benchmark: Buy Close > SMA200 & RSI(2) < 10, exit Close > SMA5."""
    rsi2 = close_df.apply(lambda s: calc_rsi(s, 2))
    sma5 = close_df.rolling(5).mean()
    sma200 = close_df.rolling(200).mean()
    dates = close_df.index

    cash = initial_capital
    positions: dict[str, dict] = {}
    trades = []
    eq_vals = []

    for dt in dates:
        # Exits
        for sym in list(positions.keys()):
            c, s5 = close_df.loc[dt, sym], sma5.loc[dt, sym]
            if pd.notna(c) and pd.notna(s5) and c > s5:
                pos = positions.pop(sym)
                px = float(c)
                sv = px * pos["qty"]
                scost = delivery_sell_cost(sv, slippage_pct=slippage_pct)
                gross = (px - pos["entry_price"]) * pos["qty"]
                tot_cost = pos["entry_cost"] + scost["total"]
                cash += sv - scost["total"]
                trades.append({"gross": gross, "cost": tot_cost, "net": gross - tot_cost})

        # Entries
        if len(positions) < max_positions:
            for sym in close_df.columns:
                if len(positions) >= max_positions or sym in positions:
                    continue
                c, r, s200 = close_df.loc[dt, sym], rsi2.loc[dt, sym], sma200.loc[dt, sym]
                if pd.notna(c) and pd.notna(r) and pd.notna(s200) and c > s200 and r < 10:
                    px = float(c)
                    alloc = min(cash, initial_capital / max_positions)
                    qty = int(alloc // (px * 1.003))
                    if qty <= 0:
                        continue
                    bv = qty * px
                    bcost = delivery_buy_cost(bv, slippage_pct=slippage_pct)
                    if bv + bcost["total"] > cash:
                        continue
                    cash -= bv + bcost["total"]
                    positions[sym] = {"qty": qty, "entry_price": px, "entry_cost": bcost["total"]}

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
    print(f"NIFTYBEES B&H: {bench:+.2f}%\n")
    print(f"{'Strategy':32s} | {'Final Eq':>10s} | {'Return':>8s} | {'MaxDD':>7s} | {'Trades':>6s} | {'Win%':>6s} | {'Costs':>9s} | {'Net Closed':>10s}")
    print("-" * 112)
    rows = [
        ("Mom Top-5 + SMA200 Regime", backtest_regime_momentum(close_df, regime_filter=True, risk_adjusted=False)),
        ("Risk-Adj Mom + SMA200 Regime", backtest_regime_momentum(close_df, regime_filter=True, risk_adjusted=True)),
        ("RSI(2)<10 Dip + SMA200 (NR)", backtest_rsi2_dip(close_df)),
    ]
    for label, r in rows:
        print(
            f"{label:32s} | Rs.{r['final_eq']:7,.0f} | {r['ret_pct']:+7.2f}% | {r['max_dd']:6.2f}% | "
            f"{r['trades']:6d} | {r['win_rate']:5.1f}% | Rs.{r['costs']:6,.0f} | Rs.{r['net']:7,.0f}"
        )
