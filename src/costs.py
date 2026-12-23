"""Exact 2026 NSE Cash Equity statutory transaction cost model (INR).

Defaults assume zero-brokerage equity delivery (Zerodha / Dhan / Angel One / Fyers).
All values are returned in INR (Rs.).
"""

from __future__ import annotations


def delivery_buy_cost(value_inr: float, slippage_pct: float = 0.001) -> dict[str, float]:
    """Costs incurred on buying NSE cash equity / ETF for delivery (CNC)."""
    stt = 0.001 * value_inr               # 0.1% on buy
    stamp = 0.00015 * value_inr           # 0.015% on buy
    exch = 0.0000307 * value_inr          # NSE txn charge ~0.00307%
    sebi = 0.000001 * value_inr           # Rs. 10 / crore
    gst = 0.18 * (exch + sebi)            # 18% GST on exchange + SEBI
    slippage = slippage_pct * value_inr
    total = stt + stamp + exch + sebi + gst + slippage
    return {
        "stt": stt,
        "stamp": stamp,
        "exchange": exch,
        "sebi": sebi,
        "gst": gst,
        "dp": 0.0,
        "slippage": slippage,
        "total": total,
    }


def delivery_sell_cost(
    value_inr: float,
    slippage_pct: float = 0.001,
    dp_charge_incl_gst: float = 15.34,
) -> dict[str, float]:
    """Costs incurred on selling NSE cash equity / ETF from Demat (CNC)."""
    stt = 0.001 * value_inr               # 0.1% on sell
    exch = 0.0000307 * value_inr          # NSE txn charge ~0.00307%
    sebi = 0.000001 * value_inr           # Rs. 10 / crore
    gst = 0.18 * (exch + sebi)            # 18% GST on exchange + SEBI
    dp = dp_charge_incl_gst               # ~Rs. 13 + 18% GST per scrip debited
    slippage = slippage_pct * value_inr
    total = stt + exch + sebi + gst + dp + slippage
    return {
        "stt": stt,
        "stamp": 0.0,
        "exchange": exch,
        "sebi": sebi,
        "gst": gst,
        "dp": dp,
        "slippage": slippage,
        "total": total,
    }
