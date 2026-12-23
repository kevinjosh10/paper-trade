"""Strategy v2: Low-Turnover Monthly Momentum Rotation (NSE Cash Equities, INR).

STRICTLY PAPER TRADING / BACKTEST ONLY — NO BROKER KEYS, NO LIVE ORDERS.
Rebalances once per month into the top-K stocks with positive 6-month momentum
and Close > SMA(100) to minimize Indian STT, DP charges (Rs. 15.34/sell), and slippage.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
import pandas as pd

from costs import delivery_buy_cost, delivery_sell_cost
from paper_engine import DEFAULT_UNIVERSE, download_data, init_db

BASE_DIR = Path(__file__).resolve().parent
TRADES_V2_CSV = BASE_DIR / "trades_v2_momentum.csv"


def run_momentum_rotation(
    initial_capital: float = 50_000.0,
    period: str = "2y",
    top_k: int = 3,
    lookback_days: int = 126,
    trend_sma: int = 100,
    slippage_pct: float = 0.001,
) -> None:
    universe = DEFAULT_UNIVERSE
    print(f"Downloading {len(universe)} NSE tickers ({period}, daily)...")
    data = download_data(universe, period)
    if not data:
        raise SystemExit("No NSE data downloaded.")

    # Compute Close matrix and indicators
    close_df = pd.DataFrame({sym: df["Close"] for sym, df in data.items()}).dropna(how="all").ffill()
    mom_df = close_df / close_df.shift(lookback_days) - 1.0
    sma_df = close_df.rolling(trend_sma).mean()

    dates = close_df.index
    # First trading day of each month after warmup
    rebal_dates = set()
    prev_ym = None
    for i, dt in enumerate(dates):
        ym = (dt.year, dt.month)
        if ym != prev_ym:
            if i >= lookback_days:
                rebal_dates.add(dt)
            prev_ym = ym

    cash = initial_capital
    # sym -> dict(qty, entry_date, entry_price, entry_cost)
    positions: dict[str, dict] = {}
    closed_trades: list[dict] = []
    equity_curve: list[tuple[str, float]] = []

    for dt in dates:
        dt_str = dt.strftime("%Y-%m-%d")

        if dt in rebal_dates:
            # Select top_k with positive momentum and above trend SMA
            scores: list[tuple[float, str]] = []
            for sym in close_df.columns:
                m = mom_df.loc[dt, sym]
                c = close_df.loc[dt, sym]
                s = sma_df.loc[dt, sym]
                if pd.notna(m) and pd.notna(c) and pd.notna(s) and m > 0 and c > s:
                    scores.append((float(m), sym))
            scores.sort(reverse=True)
            targets = [sym for _, sym in scores[:top_k]]

            # Sell holdings no longer in targets
            for sym in list(positions.keys()):
                if sym not in targets:
                    pos = positions.pop(sym)
                    exit_price = float(close_df.loc[dt, sym])
                    sell_val = exit_price * pos["qty"]
                    scost = delivery_sell_cost(sell_val, slippage_pct=slippage_pct)
                    gross = (exit_price - pos["entry_price"]) * pos["qty"]
                    tot_cost = pos["entry_cost"] + scost["total"]
                    net = gross - tot_cost
                    cash += sell_val - scost["total"]
                    closed_trades.append(
                        {
                            "symbol": sym,
                            "entry_date": pos["entry_date"],
                            "exit_date": dt_str,
                            "qty": pos["qty"],
                            "entry_price": round(pos["entry_price"], 2),
                            "exit_price": round(exit_price, 2),
                            "gross_pnl": round(gross, 2),
                            "total_costs": round(tot_cost, 2),
                            "net_pnl": round(net, 2),
                            "exit_reason": "MONTHLY_ROTATION",
                        }
                    )

            # Current total portfolio equity for equal-weight slot sizing
            total_eq = cash + sum(pos["qty"] * float(close_df.loc[dt, s]) for s, pos in positions.items())
            slot_budget = total_eq / top_k

            # Buy new target holdings not yet held
            for sym in targets:
                if sym in positions:
                    continue
                price = float(close_df.loc[dt, sym])
                if np.isnan(price) or price <= 0:
                    continue
                alloc = min(cash, slot_budget)
                qty = int(alloc // (price * (1.0 + 0.003)))
                if qty <= 0:
                    continue
                buy_val = qty * price
                bcost = delivery_buy_cost(buy_val, slippage_pct=slippage_pct)
                if buy_val + bcost["total"] > cash:
                    continue
                cash -= buy_val + bcost["total"]
                positions[sym] = {
                    "qty": qty,
                    "entry_date": dt_str,
                    "entry_price": price,
                    "entry_cost": bcost["total"],
                }

        mtm = cash + sum(pos["qty"] * float(close_df.loc[dt, s]) for s, pos in positions.items())
        equity_curve.append((dt_str, mtm))

    # Persist results
    run_id = f"v2_mom_cap{int(initial_capital)}_{period}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"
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

    with open(TRADES_V2_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "symbol", "entry_date", "exit_date", "qty", "entry_price",
                "exit_price", "gross_pnl", "total_costs", "net_pnl", "exit_reason",
            ],
        )
        writer.writeheader()
        writer.writerows(closed_trades)

    eq = pd.Series([v for _, v in equity_curve], index=[d for d, _ in equity_curve])
    final_eq = float(eq.iloc[-1])
    ret_pct = (final_eq - initial_capital) / initial_capital * 100
    max_dd = float(((eq - eq.cummax()) / eq.cummax()).min() * 100)

    wins = [t for t in closed_trades if t["net_pnl"] > 0]
    losses = [t for t in closed_trades if t["net_pnl"] <= 0]
    win_rate = (len(wins) / len(closed_trades) * 100) if closed_trades else 0.0
    gross_pnl = sum(t["gross_pnl"] for t in closed_trades)
    tot_costs = sum(t["total_costs"] for t in closed_trades)
    net_pnl = sum(t["net_pnl"] for t in closed_trades)

    bench_str = "N/A"
    if "NIFTYBEES.NS" in close_df.columns:
        b = close_df["NIFTYBEES.NS"].dropna()
        bench_str = f"{(float(b.iloc[-1]) - float(b.iloc[0])) / float(b.iloc[0]) * 100:+.2f}%"

    print("\n================ STRATEGY v2: MONTHLY MOMENTUM (INR) ================")
    print(f"Run ID           : {run_id}")
    print(f"Period           : {eq.index[0]} -> {eq.index[-1]}")
    print(f"Starting Capital : Rs. {initial_capital:,.2f}")
    print(f"Final Equity     : Rs. {final_eq:,.2f} ({ret_pct:+.2f}%)")
    print(f"NIFTYBEES B&H    : {bench_str}")
    print(f"Max Drawdown     : {max_dd:.2f}%")
    print(f"Closed Trades    : {len(closed_trades)} (Wins: {len(wins)}, Losses: {len(losses)}, Win Rate: {win_rate:.1f}%)")
    print(f"Open Positions   : {len(positions)} -> {list(positions.keys())}")
    print(f"Gross PnL        : Rs. {gross_pnl:,.2f}")
    print(f"Total Costs+Slip : Rs. {tot_costs:,.2f}")
    print(f"Net Closed PnL   : Rs. {net_pnl:,.2f}")
    print(f"Journal Saved    : {TRADES_V2_CSV}")
    print("=====================================================================\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NSE Monthly Momentum Rotation (Paper Backtest)")
    parser.add_argument("--capital", type=float, default=50_000.0)
    parser.add_argument("--period", type=str, default="2y")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()
    run_momentum_rotation(initial_capital=args.capital, period=args.period, top_k=args.top_k)
