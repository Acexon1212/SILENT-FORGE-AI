import hmac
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
from silent_forge.order_flow import fetch_closed_candle_delta
from silent_forge.otcharts_data import OTChartsError
from silent_forge.otcharts_data import fetch_candles as fetch_otc_candles
from silent_forge.otcharts_data import fetch_symbols as fetch_otc_symbols
from silent_forge.otcharts_data import fetch_usage as fetch_otc_usage
from silent_forge.signal_engine import evaluate
from silent_forge.telegram_auth import TelegramAuthError, validate_init_data

WEBAPP_FILE = Path(__file__).resolve().parent.parent / "web" / "index.html"

# Do not call Telegram setWebhook during ASGI startup. Vercel may start many
# short-lived instances, and repeated registration triggers Telegram flood control.
app = FastAPI(title="SILENT FORGE AI", version="0.4.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://acexon1212.github.io"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def require_otc_diagnostics_access(provided_token: str | None) -> None:
    expected = settings.otc_diagnostics_token
    if not expected or not provided_token or not hmac.compare_digest(provided_token, expected):
        raise HTTPException(status_code=403, detail="OTC diagnostics access is not authorized.")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "silent-forge-ai", "mode": "manual-signals-only"}


@app.get("/")
async def root():
    if not WEBAPP_FILE.is_file():
        raise HTTPException(status_code=500, detail="Mini App HTML file is missing")
    return FileResponse(WEBAPP_FILE, media_type="text/html")


async def _authenticate_telegram_init_data(init_data: str) -> dict:
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=503, detail="Telegram authentication is not configured.")
    try:
        identity = validate_init_data(init_data, settings.telegram_bot_token)
    except TelegramAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return {"authenticated": True, **identity}


@app.get("/api/auth/me")
async def auth_me(x_telegram_init_data: str | None = Header(default=None)) -> dict:
    return await _authenticate_telegram_init_data(x_telegram_init_data or "")


@app.post("/api/auth/me")
async def auth_me_post(request: Request) -> dict:
    # text/plain POST avoids browser CORS preflight; signed initData stays in the body.
    init_data = (await request.body()).decode("utf-8")
    return await _authenticate_telegram_init_data(init_data)


@app.get("/api/markets")
async def markets() -> dict:
    return {
        "provider": "Binance public spot market data",
        "mode": "read-only",
        "available": sorted(SUPPORTED),
        "unavailable": ["FX LIVE", "FX OTC", "Brent Oil", "WTI Crude", "Silver"],
        "otc_diagnostics": "configured" if settings.otcharts_api_key else "not_configured",
        "note": (
            "OTCharts Pocket Option OTC diagnostics are separate and do not issue signals. "
            "FX and OTC remain disabled until a matching, verifiable instrument feed is connected."
        ),
    }


@app.get("/api/otc/status")
async def otc_status() -> dict:
    return {
        "provider": "OTCharts",
        "venue": "Pocket Option OTC",
        "configured": bool(settings.otcharts_api_key),
        "diagnostics_access_configured": bool(settings.otc_diagnostics_token),
        "signal_enabled": False,
        "live_stream_enabled": False,
        "note": (
            "Read-only diagnostics only. Live streaming is not included in the free API tier."
            if settings.otcharts_api_key
            else "Add OTCHARTS_API_KEY as a private environment variable to test the provider."
        ),
    }


@app.get("/api/otc/usage")
async def otc_usage(
    x_diagnostics_token: str | None = Header(default=None),
) -> dict:
    require_otc_diagnostics_access(x_diagnostics_token)
    if not settings.otcharts_api_key:
        raise HTTPException(status_code=503, detail="OTCharts API key is not configured.")
    try:
        return await fetch_otc_usage(settings.otcharts_api_key)
    except OTChartsError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/otc/symbols")
async def otc_symbols(
    x_diagnostics_token: str | None = Header(default=None),
) -> dict:
    require_otc_diagnostics_access(x_diagnostics_token)
    if not settings.otcharts_api_key:
        raise HTTPException(status_code=503, detail="OTCharts API key is not configured.")
    try:
        return await fetch_otc_symbols(settings.otcharts_api_key)
    except OTChartsError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/otc/candles/{symbol}")
async def otc_candles(
    symbol: str,
    limit: int = 100,
    x_diagnostics_token: str | None = Header(default=None),
) -> dict:
    require_otc_diagnostics_access(x_diagnostics_token)
    if not settings.otcharts_api_key:
        raise HTTPException(status_code=503, detail="OTCharts API key is not configured.")
    try:
        return await fetch_otc_candles(symbol, settings.otcharts_api_key, limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OTChartsError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


async def _build_signal(symbol: str, init_data: str) -> dict:
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=503, detail="Telegram authentication is not configured.")
    try:
        validate_init_data(init_data, settings.telegram_bot_token)
    except TelegramAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    normalized = symbol.upper().replace("/", "")
    if normalized not in SUPPORTED:
        raise HTTPException(status_code=404, detail="No verified signal feed is enabled for this instrument.")
    try:
        candles = await fetch_closed_1m_candles(normalized)
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Market feed temporarily unavailable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not candles or (time() * 1000 - candles[-1].timestamp_ms) > 180_000:
        raise HTTPException(status_code=503, detail="Latest closed candle is stale; no signal issued.")
    decision = evaluate(normalized, candles)
    # Optional exchange-specific taker-flow context. It is reported separately
    # and does not upgrade, downgrade, or fabricate the technical signal.
    order_flow = await fetch_closed_candle_delta(normalized, candles[-1].timestamp_ms)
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
        "order_flow": order_flow,
        "warning": decision.warning,
    }


@app.get("/api/signal/{symbol}")
async def get_signal(symbol: str, x_telegram_init_data: str | None = Header(default=None)) -> dict:
    return await _build_signal(symbol, x_telegram_init_data or "")


@app.post("/api/signal/{symbol}")
async def get_signal_post(symbol: str, request: Request) -> dict:
    # text/plain POST avoids browser preflight; Telegram initData is not exposed in the URL.
    init_data = (await request.body()).decode("utf-8")
    return await _build_signal(symbol, init_data)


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
