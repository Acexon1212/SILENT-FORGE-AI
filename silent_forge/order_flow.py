"""Best-effort Binance aggregate-trade delta for one closed candle.

This is exchange-specific taker-flow evidence, not LP delta or a consolidated
institutional order-flow feed. A full 1,000-row response is treated as
incomplete because the endpoint may have truncated a busy minute.
"""
from __future__ import annotations

import asyncio
import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://api.binance.com/api/v3/aggTrades"
MAX_ROWS = 1000


def _download(symbol: str, start_ms: int, end_ms: int) -> list[list]:
    query = urlencode({
        "symbol": symbol,
        "startTime": start_ms,
        "endTime": end_ms,
        "limit": MAX_ROWS,
    })
    request = Request(f"{BASE}?{query}", headers={"User-Agent": "SilentForgeResearch/0.2"})
    with urlopen(request, timeout=6) as response:
        return json.loads(response.read().decode("utf-8"))


def _summarize(rows: list[list]) -> dict:
    if len(rows) >= MAX_ROWS:
        return {
            "status": "INCOMPLETE",
            "provider": "Binance aggregate trades",
            "method": "taker buy/sell quote-volume proxy",
            "note": "Trade response reached the 1,000-row cap; delta omitted to avoid partial-window bias.",
        }
    buy_quote = 0.0
    sell_quote = 0.0
    for row in rows:
        price = float(row[1])
        quantity = float(row[2])
        quote_value = price * quantity
        # Binance m=true means buyer was maker, so the seller was taker.
        if bool(row[6]):
            sell_quote += quote_value
        else:
            buy_quote += quote_value
    total = buy_quote + sell_quote
    delta = buy_quote - sell_quote
    imbalance = delta / total if total else 0.0
    label = "BUYERS_DOMINANT" if imbalance > 0.05 else (
        "SELLERS_DOMINANT" if imbalance < -0.05 else "BALANCED"
    )
    return {
        "status": "AVAILABLE" if rows else "NO_TRADES",
        "provider": "Binance aggregate trades",
        "method": "taker buy/sell quote-volume proxy",
        "trade_count": len(rows),
        "buy_quote_volume": round(buy_quote, 8),
        "sell_quote_volume": round(sell_quote, 8),
        "delta_quote_volume": round(delta, 8),
        "delta_imbalance": round(imbalance, 4),
        "classification": label,
        "note": "Exchange-specific trade-flow proxy; not LP delta, order-book depth, or consolidated market flow.",
    }


async def fetch_closed_candle_delta(symbol: str, candle_start_ms: int) -> dict:
    """Measure taker-side quote-volume delta over the exact closed 1m candle."""
    try:
        rows = await asyncio.to_thread(
            _download, symbol, candle_start_ms, candle_start_ms + 59_999
        )
        return _summarize(rows)
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        # Keep the core candle signal available when the optional flow source fails.
        return {
            "status": "UNAVAILABLE",
            "provider": "Binance aggregate trades",
            "method": "taker buy/sell quote-volume proxy",
            "note": f"Optional order-flow request failed: {type(exc).__name__}.",
        }
