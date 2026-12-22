from contextlib import asynccontextmanager
from pathlib import Path
from time import time
from urllib.error import URLError

from aiogram import Bot
from aiogram.types import Update
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from silent_forge.bot import dp
from silent_forge.config import settings
from silent_forge.market_data import SUPPORTED, fetch_closed_1m_candles
from silent_forge.signal_engine import evaluate

WEBAPP_FILE = Path(__file__).resolve().parent.parent / "web" / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI):
    bot = None
    if settings.telegram_bot_token and settings.webhook_base_url:
        bot = Bot(token=settings.telegram_bot_token)
        await bot.set_webhook(
            url=f"{settings.webhook_base_url.rstrip('/')}/telegram/webhook",
            secret_token=settings.telegram_webhook_secret or None,
            allowed_updates=dp.resolve_used_update_types(),
        )
    try:
        yield
    finally:
        if bot:
            # Keep the webhook registered across Render restarts and free-tier sleep cycles.
            await bot.session.close()


app = FastAPI(title="SILENT FORGE AI", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://acexon1212.github.io"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "silent-forge-ai", "mode": "manual-signals-only"}


@app.get("/")
async def root():
    if not WEBAPP_FILE.is_file():
        raise HTTPException(status_code=500, detail="Mini App HTML file is missing")
    return FileResponse(WEBAPP_FILE, media_type="text/html")


@app.get("/api/markets")
async def markets() -> dict:
    return {
        "provider": "Binance public spot market data",
        "mode": "read-only",
        "available": sorted(SUPPORTED),
        "unavailable": ["FX LIVE", "FX OTC", "Brent Oil", "WTI Crude", "Silver"],
        "note": "FX and OTC remain disabled until a matching, verifiable instrument feed is connected.",
    }


@app.get("/api/signal/{symbol}")
async def get_signal(symbol: str) -> dict:
    normalized = symbol.upper().replace("/", "")
    if normalized not in SUPPORTED:
        raise HTTPException(status_code=404, detail="No verified feed is enabled for this instrument.")
    try:
        candles = await fetch_closed_1m_candles(normalized)
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Market feed temporarily unavailable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not candles or (time() * 1000 - candles[-1].timestamp_ms) > 180_000:
        raise HTTPException(status_code=503, detail="Latest closed candle is stale; no signal issued.")
    decision = evaluate(normalized, candles)
    return {
        "status": decision.status,
        "symbol": decision.symbol,
        "direction": decision.direction,
        "strategy": decision.strategy,
        "expiry_minutes": decision.expiry_minutes,
        "evidence_score": decision.evidence_score,
        "reference_price": decision.reference_price,
        "candle_time_ms": decision.candle_time_ms,
        "reasons": list(decision.reasons),
        "provider": "Binance public spot",
        "timeframe": "1m closed candles",
        "warning": decision.warning,
    }


@app.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, bool]:
    if not settings.telegram_bot_token or not settings.webhook_base_url:
        raise HTTPException(status_code=503, detail="Telegram webhook is not configured")
    if settings.telegram_webhook_secret and (
        x_telegram_bot_api_secret_token != settings.telegram_webhook_secret
    ):
        raise HTTPException(status_code=403, detail="Invalid webhook secret")
    bot = Bot(token=settings.telegram_bot_token)
    try:
        payload = await request.json()
        update = Update.model_validate(payload, context={"bot": bot})
        await dp.feed_update(bot, update)
    finally:
        await bot.session.close()
    return {"ok": True}
