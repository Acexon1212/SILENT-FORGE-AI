from silent_forge.order_flow import MAX_ROWS, _summarize


def test_aggregate_trade_delta_uses_aggressor_side_quote_volume():
    # Binance aggTrade row: [id, price, qty, first, last, time, buyer_is_maker, best_match]
    rows = [
        [1, "100", "2", 1, 1, 60_000, False, True],  # buyer taker: 200 quote
        [2, "100", "1", 2, 2, 60_001, True, True],   # seller taker: 100 quote
    ]
    result = _summarize(rows)
    assert result["status"] == "AVAILABLE"
    assert result["buy_quote_volume"] == 200
    assert result["sell_quote_volume"] == 100
    assert result["delta_quote_volume"] == 100
    assert result["delta_imbalance"] == round(1 / 3, 4)
    assert result["classification"] == "BUYERS_DOMINANT"


def test_full_response_is_marked_incomplete_instead_of_biased():
    result = _summarize([[0, "1", "1", 0, 0, 0, False, True]] * MAX_ROWS)
    assert result["status"] == "INCOMPLETE"
    assert "delta_quote_volume" not in result
