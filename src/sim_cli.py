"""Interactive NSE Virtual Paper-Trading Terminal (INR).

STRICTLY VIRTUAL / PAPER TRADING ONLY — NO BROKER KEYS, NO LIVE ORDERS.
Uses real NSE prices via yfinance and exact 2026 Indian delivery taxes + Rs. 15.34 DP charge.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime
from pathlib import Path

import yfinance as yf

from costs import delivery_buy_cost, delivery_sell_cost

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "virtual_account.db"
MAX_ALLOC_PCT = 0.25
SLIPPAGE_PCT = 0.001


def normalize_sym(sym: str) -> str:
    s = sym.strip().upper()
    if not s.endswith(".NS") and not s.endswith(".BO"):
        s += ".NS"
    return s


def get_live_price(symbol: str) -> float:
    df = yf.download(symbol, period="5d", interval="1d", auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise RuntimeError(f"Could not fetch price for {symbol}")
    close = df["Close"]
    if hasattr(close, "columns"):
        close = close.iloc[:, 0]
    return float(close.dropna().iloc[-1])


def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS account (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            initial_capital REAL NOT NULL,
            cash REAL NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS positions (
            symbol TEXT PRIMARY KEY,
            qty INTEGER NOT NULL,
            avg_price REAL NOT NULL,
            entry_cost REAL NOT NULL,
            stop_price REAL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            side TEXT NOT NULL,
            symbol TEXT NOT NULL,
            qty INTEGER NOT NULL,
            price REAL NOT NULL,
            trade_value REAL NOT NULL,
            costs REAL NOT NULL,
            net_pnl REAL,
            note TEXT
        )
        """
    )
    conn.commit()
    return conn


def ensure_account(conn: sqlite3.Connection) -> tuple[float, float]:
    row = conn.execute("SELECT initial_capital, cash FROM account WHERE id = 1").fetchone()
    if not row:
        raise SystemExit("No virtual account found. Run: python sim_cli.py init --capital 50000")
    return float(row[0]), float(row[1])


def cmd_init(args: argparse.Namespace) -> None:
    conn = connect_db()
    conn.execute("DELETE FROM account")
    conn.execute("DELETE FROM positions")
    conn.execute("DELETE FROM orders")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO account (id, initial_capital, cash, created_at) VALUES (1, ?, ?, ?)",
        (args.capital, args.capital, now),
    )
    conn.commit()
    conn.close()
    print(f"[OK] Virtual NSE account initialized with Rs. {args.capital:,.2f} (DB: {DB_PATH})")


def cmd_quote(args: argparse.Namespace) -> None:
    sym = normalize_sym(args.symbol)
    px = get_live_price(sym)
    print(f"{sym}: Rs. {px:,.2f} (latest NSE close via yfinance)")


def cmd_buy(args: argparse.Namespace) -> None:
    sym = normalize_sym(args.symbol)
    if args.qty <= 0:
        raise SystemExit("Quantity must be > 0.")

    conn = connect_db()
    initial_cap, cash = ensure_account(conn)
    px = get_live_price(sym)
    buy_val = px * args.qty
    bc = delivery_buy_cost(buy_val, slippage_pct=SLIPPAGE_PCT)
    total_outlay = buy_val + bc["total"]

    if total_outlay > cash:
        raise SystemExit(f"[REJECTED] Insufficient cash. Need Rs. {total_outlay:,.2f}, have Rs. {cash:,.2f}.")

    # Risk guard: max 25% of initial capital in a single equity unless --override-cap is set
    if not args.override_cap and buy_val > initial_cap * MAX_ALLOC_PCT:
        raise SystemExit(
            f"[RISK GUARD] Order Rs. {buy_val:,.2f} exceeds {MAX_ALLOC_PCT*100:.0f}% single-stock cap "
            f"(Rs. {initial_cap*MAX_ALLOC_PCT:,.2f}). Use smaller qty or pass --override-cap for broad ETFs."
        )

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    existing = conn.execute(
        "SELECT qty, avg_price, entry_cost, stop_price FROM positions WHERE symbol = ?",
        (sym,),
    ).fetchone()

    if existing:
        old_qty, old_avg, old_cost, old_stop = existing
        new_qty = old_qty + args.qty
        new_avg = (old_qty * old_avg + args.qty * px) / new_qty
        new_cost = old_cost + bc["total"]
        new_stop = args.stop if args.stop is not None else old_stop
        conn.execute(
            "UPDATE positions SET qty=?, avg_price=?, entry_cost=?, stop_price=?, updated_at=? WHERE symbol=?",
            (new_qty, new_avg, new_cost, new_stop, now, sym),
        )
    else:
        conn.execute(
            "INSERT INTO positions (symbol, qty, avg_price, entry_cost, stop_price, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (sym, args.qty, px, bc["total"], args.stop, now),
        )

    conn.execute("UPDATE account SET cash = ? WHERE id = 1", (cash - total_outlay,))
    conn.execute(
        "INSERT INTO orders (ts, side, symbol, qty, price, trade_value, costs, net_pnl, note) VALUES (?, 'BUY', ?, ?, ?, ?, ?, NULL, ?)",
        (now, sym, args.qty, px, buy_val, bc["total"], f"SL={args.stop}" if args.stop else ""),
    )
    conn.commit()
    conn.close()
    print(
        f"[PAPER BUY] {args.qty} x {sym} @ Rs. {px:,.2f} | Value: Rs. {buy_val:,.2f} | "
        f"Costs+Slip: Rs. {bc['total']:,.2f} | Cash Left: Rs. {cash - total_outlay:,.2f}"
    )


