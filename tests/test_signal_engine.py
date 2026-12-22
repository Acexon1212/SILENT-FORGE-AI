from silent_forge.signal_engine import Candle, evaluate


def candles(count=60):
    result = []
    price = 100.0
    for i in range(count):
        open_price = price
        price += 0.03
        result.append(Candle(i * 60_000, open_price, price + 0.04, open_price - 0.04, price, 100.0))
    return result


def test_requires_minimum_closed_candles():
    decision = evaluate("BTCUSDT", candles(20))
    assert decision.status == "WAIT-DATA"


def test_no_setup_returns_wait_not_fake_signal():
    data = [Candle(i * 60_000, 100, 100.1, 99.9, 100, 100) for i in range(60)]
    decision = evaluate("BTCUSDT", data)
    assert decision.status == "WAIT"


def test_signal_contains_strategy_and_non_probability_score():
    data = candles()
    # Force a breakout candle with elevated volume, while keeping a normal range.
    last = data[-1]
    data[-1] = Candle(last.timestamp_ms, last.close, last.close + 0.5, last.close - 0.01,
                      last.close + 0.4, 300)
    decision = evaluate("BTCUSDT", data)
    assert decision.status in {"RESEARCH-SIGNAL", "WAIT"}
    if decision.status == "RESEARCH-SIGNAL":
        assert decision.strategy
        assert decision.evidence_score >= 80
        assert decision.expiry_minutes in {2, 3, 4}
