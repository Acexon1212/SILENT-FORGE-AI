"""Public Binance spot candle adapter. No credentials or trading permissions."""
from __future__ import annotations

import asyncio
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from silent_forge.signal_engine import Candle

BASE = "https://api.binance.com/api/v3/klines"
SUPPORTED = {"BTCUSDT", "ETHUSDT", "BNBUSDT", "TONUSDT", "TRXUSDT", "LINKUSDT"}


def _download(symbol: str) -> list[list]:
    query = urlencode({"symbol": symbol, "interval": "1m", "limit": 100})
    request = Request(f"{BASE}?{query}", headers={"User-Agent": "SilentForgeResearch/0.1"})
    with urlopen(request, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


async def fetch_closed_1m_candles(symbol: str) -> list[Candle]:
    symbol = symbol.upper().replace("/", "")
    if symbol not in SUPPORTED:
        raise ValueError("This instrument is not enabled on the verified public feed.")
    rows = await asyncio.to_thread(_download, symbol)
    # Binance's final row is the currently forming candle. Exclude it.
    return [
        Candle(int(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]))
        for row in rows[:-1]
    ]
