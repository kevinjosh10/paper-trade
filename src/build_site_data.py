"""Export live NSE market data & real 5-year backtest equity curves for the web simulator.

STRICTLY READ-ONLY ANALYSIS — NO BROKER KEYS, NO LIVE ORDERS.
Writes: site/data/market_data.json
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from costs import delivery_buy_cost, delivery_sell_cost
from paper_engine import download_data
from strategy_v5_final import UNIVERSE_V5

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "site" / "data" / "market_data.json"

SECTOR_MAP = {
    "NIFTYBEES.NS": "Index ETF",
    "GOLDBEES.NS": "Gold ETF",
    "RELIANCE.NS": "Energy / Conglom",
    "TCS.NS": "IT Services",
    "HDFCBANK.NS": "Banking",
    "ICICIBANK.NS": "Banking",
    "INFY.NS": "IT Services",
    "SBIN.NS": "Banking",
    "ITC.NS": "FMCG",
    "LT.NS": "Infrastructure",
    "BHARTIARTL.NS": "Telecom",
    "KOTAKBANK.NS": "Banking",
    "AXISBANK.NS": "Banking",
    "HINDUNILVR.NS": "FMCG",
    "BAJFINANCE.NS": "NBFC / Finance",
    "MARUTI.NS": "Auto",
    "SUNPHARMA.NS": "Pharma",
    "TITAN.NS": "Consumer",
    "ASIANPAINT.NS": "Paints / Consumer",
    "M&M.NS": "Auto",
    "NTPC.NS": "Power / Utilities",
    "POWERGRID.NS": "Power / Utilities",
    "ULTRACEMCO.NS": "Cement",
    "WIPRO.NS": "IT Services",
    "HCLTECH.NS": "IT Services",
    "NESTLEIND.NS": "FMCG",
    "JSWSTEEL.NS": "Metals",
    "TATASTEEL.NS": "Metals",
    "ONGC.NS": "Energy / Oil",
    "COALINDIA.NS": "Energy / Mining",
    "ADANIENT.NS": "Conglomerate",
}


def _safe_float(val, digits: int = 2) -> float | None:
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return None
        return round(f, digits)
    except Exception:
        return None


def _compute_dual_etf_curve(close_df: pd.DataFrame, initial_capital: float = 50_000.0, slippage_pct: float = 0.001):
    nifty = close_df["NIFTYBEES.NS"]
    gold = close_df["GOLDBEES.NS"]
    n_mom = nifty / nifty.shift(126) - 1.0
    g_mom = gold / gold.shift(126) - 1.0

    dates = close_df.index
    rebal = set()
    prev_ym = None
    for i, dt in enumerate(dates):
        ym = (dt.year, dt.month)
        if ym != prev_ym:
            if i >= 126:
                rebal.add(dt)
            prev_ym = ym

    cash = initial_capital
    pos_sym = None
    pos_qty = 0
    pos_entry_px = 0.0
    pos_entry_cost = 0.0
    trades = []
    eq = []

    for dt in dates:
        if dt in rebal:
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
                        trades.append({"net": gross - tot, "cost": tot})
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
        eq.append(mtm)

    ser = pd.Series(eq, index=dates)
    return ser, trades


def _compute_risk_adj_cash_curve(close_df: pd.DataFrame, initial_capital: float = 50_000.0, top_k: int = 5, slippage_pct: float = 0.001):
    ret_df = close_df.pct_change()
    mom_df = close_df / close_df.shift(126) - 1.0
    vol_df = ret_df.rolling(126).std() * np.sqrt(252)
    score_df = mom_df / vol_df.replace(0, np.nan)
    sma_df = close_df.rolling(100).mean()
    nifty = close_df["NIFTYBEES.NS"]
    nifty_sma200 = nifty.rolling(200).mean()

    dates = close_df.index
    rebal = set()
    prev_ym = None
    for i, dt in enumerate(dates):
        ym = (dt.year, dt.month)
        if ym != prev_ym:
            if i >= 200:
                rebal.add(dt)
            prev_ym = ym

    cash = initial_capital
    positions: dict[str, dict] = {}
    trades = []
    eq = []
    daily_rate = 0.06 / 252.0

    for dt in dates:
        if cash > 0:
            cash *= (1.0 + daily_rate)
        if dt in rebal:
            risk_on = pd.notna(nifty_sma200.loc[dt]) and nifty.loc[dt] > nifty_sma200.loc[dt]
            targets = []
            if risk_on:
                scores = []
                for sym in close_df.columns:
                    if sym in ("NIFTYBEES.NS", "GOLDBEES.NS"):
                        continue
                    sc, m, c, s = score_df.loc[dt, sym], mom_df.loc[dt, sym], close_df.loc[dt, sym], sma_df.loc[dt, sym]
                    if pd.notna(sc) and pd.notna(m) and pd.notna(c) and pd.notna(s) and m > 0 and c > s:
                        scores.append((float(sc), sym))
                scores.sort(reverse=True)
                targets = [sym for _, sym in scores[:top_k]]

            for sym in list(positions.keys()):
                if sym not in targets:
                    pos = positions.pop(sym)
                    px = float(close_df.loc[dt, sym])
                    sv = px * pos["qty"]
                    sc = delivery_sell_cost(sv, slippage_pct=slippage_pct)
                    gross = (px - pos["entry_price"]) * pos["qty"]
                    tot = pos["entry_cost"] + sc["total"]
                    cash += sv - sc["total"]
                    trades.append({"net": gross - tot, "cost": tot})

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
                    bc = delivery_buy_cost(bv, slippage_pct=slippage_pct)
                    if bv + bc["total"] > cash:
                        continue
                    cash -= bv + bc["total"]
                    positions[sym] = {"qty": qty, "entry_price": px, "entry_cost": bc["total"]}

        mtm = cash + sum(p["qty"] * float(close_df.loc[dt, s]) for s, p in positions.items())
        eq.append(mtm)

    ser = pd.Series(eq, index=dates)
    return ser, trades


def _compute_monthly_top5_curve(close_df: pd.DataFrame, initial_capital: float = 50_000.0, top_k: int = 5, slippage_pct: float = 0.001):
    mom_df = close_df / close_df.shift(126) - 1.0
    sma_df = close_df.rolling(100).mean()
    dates = close_df.index

    rebal = set()
    prev_ym = None
    for i, dt in enumerate(dates):
        ym = (dt.year, dt.month)
        if ym != prev_ym:
            if i >= 126:
                rebal.add(dt)
            prev_ym = ym

    cash = initial_capital
    positions: dict[str, dict] = {}
    trades = []
    eq = []

    for dt in dates:
        if dt in rebal:
            scores = []
            for sym in close_df.columns:
                if sym in ("NIFTYBEES.NS", "GOLDBEES.NS"):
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
                    tot = pos["entry_cost"] + sc["total"]
                    cash += sv - sc["total"]
                    trades.append({"net": gross - tot, "cost": tot})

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
        eq.append(mtm)

    ser = pd.Series(eq, index=dates)
    return ser, trades


def _stats(ser: pd.Series, trades: list[dict], initial_capital: float = 50_000.0) -> dict:
    final_eq = float(ser.iloc[-1])
    ret_pct = (final_eq - initial_capital) / initial_capital * 100
    max_dd = float(((ser - ser.cummax()) / ser.cummax()).min() * 100)
    wins = sum(1 for t in trades if t["net"] > 0)
    return {
        "final_equity": round(final_eq, 2),
        "return_pct": round(ret_pct, 2),
        "max_dd_pct": round(max_dd, 2),
        "trades": len(trades),
        "win_rate_pct": round(wins / len(trades) * 100, 1) if trades else 0.0,
        "costs_inr": round(sum(t["cost"] for t in trades), 2),
    }


def main() -> None:
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    print(f"Downloading {len(UNIVERSE_V5)} NSE tickers (5y, daily) for web simulator...")
    data = download_data(UNIVERSE_V5, "5y")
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

    # Per-ticker stats + last 120 daily points
    stocks = []
    for sym in UNIVERSE_V5:
        if sym not in data or data[sym].empty:
            continue
        df = data[sym]
        c = df["Close"].dropna()
        if len(c) < 130:
            continue
        ltp = float(c.iloc[-1])
        prev = float(c.iloc[-2]) if len(c) >= 2 else ltp
        day_chg = (ltp / prev - 1.0) * 100
        ret_1m = (ltp / float(c.iloc[-22]) - 1.0) * 100 if len(c) >= 22 else 0.0
        ret_3m = (ltp / float(c.iloc[-64]) - 1.0) * 100 if len(c) >= 64 else 0.0
        ret_6m = (ltp / float(c.iloc[-127]) - 1.0) * 100
        ann_vol = float(c.pct_change().rolling(126).std().iloc[-1] * np.sqrt(252) * 100)
        sma100 = float(c.rolling(100).mean().iloc[-1])
        sma200 = float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else sma100
        rsi14 = _safe_float(df["rsi14"].iloc[-1], 1) if "rsi14" in df.columns else None
        score = (ret_6m / ann_vol) if ann_vol > 0 else 0.0
        qualified = (sym not in ("NIFTYBEES.NS", "GOLDBEES.NS")) and (ret_6m > 0) and (ltp > sma100)

        tail = c.tail(120)
        tail_sma100 = c.rolling(100).mean().tail(120)
        history = [
            {
                "d": idx.strftime("%Y-%m-%d"),
                "c": round(float(v), 2),
                "s": _safe_float(sv, 2),
            }
            for (idx, v), sv in zip(tail.items(), tail_sma100)
        ]

        stocks.append(
            {
                "symbol": sym,
                "name": sym.replace(".NS", ""),
                "sector": SECTOR_MAP.get(sym, "Equity"),
                "is_etf": sym in ("NIFTYBEES.NS", "GOLDBEES.NS"),
                "ltp": round(ltp, 2),
                "day_chg_pct": round(day_chg, 2),
                "ret_1m_pct": round(ret_1m, 2),
                "ret_3m_pct": round(ret_3m, 2),
                "ret_6m_pct": round(ret_6m, 2),
                "ann_vol_pct": _safe_float(ann_vol, 1),
                "sma100": round(sma100, 2),
                "sma200": round(sma200, 2),
                "rsi14": rsi14,
                "score": round(score, 2),
                "qualified": bool(qualified),
                "history": history,
            }
        )

    # Sort stocks with ETFs flagged separately in UI; default rank by score desc
    stocks.sort(key=lambda x: x["score"], reverse=True)

    # Real 5-year backtest equity curves (downsampled every 5 trading days)
    dual_ser, dual_tr = _compute_dual_etf_curve(close_df)
    risk_ser, risk_tr = _compute_risk_adj_cash_curve(close_df)
    mom5_ser, mom5_tr = _compute_monthly_top5_curve(close_df)
    bh_ser = (close_df["NIFTYBEES.NS"] / float(close_df["NIFTYBEES.NS"].iloc[0])) * 50_000.0

    step = 5
    idx_sub = close_df.index[::step]
    if close_df.index[-1] not in idx_sub:
        idx_sub = idx_sub.append(pd.Index([close_df.index[-1]]))

    curves = {
        "dates": [d.strftime("%Y-%m-%d") for d in idx_sub],
        "dual_etf": [round(float(dual_ser.loc[d]), 0) for d in idx_sub],
        "risk_adj_cash": [round(float(risk_ser.loc[d]), 0) for d in idx_sub],
        "nifty_bh": [round(float(bh_ser.loc[d]), 0) for d in idx_sub],
        "monthly_top5": [round(float(mom5_ser.loc[d]), 0) for d in idx_sub],
    }

    summaries = [
        {"name": "Dual-ETF (NIFTYBEES vs GOLDBEES)", **_stats(dual_ser, dual_tr)},
        {"name": "NIFTYBEES.NS Buy & Hold", **_stats(bh_ser, [])},
        {"name": "Risk-Adj Mom + Liquid Cash (6%)", **_stats(risk_ser, risk_tr)},
        {"name": "Monthly Top-5 (6M Mom, Nifty 30)", **_stats(mom5_ser, mom5_tr)},
        {
            "name": "Strategy v1 (SMA20/50 + RSI14, 9 tickers)",
            "final_equity": 43404.45,
            "return_pct": -13.19,
            "max_dd_pct": -20.96,
            "trades": 191,
            "win_rate_pct": 20.9,
            "costs_inr": 12399.56,
            "note": "Reference run saved in data/trades.csv",
        },
        {
            "name": "RSI(2) < 10 Dip + SMA200 (Nifty 30)",
            "final_equity": 14005.00,
            "return_pct": -71.99,
            "max_dd_pct": -72.28,
            "trades": 894,
            "win_rate_pct": 43.8,
            "costs_inr": 46024.00,
            "note": "Reference run showing high-turnover tax drag",
        },
    ]

    payload = {
        "updated_ist": now_ist,
        "period_start": close_df.index[0].strftime("%Y-%m-%d"),
        "period_end": close_df.index[-1].strftime("%Y-%m-%d"),
        "initial_capital": 50000,
        "signal": {
            "dual_winner": dual_winner,
            "regime": regime,
            "nifty_ltp": round(n_ltp, 2),
            "nifty_6m_pct": round(n_mom, 2),
            "nifty_sma200": round(n_sma200, 2),
            "gold_ltp": round(g_ltp, 2),
            "gold_6m_pct": round(g_mom, 2),
        },
        "stocks": stocks,
        "backtest_curves": curves,
        "backtest_summary": summaries,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    size_kb = OUT_JSON.stat().st_size / 1024
    print(f"[OK] Wrote {OUT_JSON} ({size_kb:.1f} KB, {len(stocks)} stocks, {len(idx_sub)} curve points)")


if __name__ == "__main__":
    main()
