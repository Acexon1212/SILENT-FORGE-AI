from unittest.mock import patch

import pytest

from silent_forge.otcharts_data import OTChartsError, _get_candles, _get_symbols


def test_symbol_catalogue_uses_exact_provider_ids():
    payload = {"count": 1, "symbols": [{"symbol": "EURUSD_otc", "name": "EUR/USD OTC", "open": True}]}
    with patch("silent_forge.otcharts_data._request", return_value=payload):
        result = _get_symbols("test-key")
    assert result["symbols"][0]["symbol"] == "EURUSD_otc"
    assert result["symbols"][0]["open"] is True


def test_candle_parser_preserves_venue_time_and_normalizes_utc():
    payload = {
        "count": 1,
        "candles": [{
            "time": 1_800_000_000,
            "open": 1.1,
            "high": 1.2,
            "low": 1.0,
            "close": 1.15,
            "volume": 4,
        }],
        "gaps": {"runs": 1, "missingBars": 2},
    }
    with patch("silent_forge.otcharts_data._request", return_value=payload):
        result = _get_candles("EURUSD_otc", "test-key", 100)
    candle = result["candles"][0]
    assert candle["time_venue_seconds"] == 1_800_000_000
    assert candle["time_utc_seconds"] == 1_799_992_800
    assert result["gaps"]["runs"] == 1
    assert result["gaps"]["missing_bars"] == 2
    assert result["gaps"]["calculated_missing_bars"] == 0
    assert result["signal_eligible"] is False


def test_non_otc_symbol_is_rejected():
    with pytest.raises(ValueError):
        _get_candles("EURUSD", "test-key", 100)


def test_invalid_ohlc_is_rejected():
    payload = {"candles": [{
        "time": 1_800_000_000,
        "open": 1.1,
        "high": 1.0,
        "low": 0.9,
        "close": 1.05,
        "volume": 1,
    }]}
    with (
        patch("silent_forge.otcharts_data._request", return_value=payload),
        pytest.raises(OTChartsError),
    ):
        _get_candles("EURUSD_otc", "test-key", 100)


def test_usage_parser_exposes_quota_without_spending_it():
    from silent_forge.otcharts_data import _get_usage

    payload = {
        "plan": "api_free",
        "planName": "Free",
        "books": ["otc"],
        "requests": {"used": 12, "quota": 200, "remaining": 188, "resets": 1_800_000_000},
        "streams": {"open": 0, "limit": 0, "instrumentsPerStream": 0},
    }
    with patch("silent_forge.otcharts_data._request", return_value=payload):
        result = _get_usage("test-key")
    assert result["requests"]["remaining"] == 188
    assert result["books"] == ["otc"]


def test_non_finite_prices_are_rejected():
    payload = {"candles": [{
        "time": 1_800_000_000,
        "open": 1.1,
        "high": float("nan"),
        "low": 0.9,
        "close": 1.05,
        "volume": 1,
    }]}
    with (
        patch("silent_forge.otcharts_data._request", return_value=payload),
        pytest.raises(OTChartsError, match="invalid OHLCV"),
    ):
        _get_candles("EURUSD_otc", "test-key", 100)


@pytest.mark.parametrize("timestamps", [
    [1_800_000_060, 1_800_000_000],
    [1_800_000_000, 1_800_000_000],
])
def test_out_of_order_or_duplicate_timestamps_are_rejected(timestamps):
    payload = {"candles": [
        {
            "time": timestamp,
            "open": 1.1,
            "high": 1.2,
            "low": 1.0,
            "close": 1.15,
            "volume": 1,
        }
        for timestamp in timestamps
    ]}
    with (
        patch("silent_forge.otcharts_data._request", return_value=payload),
        pytest.raises(OTChartsError, match="strictly chronological"),
    ):
        _get_candles("EURUSD_otc", "test-key", 100)


def test_calculated_missing_minute_bars_are_reported():
    payload = {"candles": [
        {
            "time": timestamp,
            "open": 1.1,
            "high": 1.2,
            "low": 1.0,
            "close": 1.15,
            "volume": 1,
        }
        for timestamp in (1_800_000_000, 1_800_000_180)
    ]}
    with patch("silent_forge.otcharts_data._request", return_value=payload):
        result = _get_candles("EURUSD_otc", "test-key", 100)
    assert result["gaps"]["calculated_missing_bars"] == 2
