# ruff: noqa: I001
"""Transparent, deterministic short-horizon strategy evaluation.

Scores are evidence scores, not probabilities or claims of profitability.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Literal


Direction = Literal["CALL", "PUT"]


@dataclass(frozen=True)
class Candle:
    timestamp_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class SignalDecision:
    status: str
    symbol: str
    direction: Direction | None = None
    strategy: str | None = None
    expiry_minutes: int | None = None
    evidence_score: int | None = None
    reference_price: float | None = None
    candle_time_ms: int | None = None
    reasons: tuple[str, ...] = ()
    warning: str = (
        "Research output only. Evidence score is not a win probability. "
        "Validate on demo data before considering any real-money use."
    )


def _ema(values: list[float], period: int) -> float:
    alpha = 2 / (period + 1)
    value = values[0]
    for item in values[1:]:
        value = alpha * item + (1 - alpha) * value
    return value


def _rsi(values: list[float], period: int = 14) -> float:
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    sample = changes[-period:]
    gains = sum(max(x, 0) for x in sample) / period
    losses = sum(max(-x, 0) for x in sample) / period
    if losses == 0:
        return 100.0 if gains else 50.0
    return 100 - (100 / (1 + gains / losses))


def evaluate(symbol: str, candles: list[Candle]) -> SignalDecision:
    """Evaluate the last CLOSED 1m candle; never invent a trade when evidence is weak."""
    if len(candles) < 60:
        return SignalDecision("WAIT-DATA", symbol, reasons=("At least 60 closed candles are required.",))
    if any(c.high < max(c.open, c.close) or c.low > min(c.open, c.close) for c in candles[-60:]):
        return SignalDecision("WAIT-DATA", symbol, reasons=("Malformed OHLC candle received.",))
    sample = candles[-60:]
    closes = [c.close for c in sample]
    volumes = [c.volume for c in sample]
    last, previous = sample[-1], sample[-2]
    if last.close <= 0 or any(v < 0 for v in volumes):
        return SignalDecision("WAIT-DATA", symbol, reasons=("Invalid price or volume data.",))

    # Reject unusually large one-minute candles rather than chasing news spikes.
    ranges = [(c.high - c.low) / c.close for c in sample[-21:-1] if c.close > 0]
    current_range = (last.high - last.low) / last.close
    typical_range = mean(ranges) if ranges else 0
    if typical_range <= 0 or current_range > typical_range * 2.8:
        return SignalDecision("WAIT", symbol, reasons=("Volatility guard: abnormal candle range.",))

    fast, slow = _ema(closes[-30:], 9), _ema(closes[-50:], 21)
    rsi = _rsi(closes)
    avg_volume = mean(volumes[-21:-1])
    volume_ratio = last.volume / avg_volume if avg_volume > 0 else 0
    prior_high = max(c.high for c in sample[-21:-1])
    prior_low = min(c.low for c in sample[-21:-1])

    candidates: list[tuple[int, Direction, str, int, tuple[str, ...]]] = []

    # Strategy 1: trend pullback continuation.
    if fast > slow and previous.close <= fast and last.close > fast and 50 <= rsi <= 68:
        score = 72 + (8 if last.close > last.open else 0) + (5 if volume_ratio >= 1.1 else 0)
        candidates.append((min(score, 85), "CALL", "TREND_PULLBACK", 3,
                           ("EMA 9 above EMA 21", "Closed candle reclaimed EMA 9", f"RSI {rsi:.1f}")))
    if fast < slow and previous.close >= fast and last.close < fast and 32 <= rsi <= 50:
        score = 72 + (8 if last.close < last.open else 0) + (5 if volume_ratio >= 1.1 else 0)
        candidates.append((min(score, 85), "PUT", "TREND_PULLBACK", 3,
                           ("EMA 9 below EMA 21", "Closed candle lost EMA 9", f"RSI {rsi:.1f}")))

    # Strategy 2: exhaustion reversal. Requires a reclaim/rejection, not RSI alone.
    if rsi < 28 and last.close > last.open and last.close > previous.close and volume_ratio >= 1.1:
        candidates.append((82, "CALL", "RSI_EXHAUSTION_REVERSAL", 2,
                           (f"RSI oversold at {rsi:.1f}", "Bullish closed-candle reversal",
                            f"Relative volume {volume_ratio:.2f}x")))
    if rsi > 72 and last.close < last.open and last.close < previous.close and volume_ratio >= 1.1:
        candidates.append((82, "PUT", "RSI_EXHAUSTION_REVERSAL", 2,
                           (f"RSI overbought at {rsi:.1f}", "Bearish closed-candle reversal",
                            f"Relative volume {volume_ratio:.2f}x")))

    # Strategy 3: range breakout with relative-volume confirmation.
    if last.close > prior_high and volume_ratio >= 1.5:
        candidates.append((82, "CALL", "VOLUME_BREAKOUT", 4,
                           ("Close above prior 20-candle high", f"Relative volume {volume_ratio:.2f}x")))
    if last.close < prior_low and volume_ratio >= 1.5:
        candidates.append((82, "PUT", "VOLUME_BREAKOUT", 4,
                           ("Close below prior 20-candle low", f"Relative volume {volume_ratio:.2f}x")))

    if not candidates:
        return SignalDecision("WAIT", symbol, reference_price=last.close,
                              candle_time_ms=last.timestamp_ms,
                              reasons=("No strategy met its closed-candle entry conditions.",))
    candidates.sort(key=lambda item: item[0], reverse=True)
    best = candidates[0]
    if len(candidates) > 1 and candidates[0][1] != candidates[1][1]:
        return SignalDecision("WAIT", symbol, reference_price=last.close,
                              candle_time_ms=last.timestamp_ms,
                              reasons=("Strategy conflict: independent modules disagree.",))
    score, direction, strategy, expiry, reasons = best
    if score < 80:
        return SignalDecision("WAIT", symbol, reference_price=last.close,
                              candle_time_ms=last.timestamp_ms,
                              reasons=("Evidence score below the 80/100 research threshold.",))
    return SignalDecision("RESEARCH-SIGNAL", symbol, direction, strategy, expiry, score,
                          last.close, last.timestamp_ms, reasons)