def cmd_sell(args: argparse.Namespace) -> None:
    sym = normalize_sym(args.symbol)
    if args.qty <= 0:
        raise SystemExit("Quantity must be > 0.")

    conn = connect_db()
    _, cash = ensure_account(conn)
    row = conn.execute(
        "SELECT qty, avg_price, entry_cost FROM positions WHERE symbol = ?",
        (sym,),
    ).fetchone()
    if not row:
        raise SystemExit(f"[REJECTED] No open position in {sym}.")

    held_qty, avg_px, entry_cost = row
    if args.qty > held_qty:
        raise SystemExit(f"[REJECTED] Trying to sell {args.qty}, only holding {held_qty} of {sym}.")

    px = get_live_price(sym)
    sell_val = px * args.qty
    sc = delivery_sell_cost(sell_val, slippage_pct=SLIPPAGE_PCT)
    allocated_entry_cost = entry_cost * (args.qty / held_qty)
    gross_pnl = (px - avg_px) * args.qty
    total_costs = allocated_entry_cost + sc["total"]
    net_pnl = gross_pnl - total_costs
    proceeds = sell_val - sc["total"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if args.qty == held_qty:
        conn.execute("DELETE FROM positions WHERE symbol = ?", (sym,))
    else:
        conn.execute(
            "UPDATE positions SET qty=?, entry_cost=?, updated_at=? WHERE symbol=?",
            (held_qty - args.qty, entry_cost - allocated_entry_cost, now, sym),
        )

    conn.execute("UPDATE account SET cash = ? WHERE id = 1", (cash + proceeds,))
    conn.execute(
        "INSERT INTO orders (ts, side, symbol, qty, price, trade_value, costs, net_pnl, note) VALUES (?, 'SELL', ?, ?, ?, ?, ?, ?, ?)",
        (now, sym, args.qty, px, sell_val, sc["total"], net_pnl, f"Gross={gross_pnl:.2f}, DP=15.34"),
    )
    conn.commit()
    conn.close()
    print(
        f"[PAPER SELL] {args.qty} x {sym} @ Rs. {px:,.2f} | Gross PnL: Rs. {gross_pnl:+,.2f} | "
        f"Sell Costs (incl DP Rs.15.34): Rs. {sc['total']:,.2f} | Net PnL: Rs. {net_pnl:+,.2f}"
    )


def cmd_portfolio(_: argparse.Namespace) -> None:
    conn = connect_db()
    initial_cap, cash = ensure_account(conn)
    rows = conn.execute("SELECT symbol, qty, avg_price, entry_cost, stop_price FROM positions").fetchall()
    conn.close()

    total_mv = 0.0
    print("\n================ VIRTUAL NSE PORTFOLIO (INR) ================")
    if not rows:
        print("No open positions.")
    else:
        print(f"{'Symbol':14s} | {'Qty':>4s} | {'Avg':>10s} | {'LTP':>10s} | {'Unreal PnL':>12s} | {'Stop':>10s}")
        print("-" * 74)
        for sym, qty, avg_px, _, stop in rows:
            ltp = get_live_price(sym)
            mv = ltp * qty
            upnl = (ltp - avg_px) * qty
            total_mv += mv
            stop_str = f"Rs.{stop:,.2f}" if stop is not None else "-"
            print(f"{sym:14s} | {qty:4d} | Rs.{avg_px:7,.2f} | Rs.{ltp:7,.2f} | Rs.{upnl:+9,.2f} | {stop_str:>10s}")

    total_eq = cash + total_mv
    ret_pct = (total_eq - initial_cap) / initial_cap * 100
    print("-" * 74)
    print(f"Cash Balance : Rs. {cash:,.2f}")
    print(f"Holdings MV  : Rs. {total_mv:,.2f}")
    print(f"Total Equity : Rs. {total_eq:,.2f} ({ret_pct:+.2f}% vs Rs. {initial_cap:,.2f})")
    print("=============================================================\n")


def cmd_history(_: argparse.Namespace) -> None:
    conn = connect_db()
    ensure_account(conn)
    rows = conn.execute(
        "SELECT ts, side, symbol, qty, price, costs, net_pnl FROM orders ORDER BY id DESC LIMIT 20"
    ).fetchall()
    conn.close()
    if not rows:
        print("No paper trades yet.")
        return
    print(f"\n{'Timestamp':19s} | {'Side':4s} | {'Symbol':14s} | {'Qty':>4s} | {'Price':>10s} | {'Costs':>9s} | {'Net PnL':>10s}")
    print("-" * 86)
    for ts, side, sym, qty, px, cost, npnl in rows:
        npnl_str = f"Rs.{npnl:+7,.2f}" if npnl is not None else "-"
        print(f"{ts:19s} | {side:4s} | {sym:14s} | {qty:4d} | Rs.{px:7,.2f} | Rs.{cost:6,.2f} | {npnl_str:>10s}")


def cmd_signal(_: argparse.Namespace) -> None:
    print("\nChecking live Dual-ETF 6-Month (126d) Momentum Signal...")
    res = {}
    for sym in ("NIFTYBEES.NS", "GOLDBEES.NS"):
        df = yf.download(sym, period="1y", interval="1d", auto_adjust=True, progress=False)
        close = df["Close"]
        if hasattr(close, "columns"):
            close = close.iloc[:, 0]
        close = close.dropna()
        mom = (float(close.iloc[-1]) / float(close.iloc[-127]) - 1.0) * 100
        res[sym] = (float(close.iloc[-1]), mom)
        print(f"  {sym:14s} | LTP: Rs. {res[sym][0]:,.2f} | 6M Return: {mom:+.2f}%")
    winner = max(res.items(), key=lambda kv: kv[1][1])[0]
    print(f"\n=> Current Dual-ETF Signal: HOLD {winner}\n")


def main() -> None:
    p = argparse.ArgumentParser(description="Interactive NSE Virtual Paper-Trading Terminal (INR)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_init = sub.add_parser("init", help="Initialize/reset virtual INR account")
    s_init.add_argument("--capital", type=float, default=50_000.0)
    s_init.set_defaults(func=cmd_init)

    s_q = sub.add_parser("quote", help="Get latest NSE price")
    s_q.add_argument("symbol")
    s_q.set_defaults(func=cmd_quote)

    s_b = sub.add_parser("buy", help="Place virtual CNC delivery buy")
    s_b.add_argument("symbol")
    s_b.add_argument("qty", type=int)
    s_b.add_argument("--stop", type=float, default=None)
    s_b.add_argument("--override-cap", action="store_true")
    s_b.set_defaults(func=cmd_buy)

    s_s = sub.add_parser("sell", help="Place virtual CNC delivery sell")
    s_s.add_argument("symbol")
    s_s.add_argument("qty", type=int)
    s_s.set_defaults(func=cmd_sell)

    s_p = sub.add_parser("portfolio", help="View cash, holdings, and MTM P&L")
    s_p.set_defaults(func=cmd_portfolio)

    s_h = sub.add_parser("history", help="View recent paper orders")
    s_h.set_defaults(func=cmd_history)

    s_sig = sub.add_parser("signal", help="Check live Dual-ETF momentum signal")
    s_sig.set_defaults(func=cmd_signal)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
