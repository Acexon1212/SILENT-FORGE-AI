# SILENT FORGE AI

Telegram Mini App for short-horizon, CALL/PUT-style market research. Manual research outputs only; no broker execution.

## Current implementation

- Retro terminal Mini App with Home, Market Selection, Processing, Signal Result, Settings and Performance screens.
- Three transparent strategy modules: trend pullback, RSI exhaustion reversal, and relative-volume breakout.
- Best-effort Binance aggregate-trade taker delta for the exact closed signal candle, shown as supplemental buy/sell quote-volume context; capped responses are marked incomplete.
- Read-only Binance public spot adapter for BTCUSDT, ETHUSDT, BNBUSDT, TONUSDT, TRXUSDT and LINKUSDT.
- One-minute closed candles only; the forming candle is excluded.
- Minimum history, candle integrity, stale-feed and abnormal-volatility checks.
- Explicit WAIT / WAIT-DATA states when evidence or feed quality is insufficient.
- Strategy conflicts are rejected instead of choosing a direction arbitrarily.
- Each research signal identifies its strategy, expiry horizon, reference price, evidence score and reasons.
- Optional OTCharts Pocket Option OTC diagnostic adapter for symbol discovery and candle inspection; it does not issue signals.

## API

- `GET /health` — service health.
- `GET /api/markets` — enabled instruments and provider configuration.
- `GET /api/signal/{symbol}` — evaluates verified Binance closed one-minute candles, e.g. `/api/signal/BTCUSDT`.
- `GET /api/otc/status` — OTCharts diagnostic configuration.
- `GET /api/otc/usage` — provider quota and plan status (requires the diagnostics token and `OTCHARTS_API_KEY`; provider documents this endpoint as quota-free).
- `GET /api/otc/symbols` — Pocket Option OTC catalogue (requires the diagnostics token and `OTCHARTS_API_KEY`).
- `GET /api/otc/candles/{symbol}?limit=100` — diagnostic OTC candle sample (requires the diagnostics token and `OTCHARTS_API_KEY`).

## OTCharts limitations and safety

- OTCharts is an independent data provider, not Pocket Option's official API. Pocket Option does not publish a public developer API.
- OTCharts currently documents a free starter key with one selected book, five instruments and 200 requests in the first month; live streaming is not included. Confirm current availability in the account page before relying on it. Live streaming starts on a paid plan.
- Do not poll the candle endpoint on a timer. The adapter only makes a request when a diagnostic endpoint is called. Check `/api/otc/usage` first; the provider documents `/v1/usage` as quota-free.
- Diagnostic endpoints require a separate `OTC_DIAGNOSTICS_TOKEN` header so public callers cannot consume the provider's request quota.
- OTC timestamps are adjusted by the documented UTC+2 offset and the original venue timestamp is retained.
- OTC candles are diagnostic only. The adapter does not assume the last returned candle is closed, does not issue OTC signals, and does not claim broker execution-price agreement.
- Set `OTCHARTS_API_KEY` and `OTC_DIAGNOSTICS_TOKEN` only as Render environment variables. Never commit either value, put it in the frontend, or paste it into chat.

## Important limitations

- The evidence score is a rule-based evidence score, **not** a calibrated probability of winning.
- Binance taker delta is an exchange-specific aggressor-side proxy, **not** LP delta, a consolidated institutional feed, or order-book depth. It is displayed separately and does not independently create or validate a CALL/PUT signal.
- Refinitiv, LMAX and TT FIX are not connected. No institutional-feed or 2,300-signals-per-day claim is made.
- No profitability claim has been established. Strategy modules require backtesting, out-of-sample validation and a substantial demo sample before being treated as useful.
- Binance spot prices are not Pocket Option contract prices. FX LIVE and FX OTC signals remain disabled until their feed and candle semantics are independently verified.
- No Martingale, loss-chasing, automatic execution or broker credential collection.
- Signal countdowns are display aids, not proof of an executable broker entry window.

## Development

1. Create a Telegram bot with @BotFather.
2. Set `TELEGRAM_BOT_TOKEN`, `WEBHOOK_BASE_URL`, `TELEGRAM_WEBHOOK_SECRET` and optionally `WEBAPP_URL`.
3. Optionally set `OTCHARTS_API_KEY` and a strong random `OTC_DIAGNOSTICS_TOKEN` in the server environment for OTC diagnostics.
4. Install dependencies: `pip install -e .`
5. Run: `uvicorn silent_forge.api:app --reload`

Never commit secrets or share the bot token or OTCharts key.
