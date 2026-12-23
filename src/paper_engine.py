"""NSE Cash Equity / ETF Swing Backtest & Paper-Trading Journal (INR).

STRICTLY PAPER TRADING ONLY — NO BROKER KEYS, NO LIVE ORDER EXECUTION.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from costs import delivery_buy_cost, delivery_sell_cost

DEFAULT_UNIVERSE = [
    "NIFTYBEES.NS",
    "RELIANCE.NS",
    "TCS.NS",
    "HDFCBANK.NS",
    "ICICIBANK.NS",
    "INFY.NS",
    "SBIN.NS",
    "ITC.NS",
    "LT.NS",
]

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "paper_ledger.db"
TRADES_CSV = BASE_DIR / "trades.csv"


@dataclass
class Position:
    symbol: str
    qty: int
    entry_date: str
    entry_price: float
    entry_cost: float
    stop_price: float
    target_price: float


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    close = out["Close"]
    out["sma20"] = close.rolling(20).mean()
    out["sma50"] = close.rolling(50).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    out["rsi14"] = 100 - (100 / (1 + rs))

    prev_close = close.shift(1)
    tr = pd.concat(
        [
            out["High"] - out["Low"],
            (out["High"] - prev_close).abs(),
            (out["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr14"] = tr.rolling(14).mean()
    return out


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT,
            symbol TEXT,
            entry_date TEXT,
            exit_date TEXT,
            qty INTEGER,
            entry_price REAL,
            exit_price REAL,
            gross_pnl REAL,
            total_costs REAL,
            net_pnl REAL,
            exit_reason TEXT
        )
        """
    )
    conn.commit()
    return conn


def download_data(symbols: list[str], period: str) -> dict[str, pd.DataFrame]:
    data: dict[str, pd.DataFrame] = {}
    for sym in symbols:
        df = yf.download(sym, period=period, interval="1d", auto_adjust=True, progress=False)
        if df is None or df.empty:
            print(f"[WARN] Skipping {sym}: no data returned")
            continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        data[sym] = compute_indicators(df)
    return data


