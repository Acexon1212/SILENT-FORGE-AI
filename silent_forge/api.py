from contextlib import asynccontextmanager
from pathlib import Path

from aiogram import Bot
from aiogram.types import MenuButtonWebApp, Update, WebAppInfo
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse

from silent_forge.bot import dp
from silent_forge.config import settings

WEBAPP_FILE = Path(__file__).resolve().parent.parent / "web" / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI):
    bot = None
    app_url = (settings.webapp_url or settings.webhook_base_url).rstrip("/")
    if settings.telegram_bot_token and settings.webhook_base_url:
        bot = Bot(token=settings.telegram_bot_token)
        await bot.set_webhook(
            url=f"{settings.webhook_base_url.rstrip('/')}/telegram/webhook",
            secret_token=settings.telegram_webhook_secret or None,
            allowed_updates=dp.resolve_used_update_types(),
        )
        if app_url:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="Open SILENT FORGE",
                    web_app=WebAppInfo(url=app_url),
                )
            )
    try:
        yield
    finally:
        if bot:
            # Keep the webhook registered across Render restarts and free-tier sleep cycles.
            await bot.session.close()


app = FastAPI(title="SILENT FORGE AI", version="0.2.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "silent-forge-ai", "mode": "manual-signals-only"}


@app.get("/")
async def root():
    if not WEBAPP_FILE.is_file():
        raise HTTPException(status_code=500, detail="Mini App HTML file is missing")
    return FileResponse(WEBAPP_FILE, media_type="text/html")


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
