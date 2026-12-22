"""Read-only OTCharts adapter for Pocket Option OTC diagnostics.

This adapter deliberately does not create signals. Candle closure and feed freshness
must be verified against the live broker chart before the strategy engine can use it.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import math
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://otcharts.com"
VENUE = "otc"
POCKET_OPTION_CLOCK_OFFSET_SECONDS = 7_200


class OTChartsError(RuntimeError):
    """An OTCharts request failed or returned an unusable response."""


def _request(path: str, params: dict[str, str | int], api_key: str) -> dict:
    query = urlencode(params)
    request = Request(
        f"{BASE_URL}{path}?{query}",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": "SilentForgeResearch/0.1",
        },
    )
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 402:
            raise OTChartsError(
                "OTCharts returned HTTP 402: this key or plan does not currently allow API access."
            ) from exc
        if exc.code == 401:
            raise OTChartsError("OTCharts rejected the API key (HTTP 401).") from exc
        if exc.code == 403:
            raise OTChartsError("OTCharts denied access to the Pocket Option OTC book (HTTP 403).") from exc
        if exc.code == 429:
            raise OTChartsError("OTCharts request limit reached (HTTP 429).") from exc
        raise OTChartsError(f"OTCharts request failed (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise OTChartsError("OTCharts is temporarily unreachable.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise OTChartsError("OTCharts returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise OTChartsError("OTCharts returned an unexpected response shape.")
    return payload


def _get_symbols(api_key: str) -> dict:
    payload = _request("/v1/symbols", {"venue": VENUE}, api_key)
    rows = payload.get("symbols")
    if not isinstance(rows, list):
        raise OTChartsError("OTCharts symbol catalogue is missing its symbols list.")
    symbols = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("symbol"), str):
            continue
        symbols.append({
            "symbol": row["symbol"],
            "name": row.get("name"),
            "open": row.get("open"),
            "payout": row.get("payout"),
        })
    return {"venue": VENUE, "count": len(symbols), "symbols": symbols}


async def fetch_symbols(api_key: str) -> dict:
    return await asyncio.to_thread(_get_symbols, api_key)


def _get_usage(api_key: str) -> dict:
    payload = _request("/v1/usage", {}, api_key)
    requests = payload.get("requests")
    if not isinstance(requests, dict):
        raise OTChartsError("OTCharts usage response is missing request quota details.")
    return {
        "plan": payload.get("planName") or payload.get("plan"),
        "books": payload.get("books", []),
        "requests": {
            "used": requests.get("used"),
            "quota": requests.get("quota"),
            "remaining": requests.get("remaining"),
            "resets": requests.get("resets"),
        },
        "streams": payload.get("streams"),
        "note": "The provider documents this usage endpoint as free and outside the request quota.",
    }


async def fetch_usage(api_key: str) -> dict:
    return await asyncio.to_thread(_get_usage, api_key)


def _get_candles(symbol: str, api_key: str, limit: int) -> dict:
    if not symbol.endswith("_otc"):
        raise ValueError("Pocket Option OTC symbols must end in _otc.")
    payload = _request(
        "/v1/candles",
        {"venue": VENUE, "symbol": symbol, "tf": 60, "limit": limit},
        api_key,
    )
    rows = payload.get("candles")
    if not isinstance(rows, list):
        raise OTChartsError("OTCharts candle response is missing its candles list.")
    candles = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            source_time = int(row["time"])
            candle = {
                "time_venue_seconds": source_time,
                # OTCharts documents Pocket Option candle timestamps as UTC+2.
                "time_utc_seconds": source_time - POCKET_OPTION_CLOCK_OFFSET_SECONDS,
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row.get("volume") or 0),
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise OTChartsError("OTCharts returned a malformed candle.") from exc
        prices = (
            candle["open"],
            candle["high"],
            candle["low"],
            candle["close"],
            candle["volume"],
        )
        if (
            candle["time_venue_seconds"] <= 0
            or not all(math.isfinite(value) for value in prices)
            or candle["open"] <= 0
            or candle["high"] <= 0
            or candle["low"] <= 0
            or candle["close"] <= 0
            or candle["high"] < max(candle["open"], candle["close"])
            or candle["low"] > min(candle["open"], candle["close"])
            or candle["volume"] < 0
        ):
            raise OTChartsError("OTCharts returned an invalid OHLCV candle.")
        if candles and candle["time_venue_seconds"] <= candles[-1]["time_venue_seconds"]:
            raise OTChartsError(
                "OTCharts candles are not strictly chronological or contain duplicate timestamps."
            )
        candles.append(candle)
    calculated_missing_bars = sum(
        max(0, (current["time_venue_seconds"] - previous["time_venue_seconds"]) // 60 - 1)
        for previous, current in itertools.pairwise(candles)
    )
    gaps = payload.get("gaps") if isinstance(payload.get("gaps"), dict) else {}
    return {
        "provider": "OTCharts",
        "venue": VENUE,
        "symbol": symbol,
        "timeframe": "1m",
        "count": len(candles),
        "reported_count": payload.get("count"),
        "gaps": {
            "runs": gaps.get("runs"),
            "missing_bars": gaps.get("missingBars"),
            "calculated_missing_bars": calculated_missing_bars,
        },
        "candles": candles,
        "signal_eligible": False,
        "warning": (
            "Diagnostic data only. The provider's candle response does not establish "
            "a verified closed-candle entry or broker execution price."
        ),
    }


async def fetch_candles(symbol: str, api_key: str, limit: int = 100) -> dict:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    return await asyncio.to_thread(_get_candles, symbol, api_key, limit)
