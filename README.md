# SILENT FORGE AI

Telegram Mini App for short-horizon, CALL/PUT-style market research. Manual research outputs only; no broker execution.

## Current implementation

- Retro terminal Mini App with Home, Market Selection, Processing, Signal Result, Settings and Performance screens.
- Three transparent strategy modules: trend pullback, RSI exhaustion reversal, and relative-volume breakout.
- Read-only Binance public spot adapter for BTCUSDT, ETHUSDT, BNBUSDT, TONUSDT, TRXUSDT and LINKUSDT.
- One-minute closed candles only; the forming candle is excluded.
- Minimum history, candle integrity, stale-feed and abnormal-volatility checks.
- Explicit WAIT / WAIT-DATA states when evidence or feed quality is insufficient.
- Strategy conflicts are rejected instead of choosing a direction arbitrarily.
- Each research signal identifies its strategy, expiry horizon, reference price, evidence score and reasons.

## API

- `GET /health` — service health.
- `GET /api/markets` — enabled and unavailable instruments.
- `GET /api/signal/{symbol}` — evaluates the latest closed one-minute candles, e.g. `/api/signal/BTCUSDT`.

## Important limitations

- The evidence score is a rule-based evidence score, **not** a calibrated probability of winning.
- No profitability claim has been established. Strategy modules require backtesting, out-of-sample validation and a substantial demo sample before being treated as useful.
- Binance spot prices are not Pocket Option contract prices. The current adapter does not provide FX LIVE, FX OTC, or broker settlement data; those markets remain disabled.
- No Martingale, loss-chasing, automatic execution or broker credential collection.
- Signal countdowns are display aids, not proof of an executable broker entry window.

## Next research milestones

1. Add reproducible historical backtests with fees, spread and slippage.
2. Add persistent signal/outcome records and Profit/Loss feedback.
3. Measure each strategy independently across market regimes and expiry horizons.
4. Add an FX feed only after its symbol coverage, timestamps and licensing are verified.
5. Calibrate confidence only from out-of-sample results.

## Development

1. Create a Telegram bot with @BotFather.
2. Set `TELEGRAM_BOT_TOKEN`, `WEBHOOK_BASE_URL`, `TELEGRAM_WEBHOOK_SECRET` and optionally `WEBAPP_URL`.
3. Install dependencies: `pip install -e .`
4. Run: `uvicorn silent_forge.api:app --reload`

Never commit secrets or share the bot token.
