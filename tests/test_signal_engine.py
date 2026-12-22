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
    previous = data[-2]
    data[-1] = Candle(last.timestamp_ms, previous.close, previous.close + 0.08,
                      previous.close - 0.01, previous.close + 0.05, 300)
    decision = evaluate("BTCUSDT", data)
    assert decision.status == "RESEARCH-SIGNAL"
    assert decision.strategy == "VOLUME_BREAKOUT"
    assert decision.direction == "CALL"
    assert decision.evidence_score >= 80
    assert decision.expiry_minutes == 4
