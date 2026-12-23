"""Strategy v5: Risk-Adj Momentum + Cash/Gold Hedge vs Simple Dual-ETF Trend (INR).

STRICTLY PAPER TRADING / BACKTEST ONLY — NO BROKER KEYS, NO LIVE ORDERS.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from costs import delivery_buy_cost, delivery_sell_cost
from paper_engine import download_data
from strategy_v3_nifty import NIFTY_30

UNIVERSE_V5 = NIFTY_30 + ["GOLDBEES.NS"]


def backtest_risk_adj_with_hedge(
    close_df: pd.DataFrame,
    initial_capital: float = 50_000.0,
    top_k: int = 5,
    lookback_days: int = 126,
    trend_sma: int = 100,
    hedge_symbol: str | None = "GOLDBEES.NS",
    cash_yield_pa: float = 0.06,
    slippage_pct: float = 0.001,
) -> dict:
    ret_df = close_df.pct_change()
    mom_df = close_df / close_df.shift(lookback_days) - 1.0
    vol_df = ret_df.rolling(lookback_days).std() * np.sqrt(252)
    score_df = mom_df / vol_df.replace(0, np.nan)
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
    daily_cash_rate = cash_yield_pa / 252.0

    for dt in dates:
        # Daily accrual on uninvested cash if hedge is None (simulating liquid fund / sweep FD)
        if hedge_symbol is None and cash > 0:
            cash *= (1.0 + daily_cash_rate)

        if dt in rebal_dates:
            risk_on = pd.notna(nifty_sma200.loc[dt]) and nifty.loc[dt] > nifty_sma200.loc[dt]

            if risk_on:
                scores = []
                for sym in close_df.columns:
                    if sym in ("NIFTYBEES.NS", "GOLDBEES.NS"):
                        continue
                    sc, m, c, s = (
                        score_df.loc[dt, sym],
                        mom_df.loc[dt, sym],
                        close_df.loc[dt, sym],
                        sma_df.loc[dt, sym],
                    )
                    if pd.notna(sc) and pd.notna(m) and pd.notna(c) and pd.notna(s) and m > 0 and c > s:
                        scores.append((float(sc), sym))
                scores.sort(reverse=True)
                targets = [sym for _, sym in scores[:top_k]]
            else:
                targets = [hedge_symbol] if (hedge_symbol and hedge_symbol in close_df.columns) else []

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
                slot = total_eq / len(targets) if not risk_on else total_eq / top_k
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


def backtest_dual_etf(
    close_df: pd.DataFrame,
    initial_capital: float = 50_000.0,
    slippage_pct: float = 0.001,
) -> dict:
    """Ultra-low-turnover monthly rotation between NIFTYBEES.NS and GOLDBEES.NS."""
    nifty = close_df["NIFTYBEES.NS"]
    gold = close_df["GOLDBEES.NS"]
    n_mom = nifty / nifty.shift(126) - 1.0
    g_mom = gold / gold.shift(126) - 1.0

    dates = close_df.index
    rebal_dates = set()
    prev_ym = None
    for i, dt in enumerate(dates):
        ym = (dt.year, dt.month)
        if ym != prev_ym:
            if i >= 126:
                rebal_dates.add(dt)
            prev_ym = ym

    cash = initial_capital
    pos_sym = None
    pos_qty = 0
    pos_entry_px = 0.0
    pos_entry_cost = 0.0
    trades = []
    eq_vals = []

    for dt in dates:
        if dt in rebal_dates:
            nm, gm = n_mom.loc[dt], g_mom.loc[dt]
            if pd.notna(nm) and pd.notna(gm):
                target = "NIFTYBEES.NS" if nm >= gm else "GOLDBEES.NS"
                if target != pos_sym:
                    if pos_sym is not None:
                        px = float(close_df.loc[dt, pos_sym])
                        sv = px * pos_qty
                        sc = delivery_sell_cost(sv, slippage_pct=slippage_pct)
                        gross = (px - pos_entry_px) * pos_qty
                        tot = pos_entry_cost + sc["total"]
                        cash += sv - sc["total"]
                        trades.append({"gross": gross, "cost": tot, "net": gross - tot})
                        pos_sym = None

                    px = float(close_df.loc[dt, target])
                    qty = int(cash // (px * 1.003))
                    if qty > 0:
                        bv = qty * px
                        bc = delivery_buy_cost(bv, slippage_pct=slippage_pct)
                        if bv + bc["total"] <= cash:
                            cash -= bv + bc["total"]
                            pos_sym = target
                            pos_qty = qty
                            pos_entry_px = px
                            pos_entry_cost = bc["total"]

        mtm = cash + (pos_qty * float(close_df.loc[dt, pos_sym]) if pos_sym else 0.0)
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
    print(f"Downloading {len(UNIVERSE_V5)} NSE tickers (5y, daily)...")
    data = download_data(UNIVERSE_V5, "5y")
    close_df = pd.DataFrame({s: df["Close"] for s, df in data.items()}).dropna(how="all").ffill()
    b = close_df["NIFTYBEES.NS"].dropna()
    bench = (float(b.iloc[-1]) - float(b.iloc[0])) / float(b.iloc[0]) * 100

    print(f"\nPeriod: {close_df.index[0].strftime('%Y-%m-%d')} -> {close_df.index[-1].strftime('%Y-%m-%d')}")
    print(f"NIFTYBEES B&H: {bench:+.2f}%\n")
    print(f"{'Strategy':34s} | {'Final Eq':>10s} | {'Return':>8s} | {'MaxDD':>7s} | {'Trades':>6s} | {'Win%':>6s} | {'Costs':>8s} | {'Net Closed':>10s}")
    print("-" * 113)
    for label, r in [
        ("Risk-Adj Mom + Liquid Cash (6%)", backtest_risk_adj_with_hedge(close_df, hedge_symbol=None, cash_yield_pa=0.06)),
        ("Risk-Adj Mom + GOLDBEES Hedge", backtest_risk_adj_with_hedge(close_df, hedge_symbol="GOLDBEES.NS")),
        ("Dual-ETF (NIFTYBEES vs GOLDBEES)", backtest_dual_etf(close_df)),
    ]:
        print(
            f"{label:34s} | Rs.{r['final_eq']:7,.0f} | {r['ret_pct']:+7.2f}% | {r['max_dd']:6.2f}% | "
            f"{r['trades']:6d} | {r['win_rate']:5.1f}% | Rs.{r['costs']:5,.0f} | Rs.{r['net']:7,.0f}"
        )