def run_backtest(
    initial_capital: float = 50_000.0,
    period: str = "2y",
    slippage_pct: float = 0.001,
    max_risk_pct: float = 0.015,
    max_alloc_pct: float = 0.25,
    max_positions: int = 4,
    symbols: list[str] | None = None,
) -> None:
    universe = symbols or DEFAULT_UNIVERSE
    print(f"Downloading {len(universe)} NSE tickers ({period}, daily)...")
    data = download_data(universe, period)
    if not data:
        raise SystemExit("No NSE data could be downloaded.")

    # Align on union of trading dates
    all_dates = sorted(set().union(*(df.index for df in data.values())))
    cash = initial_capital
    positions: dict[str, Position] = {}
    closed_trades: list[dict] = []
    equity_curve: list[tuple[str, float]] = []

    for dt in all_dates:
        dt_str = dt.strftime("%Y-%m-%d")

        # 1. Check exits for open positions (Stop-loss / Target / Trend break)
        for sym in list(positions.keys()):
            df = data[sym]
            if dt not in df.index:
                continue
            row = df.loc[dt]
            pos = positions[sym]
            exit_price = None
            exit_reason = None

            if row["Low"] <= pos.stop_price:
                exit_price = pos.stop_price
                exit_reason = "STOP_LOSS"
            elif row["High"] >= pos.target_price:
                exit_price = pos.target_price
                exit_reason = "TARGET_HIT"
            elif not np.isnan(row["sma50"]) and row["Close"] < row["sma50"]:
                exit_price = float(row["Close"])
                exit_reason = "TREND_BREAK"

            if exit_price is not None:
                sell_val = exit_price * pos.qty
                scost = delivery_sell_cost(sell_val, slippage_pct=slippage_pct)
                gross_pnl = (exit_price - pos.entry_price) * pos.qty
                total_costs = pos.entry_cost + scost["total"]
                net_pnl = gross_pnl - total_costs
                cash += sell_val - scost["total"]

                closed_trades.append(
                    {
                        "symbol": sym,
                        "entry_date": pos.entry_date,
                        "exit_date": dt_str,
                        "qty": pos.qty,
                        "entry_price": round(pos.entry_price, 2),
                        "exit_price": round(exit_price, 2),
                        "gross_pnl": round(gross_pnl, 2),
                        "total_costs": round(total_costs, 2),
                        "net_pnl": round(net_pnl, 2),
                        "exit_reason": exit_reason,
                    }
                )
                del positions[sym]

        # 2. Check entries: Uptrend (Close > SMA50 and SMA20 > SMA50) + RSI(14) pullback (< 45)
        if len(positions) < max_positions:
            for sym, df in data.items():
                if len(positions) >= max_positions or sym in positions:
                    continue
                if dt not in df.index:
                    continue
                row = df.loc[dt]
                if any(np.isnan(row[k]) for k in ("sma20", "sma50", "rsi14", "atr14")):
                    continue
                if row["Close"] > row["sma50"] and row["sma20"] > row["sma50"] and row["rsi14"] < 45:
                    entry_price = float(row["Close"])
                    stop_dist = max(2.0 * float(row["atr14"]), 0.02 * entry_price)
                    stop_price = entry_price - stop_dist
                    target_price = entry_price + 2.5 * stop_dist

                    # Risk-based & allocation-based position sizing (no leverage)
                    risk_budget = initial_capital * max_risk_pct
                    qty_by_risk = int(risk_budget // stop_dist)
                    max_alloc = min(cash, initial_capital * max_alloc_pct)
                    qty_by_cash = int(max_alloc // entry_price)
                    qty = min(qty_by_risk, qty_by_cash)
                    if qty <= 0:
                        continue

                    buy_val = entry_price * qty
                    bcost = delivery_buy_cost(buy_val, slippage_pct=slippage_pct)
                    if buy_val + bcost["total"] > cash:
                        continue

                    cash -= buy_val + bcost["total"]
                    positions[sym] = Position(
                        symbol=sym,
                        qty=qty,
                        entry_date=dt_str,
                        entry_price=entry_price,
                        entry_cost=bcost["total"],
                        stop_price=stop_price,
                        target_price=target_price,
                    )

        # 3. Mark-to-market equity
        mtm = cash
        for sym, pos in positions.items():
            df = data[sym]
            price = float(df.loc[dt, "Close"]) if dt in df.index else pos.entry_price
            mtm += price * pos.qty
        equity_curve.append((dt_str, mtm))

    # Persist trades to SQLite + CSV
    run_id = f"cap{int(initial_capital)}_{period}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"
    conn = init_db()
    for t in closed_trades:
        conn.execute(
            """
            INSERT INTO trades (
                run_id, symbol, entry_date, exit_date, qty,
                entry_price, exit_price, gross_pnl, total_costs, net_pnl, exit_reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                t["symbol"],
                t["entry_date"],
                t["exit_date"],
                t["qty"],
                t["entry_price"],
                t["exit_price"],
                t["gross_pnl"],
                t["total_costs"],
                t["net_pnl"],
                t["exit_reason"],
            ),
        )
    conn.commit()
    conn.close()

    with open(TRADES_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "symbol",
                "entry_date",
                "exit_date",
                "qty",
                "entry_price",
                "exit_price",
                "gross_pnl",
                "total_costs",
                "net_pnl",
                "exit_reason",
            ],
        )
        writer.writeheader()
        writer.writerows(closed_trades)

    # Metrics summary
    eq = pd.Series([v for _, v in equity_curve], index=[d for d, _ in equity_curve])
    final_equity = float(eq.iloc[-1])
    total_return_pct = (final_equity - initial_capital) / initial_capital * 100
    running_max = eq.cummax()
    max_dd_pct = float(((eq - running_max) / running_max).min() * 100)

    wins = [t for t in closed_trades if t["net_pnl"] > 0]
    losses = [t for t in closed_trades if t["net_pnl"] <= 0]
    win_rate = (len(wins) / len(closed_trades) * 100) if closed_trades else 0.0
    total_costs = sum(t["total_costs"] for t in closed_trades)
    gross_pnl = sum(t["gross_pnl"] for t in closed_trades)
    net_pnl = sum(t["net_pnl"] for t in closed_trades)

    # Benchmark: NIFTYBEES buy-and-hold over same window
    bench_str = "N/A"
    if "NIFTYBEES.NS" in data and len(data["NIFTYBEES.NS"]) > 1:
        b = data["NIFTYBEES.NS"]["Close"]
        b_ret = (float(b.iloc[-1]) - float(b.iloc[0])) / float(b.iloc[0]) * 100
        bench_str = f"{b_ret:+.2f}%"

    print("\n================ PAPER BACKTEST REPORT (INR) ================")
    print(f"Run ID           : {run_id}")
    print(f"Period           : {eq.index[0]} -> {eq.index[-1]}")
    print(f"Starting Capital : Rs. {initial_capital:,.2f}")
    print(f"Final Equity     : Rs. {final_equity:,.2f} ({total_return_pct:+.2f}%)")
    print(f"NIFTYBEES B&H    : {bench_str}")
    print(f"Max Drawdown     : {max_dd_pct:.2f}%")
    print(f"Closed Trades    : {len(closed_trades)} (Wins: {len(wins)}, Losses: {len(losses)}, Win Rate: {win_rate:.1f}%)")
    print(f"Open Positions   : {len(positions)}")
    print(f"Gross PnL        : Rs. {gross_pnl:,.2f}")
    print(f"Total Costs+Slip : Rs. {total_costs:,.2f} (STT + Stamp + Exch + SEBI + GST + DP Rs.15.34 + Slippage)")
    print(f"Net Closed PnL   : Rs. {net_pnl:,.2f}")
    print(f"Journal Saved    : {TRADES_CSV} & {DB_PATH}")
    print("=============================================================\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NSE Cash Equity Paper-Trading & Backtest Simulator")
    parser.add_argument("--capital", type=float, default=50_000.0, help="Starting virtual capital in INR")
    parser.add_argument("--period", type=str, default="2y", help="yfinance lookback period (e.g. 1y, 2y, 5y)")
    parser.add_argument("--slippage", type=float, default=0.001, help="Slippage per side as fraction (0.001 = 0.1%%)")
    args = parser.parse_args()
    run_backtest(initial_capital=args.capital, period=args.period, slippage_pct=args.slippage)
