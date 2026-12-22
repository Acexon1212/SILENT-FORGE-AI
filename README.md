# SILENT FORGE AI

A research-first Telegram signal assistant inspired by the observable AI Trade Forge experience. Manual signals only; no broker execution.

## Status
Foundation scaffold. Market-data adapters and validated signal strategies are not yet connected. The application must not present placeholder/demo output as live signals.

## Features planned
- Telegram bot with home, market selection, settings and signal lifecycle.
- Multi-strategy research engine with explicit WAIT states.
- Signal expiry and PROFIT/LOSS outcome collection.
- Outcome analytics and versioned strategy evaluation.
- Optional Telegram Mini App terminal UI.

## Safety
- No automated trading or broker credential collection.
- No Martingale or loss-chasing.
- OTC instruments require a verified instrument-specific feed.
- Confidence is not displayed as a probability until calibrated on out-of-sample data.
- Signals are research outputs, not guarantees.

## Quick start
1. Create a Telegram bot with @BotFather.
2. Copy `.env.example` to `.env` and set `TELEGRAM_BOT_TOKEN`.
3. Install dependencies: `pip install -e .`
4. Run: `python -m silent_forge`

Never commit `.env` or share the bot token.